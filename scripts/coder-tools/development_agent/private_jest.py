"""Owner-only offline requalification of an existing native backend image.

The private candidate is root-controlled and separate from the active public
source. No pulls, package installation, remote metadata, model, queue writes,
source activation, or privilege changes. A prior receipt is never rewritten.
"""
import fcntl
import os
from pathlib import Path
import sys

from . import backend_jest as jest, backend_jest_lock as lock, backend_jest_observe as observe
from . import local_git_source as local, original_suite
from .fedora import read, seal
from .isolated_checks import NodeImageChecks
from .prepared import require
from .scheduler import digest, encode

CANDIDATE_REPO=Path("/var/lib/ibis-local-source/private-candidate.git")
CANDIDATE_APPROVAL=Path("/var/lib/ibis-local-source/private-candidate.json")
DIRECTORY="owner-private-jest-v1"


def prepare(root,prior,public_head,head,inventory,fetch,base_image,harness,current,runner):
    """Prepare once; fresh passing receipt or no enrollment proposal."""
    require(public_head!=head and prior.get("schema")==1,"private requalification identity")
    observe.validate_enrollment(prior,public_head,inventory,base_image,harness)
    candidate=prior["candidate"];versions=candidate["versions"];image=candidate["image"]
    # Independently reconstruct the exact lockfile projection from authenticated
    # local bytes, not merely version strings or old projected hashes.
    pm,pl,pw,v,_=lock.projection(*lock.inputs(inventory,fetch))
    require(v==versions and [digest(x) for x in (pm,pl,pw)]==
            [candidate[k] for k in ("projected_manifest_sha256","projected_lock_sha256","workspace_sha256")],
            "private dependency projection changed")
    old=prior["qualification"]["pack"]
    pack=jest.collect(head,old["entry"],old["test"],inventory,fetch,versions)
    require(pack=={**old,"head":head} and observe.safe_sources(pack),"private proof inputs changed")
    raw=encode(pack).encode()
    intent={"sha256":digest(raw),"image":image,"harness_sha256":digest(harness)}
    for name in ("test.mjs","request-pack.json","execution-intent.json","receipt.json","worker-enrollment.json"):
        p=root/name
        require(not p.exists() and not p.is_symlink(),"private qualification already started; never repeat")
    current()
    # 'seal' is exclusive; no uncertain runner replay or receipt substitution.
    seal(root/"test.mjs",harness)
    seal(root/"request-pack.json",pack)
    require(read(root/"request-pack.json")==raw,"private proof bytes changed")
    seal(root/"execution-intent.json",intent)
    current()
    result=original_suite.validate_receipt(runner(root,image,harness,raw),raw,pack)
    require(read(root/"test.mjs")==harness and read(root/"request-pack.json")==raw,
            "private proof inputs changed during execution")
    seal(root/"receipt.json",result)
    current()
    require(result["state"]=="suite_passed" and result["cases"],"fresh private backend suite did not pass")
    record={"schema":2,"candidate":candidate,"prior_qualification":prior["qualification"],
            "qualification":{"pack":pack,"intent":intent,"receipt":result},"uncertain":prior["uncertain"]}
    observe.validate_enrollment(record,head,inventory,base_image,harness,public_head=public_head)
    require(len(encode(record).encode())<=2**20,"private runtime enrollment size")
    seal(root/"worker-enrollment.json",record)
    return record


def main():
    require(os.getuid()!=0 and sys.argv[1:]==["--owner-prepare"],
            "explicit non-root private runtime qualification required")
    os.umask(0o077)
    from run_discovered_fbm import discovery_scope,private_dir
    from run_autonomous_development import HostGuard,HERE
    from run_staged_fbm import IMAGE
    base=(Path.home()/"llm-benchmark.r4fQz399").resolve(strict=True)
    state=base/"development-autonomous";private_dir(state)
    with (state/"controller.lock").open("a") as lease,(base/"fbm-coder-19/worker.lock").open("rb") as old:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        fcntl.flock(old,fcntl.LOCK_EX|fcntl.LOCK_NB)
        _,permitted=discovery_scope(base);guard=HostGuard(base,permitted)
        public=local.approved();private=local.approved(CANDIDATE_APPROVAL,CANDIDATE_REPO)
        require(public is not None and not public.private and private is not None and private.private,
                "active public and separate private candidate required")
        phead=public.ref("main");head=private.ref("main")
        require(private.record["public_head"]==phead,"private baseline differs from active public source")
        pinv=public.inventory(public.tree(public.commit(phead)["tree"]["sha"]))
        inv=private.inventory(private.tree(private.commit(head)["tree"]["sha"]))
        harness=(HERE/"autonomous_original_jest.mjs").read_bytes()
        prior=observe.approved(phead,pinv,IMAGE,harness)
        require(prior is not None and prior["schema"]==1,"previous public backend qualification required")
        def current():
            guard.check()
            require(public.ref("main")==phead and private.ref("main")==head
                    and observe.approved(phead,pinv,IMAGE,harness)==prior,"private qualification authority changed")
        def fetch(row):
            guard.check()
            return private.blob(row["sha"])
        def run(root,image,harness,raw):
            return NodeImageChecks(root,image,digest(harness))({"A":raw})
        parent=state/DIRECTORY;private_dir(parent)
        root=parent/head;private_dir(root)
        current()
        value=prepare(root,prior,phead,head,inv,fetch,IMAGE,harness,current,run)
        cases=value["qualification"]["receipt"]["cases"]
        print(encode({"stage":"BF","state":"private_backend_runtime_qualified",
                      "checks":len(cases),"checks_passed":sum(c["passed"] for c in cases),
                      "private_excluded_paths":len(private.excluded),"source_api_blob_requests":0,
                      "enrollment_authorized":False,"verified_repairs":0,"github_writes":False,
                      "production_modified":False,"deployment_authorized":False}),flush=True)


if __name__=="__main__":
    main()
