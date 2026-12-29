"""Explicit owner-only backend Jest runtime candidate generation.

No worker enrollment, production dependencies, repository scripts or automatic
activation. First qualify immutable projected inputs; optional owner build uses
the same disposable-container guards as Vitest, with a larger storage floor.
"""
import fcntl
import os
from pathlib import Path
import tempfile
import re
import time

from development_agent import backend_jest as jest, backend_jest_lock as lock, original_suite
from development_agent.prepared import require
from development_agent.source_reads import CachedSource, SourceCooldown, ReadThrottled, private_file
from development_agent.fedora import seal, read, load
from development_agent.isolated_checks import NodeImageChecks
from development_agent.scheduler import digest, encode
from provision_native_vitest import build, command, free_floor, MIN_FINAL
from run_autonomous_development import HostGuard, HERE
from run_discovered_fbm import discovery_scope, private_dir
from run_staged_fbm import PublicSource, IMAGE, frozen


def repository_probe(root,head,inventory,fetch,versions,harness,image,current,*,directory=None):
    """One owner-qualification observation; not an autonomous repair or full suite."""
    directory=directory or root/"repository-probe";private_dir(directory);started=time.monotonic()
    entry=test=None;attempted=0
    summary={"stage":"BF","base_commit":head,"image":image,"harness_sha256":digest(harness),
             "state":"backend_jest_repository_probe_deferred","checks":0,"checks_passed":0,
             "verified_repairs":0,"github_writes":False,"production_modified":False,
             "deployment_authorized":False,"full_suite":False,"repository_test_config_used":False}
    try:
        current()
        for candidate,case_file in jest.candidates(inventory)[:5]:
            try:
                pack=jest.collect(head,candidate,case_file,inventory,fetch,versions)
                # Avoid known mock/host-heavy modules before the independently
                # validated AST and actual runner. No inference or scope change.
                if any(re.search(r"\b(?:jest|require|process|globalThis|global|eval|Function)\b",r["source"])
                       for r in pack["files"].values()):continue
            except ReadThrottled:raise
            except (ValueError,KeyError,TypeError):continue
            entry,test=candidate,case_file
            raw=encode(pack).encode();frozen(directory/"test.mjs",harness);frozen(directory/"request-pack.json",raw)
            current()
            seal(directory/"execution-intent.json",{"sha256":digest(raw),"image":image,"harness_sha256":digest(harness)})
            attempted=1
            receipt=original_suite.validate_receipt(NodeImageChecks(directory,image,digest(harness))({"A":raw}),raw,pack)
            require(read(directory/"request-pack.json")==raw,"backend repository probe pack changed")
            seal(directory/"receipt.json",receipt)
            current()
            cases=receipt["cases"]
            summary.update(state={"suite_passed":"backend_jest_repository_probe_passed",
                                  "suite_mismatch":"backend_jest_repository_probe_mismatch",
                                  "deferred":"backend_jest_repository_probe_deferred"}[receipt["state"]],
                           checks=len(cases),checks_passed=sum(x["passed"] for x in cases))
            break
    except ReadThrottled as exc:
        summary.update(reason="source retrieval throttled; no repeated execution",retry_after_epoch=exc.until)
    except (RuntimeError,ValueError,KeyError,TypeError,OSError):
        summary["reason"]="backend repository probe incomplete"
    summary.update(path=entry,test_path=test,attempted=attempted,inclusive_seconds=time.monotonic()-started)
    seal(directory/"summary.json",summary);print(encode(summary),flush=True)
    return summary


def resume_directory(root):
    """A pre-execution deferral is resumable; uncertain executions never repeat."""
    prior=sorted(p for p in root.iterdir() if p.name.startswith("repository-probe"))
    require(len(prior)<5,"backend repository resume limit")
    for p in prior:
        require(re.fullmatch(r"repository-probe(?:-resume-[1-4])?",p.name) is not None
                and p.is_dir(),"unexpected repository probe evidence")
        private_dir(p)
        for name in ("execution-intent.json","receipt.json"):
            f=p/name
            require(not f.exists() and not f.is_symlink(),"backend repository execution already recorded; never repeat")
        f=p/"summary.json"
        if f.exists() or f.is_symlink():
            private_file(f);summary=load(f)
            require(summary.get("state")=="backend_jest_repository_probe_deferred"
                    and summary.get("attempted")==0,"backend repository probe already settled")
    for i in range(1,5):
        directory=root/f"repository-probe-resume-{i}"
        if not directory.exists() and not directory.is_symlink():return directory
    raise ValueError("backend repository resume limit")


def bind_resume(parent,name,head,inventory,projected,harness,preflight):
    """Revalidate the actual immutable build evidence against present pinned source."""
    require(re.fullmatch(re.escape(head[:12])+r"-[a-z0-9_]{8}",name),"backend candidate directory identity")
    root=parent/name
    require(root.is_dir(),"backend candidate directory missing");private_dir(root)
    def evidence(rel):
        path=root/rel;private_file(path);return load(path)
    require(evidence("projection.json")==preflight,"backend projection evidence changed")
    for name,raw in zip(lock.SOURCE_FILES,projected):
        private_file(root/name);require(read(root/name,16*2**20)==raw,"backend projected bytes changed")
    record=evidence("approved-candidate.json")
    image=jest.validate_record(record,inventory,IMAGE,harness)
    require(record["head"]==head and record["versions"]==preflight["exact_versions"],"backend candidate head/version changed")
    require([record[k] for k in ("projected_manifest_sha256","projected_lock_sha256","workspace_sha256")]
            ==[digest(raw) for raw in projected],"backend candidate projection identity")
    require(evidence("candidate-image.json")=={"image":image},"backend candidate image changed")
    for name,pack in (("probe",{"mode":"probe","versions":record["versions"]}),
                      ("smoke",jest.smoke_pack(head,record["versions"]))):
        private_dir(root/name)
        require(read(root/name/"request-pack.json")==encode(pack).encode()
                and read(root/name/"test.mjs")==harness
                and evidence(name+"/receipt.json")==record[name],"backend native qualification evidence changed")
    return root,record,resume_directory(root)


def main():
    import sys
    os.umask(0o077)
    require(os.getuid()!=0,"run as non-root IBIS operator")
    args=sys.argv[1:]
    resume=len(args)==2 and args[0]=="--owner-resume"
    require(resume or args in (["--owner-prepare"],["--owner-build"]),"explicit owner prepare/build/resume required")
    base=(Path.home()/"llm-benchmark.r4fQz399").resolve(strict=True)
    state=base/"development-autonomous";private_dir(state)
    with (state/"controller.lock").open("a") as lease,(base/"fbm-coder-19/worker.lock").open("rb") as old:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB);fcntl.flock(old,fcntl.LOCK_EX|fcntl.LOCK_NB)
        _,permitted=discovery_scope(base);guard=HostGuard(base,permitted)
        source=CachedSource(PublicSource(),state/"source-cache",SourceCooldown(state/"source-cooldown.json"))
        def current():
            guard.check();require(source.ref("main")==head,"backend source head changed")
        head=source.ref("main");commit=source.commit(head);tree=source.tree(commit["tree"]["sha"])
        require(tree["truncated"] is False and tree["sha"]==commit["tree"]["sha"],"complete backend source tree")
        inventory={row["path"]:row for row in tree["tree"] if row["type"]=="blob" and row["mode"]=="100644"}
        def fetch(row):
            guard.check();return source.blob(row["sha"])
        pm,pl,pw,versions,counts=lock.projection(*lock.inputs(inventory,fetch))
        harness=(HERE/"autonomous_original_jest.mjs").read_bytes()
        parent=state/"owner-native-jest-builds";private_dir(parent)
        preflight={"stage":"BF","state":"backend_jest_projection_ready","base_commit":head,
                   "source_blobs":jest.pins(inventory),"exact_versions":versions,"closure":counts,
                   "projected_sha256":{name:digest(raw) for name,raw in zip(lock.SOURCE_FILES,(pm,pl,pw))},
                   "candidate_source_test_pairs":len(jest.candidates(inventory)),
                   "harness_sha256":digest(harness),"runtime_qualified":False,
                   "model_requests":0,"verified_repairs":0,"github_writes":False,
                   "production_modified":False,"deployment_authorized":False}
        if resume:
            root,receipt,directory=bind_resume(parent,args[1],head,inventory,(pm,pl,pw),harness,preflight)
            docker_root=Path(command(["docker","info","--format","{{.DockerRootDir}}"]))
            require(docker_root.is_absolute(),"Docker storage path")
            free_floor(base,docker_root,MIN_FINAL)
            guard.check()
            print("Resuming repository qualification with existing image: "+receipt["image"],flush=True)
            summary=repository_probe(root,head,inventory,fetch,versions,harness,receipt["image"],current,directory=directory)
            guard.check();free_floor(base,docker_root,MIN_FINAL)
            return probe_exit(summary)
        root=Path(tempfile.mkdtemp(prefix=head[:12]+"-",dir=parent));private_dir(root)
        print("Backend Jest evidence directory: "+str(root),flush=True)
        for name,raw in zip(lock.SOURCE_FILES,(pm,pl,pw)):frozen(root/name,raw)
        current()
        seal(root/"projection.json",preflight);print(encode(preflight),flush=True)
        if args == ["--owner-build"]:
            receipt=build(root,base,guard,pm,pl,pw,harness,head,inventory,versions,backend=True)
            print(encode(receipt),flush=True)
            summary=repository_probe(root,head,inventory,fetch,versions,harness,receipt["image"],current)
            guard.check()
            return probe_exit(summary)
        else:
            print("Backend dependency projection complete; no install or image build requested.",flush=True)


def probe_exit(summary):
    if summary["state"] in ("backend_jest_repository_probe_passed","backend_jest_repository_probe_mismatch"):
        return 0
    return 75 if "retry_after_epoch" in summary else 1


if __name__=="__main__":
    try:raise SystemExit(main())
    except ReadThrottled as exc:
        print(encode({"stage":"BF","state":"backend_jest_source_read_deferred",
                      "retry_after_epoch":exc.until,"reason":"honoring GitHub public read cooldown",
                      "verified_repairs":0,"production_modified":False,"deployment_authorized":False,
                      "github_writes":False}),flush=True)
        raise SystemExit(75)
