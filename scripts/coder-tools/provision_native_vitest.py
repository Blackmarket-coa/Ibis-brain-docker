"""Explicit owner-only provisioning, never called by the autonomous worker.

Use a distinct disposable build container; no production mounts, no model
commands, no host package installation. The owner must separately enroll the
successful immutable image receipt in /etc/ibis-native-vitest.json.
"""
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

from development_agent import native_runtime as nr, original_suite as suite
from development_agent.fedora import load,read,seal
from development_agent.isolated_checks import NodeImageChecks
from development_agent.prepared import require
from development_agent.scheduler import digest,encode
from development_agent.source_reads import CachedSource,SourceCooldown
from run_autonomous_development import HostGuard,HERE
from run_discovered_fbm import discovery_scope,private_dir
from run_staged_fbm import PublicSource,IMAGE,frozen

# No host environment, repo scripts, plugins, tokens or config files are
# forwarded. Package manager tooling/store lives in the disposable overlay.
INSTALL=r'''set -eu
umask 022
cd /ibis-native-vendor
cp /ibis-build/package.json /ibis-build/pnpm-lock.yaml /ibis-build/pnpm-workspace.yaml .
mkdir -p "$HOME" /tmp/ibis-pnpm
node /ibis-build/bootstrap_native_pnpm.mjs
node /tmp/ibis-pnpm/package/bin/pnpm.mjs install --frozen-lockfile --ignore-scripts --store-dir /tmp/ibis-pnpm-store --config.node-linker=isolated --config.enable-global-virtual-store=false --config.package-import-method=copy --config.manage-package-manager-versions=false --registry=https://registry.npmjs.org/
node --input-type=module -e 'import fs from "node:fs"; for (const name of ["package.json","pnpm-lock.yaml","pnpm-workspace.yaml"]) { if (!fs.readFileSync(name).equals(fs.readFileSync("/ibis-build/"+name))) throw Error("Frozen input changed: "+name); }'
node /ibis-build/qualify_native_layout.mjs prepare
rm -rf /tmp/ibis-pnpm /tmp/ibis-pnpm-store /tmp/ibis-npm-cache "$HOME"
node /ibis-build/qualify_native_layout.mjs after-cleanup
'''
BACKEND_INSTALL=INSTALL.replace("/ibis-native-vendor","/ibis-native-backend-jest").replace(
    "node /ibis-build/bootstrap_native_pnpm.mjs\n","node /ibis-build/bootstrap_native_pnpm.mjs /ibis-native-backend-jest\n").replace(
    "qualify_native_layout.mjs ","qualify_native_jest_layout.mjs ")
GIB=2**30
MIN_START=int(48.75*GIB)
MIN_BUILD=int(48.30*GIB)
MIN_FINAL=48*GIB


def command(argv,timeout=45):
    result=subprocess.run(argv,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout,check=False)
    require(result.returncode==0,"owner provisioning command failed: "+argv[0]+" "+argv[1])
    require(len(result.stdout)<=2**20,"owner provisioning response bound")
    return result.stdout.decode().strip()


def free_floor(base,docker_root,minimum):
    try:
        docker_free=shutil.disk_usage(docker_root).free
    except PermissionError:
        # Docker's canonical root may be inaccessible to the operator.
        # Read the kernel's mount table, not an assumed storage location.
        mounts=[]
        for line in Path("/proc/self/mountinfo").read_text().splitlines():
            name=line.split()[4]
            name=re.sub(r"\\([0-7]{3})",lambda m:chr(int(m[1],8)),name)
            mount=Path(name)
            if mount==docker_root or mount in docker_root.parents:mounts.append(mount)
        require(mounts,"Docker filesystem mount identity")
        docker_free=shutil.disk_usage(max(mounts,key=lambda p:len(p.parts))).free
    require(min(shutil.disk_usage(base).free,docker_free)>=minimum,
            "insufficient free storage for native image; preserve 48 GiB worker floor")


def build(root,base,guard,manifest,lock,workspace,harness,head,inventory,versions,*,backend=False):
    """Only the explicit owner script can reach this networked install."""
    from development_agent import backend_jest
    runtime=backend_jest if backend else nr
    installer=BACKEND_INSTALL if backend else INSTALL
    harness_name="autonomous_original_jest.mjs" if backend else "autonomous_original_vitest.mjs"
    project=runtime.PROJECT_ROOT
    start_floor=50*GIB if backend else MIN_START
    docker_root=Path(command(["docker","info","--format","{{.DockerRootDir}}"]))
    require(docker_root.is_absolute(),"Docker storage path")
    free_floor(base,docker_root,start_floor)
    guard.check()
    inputs=root/"build-inputs";private_dir(inputs)
    bootstrap=(HERE/"bootstrap_native_pnpm.mjs").read_bytes()
    layout=(HERE/"qualify_native_layout.mjs").read_bytes()
    version_bytes=encode(versions).encode()
    build_files=[("package.json",manifest),("pnpm-lock.yaml",lock),("pnpm-workspace.yaml",workspace),
                 ("install.sh",installer.encode()),("bootstrap_native_pnpm.mjs",bootstrap),
                 ("qualify_native_layout.mjs",layout),(harness_name,harness),("runtime-versions.json",version_bytes)]
    if backend:
        build_files.extend((name,(HERE/name).read_bytes()) for name in
                           ("autonomous_original_vitest.mjs","qualify_native_jest_layout.mjs"))
    for name,data in build_files:
        frozen(inputs/name,data)
        # Private parent protects host contents; the capability-dropped
        # container root needs read-only access to these public build inputs.
        (inputs/name).chmod(0o644)
    inputs.chmod(0o755)
    # The image must have no volumes or implicit host access. The only mount
    # is freshly created trusted build input, read-only; runtime uses no mount
    # other than its own test pack.
    info=json.loads(command(["docker","image","inspect",IMAGE]))
    require(len(info)==1 and info[0]["Id"]==IMAGE and not info[0]["Config"].get("Volumes"),"unsafe base image")
    seal(root/"build-intent.json",{"base_image":IMAGE,"head":head,"source_blobs":runtime.pins(inventory),
        "manifest_sha256":digest(manifest),"lock_sha256":digest(lock),"workspace_sha256":digest(workspace),
        "installer_sha256":digest(installer.encode()),"bootstrap_sha256":digest(bootstrap),
        "layout_sha256":digest(layout),"harness_sha256":digest(harness),"runtime_versions_sha256":digest(version_bytes),
        **({"backend_build_file_sha256":{name:digest(data) for name,data in build_files}} if backend else {})})
    cid=None;image=None;accepted=False
    try:
        args=["docker","create","--pull=never","--network","bridge","--no-healthcheck","--restart","no",
              "--cap-drop","ALL","--security-opt","no-new-privileges","--pids-limit","96","--memory","2g","--memory-swap","2g",
              "--cpuset-cpus","0-1","--log-driver","none","--user","0:0","--workdir",project,
              "-v",str(inputs)+":/ibis-build:ro,Z","--entrypoint","/bin/sh",IMAGE,"-c",
              "exec env -i PATH=/usr/local/bin:/usr/bin:/bin HOME=/tmp/ibis-provision-home CI=true NODE_ENV=development npm_config_cache=/tmp/ibis-npm-cache npm_config_userconfig=/dev/null npm_config_registry=https://registry.npmjs.org/ /bin/sh /ibis-build/install.sh"]
        cid=command(args,40);require(re.fullmatch(r"[0-9a-f]{64}",cid),"uncertain build container identity")
        seal(root/"container.json",{"id":cid})
        # Store bounded operator diagnostics in a private file; never reveal
        # dependency log contents to models. Monitor disk/cadence while active.
        print("Installing frozen runner dependencies in disposable container...",flush=True)
        with (root/"install.log").open("xb") as log:
            with subprocess.Popen(["docker","start","-a",cid],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT) as child:
                deadline=time.monotonic()+1200
                try:
                    while child.poll() is None:
                        free_floor(base,docker_root,MIN_BUILD)
                        running=sorted(x for x in command(["docker","ps","-q","--no-trunc"]).splitlines() if x!=cid)
                        require(running==guard.running and guard.permitted(),"production inventory or owner scope changed")
                        require(time.monotonic()<deadline and log.tell()<8*2**20,"bounded native build time/log")
                        time.sleep(2)
                    require(child.returncode==0,"frozen dependency install failed; inspect private install.log")
                except BaseException:
                    subprocess.run(["docker","stop","--time","5",cid],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=20)
                    raise
        guard.check()
        free_floor(base,docker_root,MIN_BUILD)
        size=command(["docker","container","inspect","--size","--format","{{.SizeRw}}",cid],50)
        require(re.fullmatch(r"[0-9]+",size) and int(size)<=512*2**20,"native build overlay size bound")
        free_floor(base,docker_root,MIN_FINAL+int(size)+128*2**20)
        command(["docker","cp",cid+":"+project+"/manager.json",str(root/"manager.json")])
        pm=load(root/"manager.json")
        image=command(["docker","commit","--change","WORKDIR "+project,
                       "--change",'ENTRYPOINT ["node"]',"--change",'CMD ["--version"]',
                       "--change","USER "+str(os.getuid())+":"+str(os.getgid()),cid],120)
        require(nr.IMAGE_PATTERN.fullmatch(image) and image!=IMAGE,"native image identity")
        seal(root/"candidate-image.json",{"image":image})
        command(["docker","rm",cid],30);cid=None
        guard.check()
        free_floor(base,docker_root,MIN_FINAL)
        print("Qualifying exact versions and actual "+("Jest/SWC" if backend else "Vitest")+" smoke test (network disabled)...",flush=True)
        def qualify(name,pack):
            directory=root/name;private_dir(directory)
            raw=encode(pack).encode();frozen(directory/"test.mjs",harness)
            frozen(directory/"request-pack.json",raw)
            guard.check()
            result=suite.validate_receipt(NodeImageChecks(directory,image,digest(harness))({"A":raw}),raw,pack)
            guard.check();seal(directory/"receipt.json",result)
            return result
        probe=qualify("probe",{"mode":"probe","versions":versions})
        require(probe["state"]=="runtime_ready",probe["reason"])
        smoke=qualify("smoke",runtime.smoke_pack(head,versions))
        require(smoke["state"]=="suite_passed",smoke["reason"])
        receipt={"schema":runtime.SCHEMA,"image":image,"base_image":IMAGE,"head":head,
                 "source_blobs":runtime.pins(inventory),"projected_manifest_sha256":digest(manifest),
                 "projected_lock_sha256":digest(lock),"workspace_sha256":digest(workspace),
                 "harness_sha256":digest(harness),"versions":versions,"package_manager":pm,"probe":probe,"smoke":smoke}
        runtime.validate_record(receipt,inventory,IMAGE,harness)
        free_floor(base,docker_root,MIN_FINAL)
        tag=("ibis-native-backend-jest:" if backend else "ibis-native-vitest:")+image[7:23]
        command(["docker","tag",image,tag]);seal(root/"approved-candidate.json",receipt);accepted=True
        print("Native runtime candidate qualified: "+image,flush=True)
        print("Owner enrollment receipt: "+str(root/"approved-candidate.json"),flush=True)
        return receipt
    finally:
        if cid is not None and re.fullmatch(r"[0-9a-f]{64}",cid):
            command(["docker","rm","-f",cid],30)
        if image is not None and nr.IMAGE_PATTERN.fullmatch(image) and image!=IMAGE and not accepted:
            command(["docker","image","rm",image],60)


def main():
    os.umask(0o077)
    require(os.getuid()!=0,"Run provisioning as the non-root IBIS operator")
    import sys
    require(sys.argv[1:]==["--owner-build"],"Explicit --owner-build required")
    base=(Path.home()/"llm-benchmark.r4fQz399").resolve(strict=True);state=base/"development-autonomous";private_dir(state)
    with (state/"controller.lock").open("a") as lease,(base/"fbm-coder-19/worker.lock").open("rb") as old:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB);fcntl.flock(old,fcntl.LOCK_EX|fcntl.LOCK_NB)
        _,permitted=discovery_scope(base);guard=HostGuard(base,permitted)
        source=CachedSource(PublicSource(),state/"source-cache",SourceCooldown(state/"source-cooldown.json"))
        head=source.ref("main");commit=source.commit(head);tree=source.tree(commit["tree"]["sha"])
        require(tree["truncated"] is False and tree["sha"]==commit["tree"]["sha"],"complete native source tree")
        inventory={r["path"]:r for r in tree["tree"] if r["type"]=="blob" and r["mode"]=="100644"}
        manifest,lock,workspace,_=suite.inputs(inventory,lambda row:source.blob(row["sha"]))
        require(workspace is not None,"pinned native workspace required")
        pm,pl,pw,versions=nr.projection(manifest,lock,workspace)
        harness=(HERE/"autonomous_original_vitest.mjs").read_bytes()
        parent=state/"owner-native-vitest-builds";private_dir(parent)
        root=Path(tempfile.mkdtemp(prefix=head[:12]+"-",dir=parent));private_dir(root)
        print("Build evidence directory: "+str(root),flush=True)
        require(source.ref("main")==head,"source head changed before native build")
        receipt=build(root,base,guard,pm,pl,pw,harness,head,inventory,versions)
        require(source.ref("main")==head,"source head changed; do not enroll stale candidate")
        guard.check();print(encode(receipt),flush=True)

if __name__=="__main__":
    main()
