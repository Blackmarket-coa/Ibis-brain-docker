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
from development_agent.source_reads import CachedSource, SourceCooldown, ReadThrottled
from development_agent.fedora import seal, read
from development_agent.isolated_checks import NodeImageChecks
from development_agent.scheduler import digest, encode
from provision_native_vitest import build
from run_autonomous_development import HostGuard, HERE
from run_discovered_fbm import discovery_scope, private_dir
from run_staged_fbm import PublicSource, IMAGE, frozen


def repository_probe(root,head,inventory,fetch,versions,harness,image,current):
    """One owner-qualification observation; not an autonomous repair or full suite."""
    directory=root/"repository-probe";private_dir(directory);started=time.monotonic()
    entry=test=None;attempted=0
    summary={"stage":"BF","base_commit":head,"image":image,"harness_sha256":digest(harness),
             "state":"backend_jest_repository_probe_deferred","checks":0,"checks_passed":0,
             "verified_repairs":0,"github_writes":False,"production_modified":False,
             "deployment_authorized":False,"full_suite":False,"repository_test_config_used":False}
    try:
        for candidate,case_file in jest.candidates(inventory)[:5]:
            current()
            try:
                pack=jest.collect(head,candidate,case_file,inventory,fetch,versions)
                # Avoid known mock/host-heavy modules before the independently
                # validated AST and actual runner. No inference or scope change.
                if any(re.search(r"\b(?:jest|require|process|globalThis|global|eval|Function)\b",r["source"])
                       for r in pack["files"].values()):continue
            except ReadThrottled:raise
            except (ValueError,KeyError,TypeError):continue
            entry,test=candidate,case_file;attempted=1
            raw=encode(pack).encode();frozen(directory/"test.mjs",harness);frozen(directory/"request-pack.json",raw)
            seal(directory/"execution-intent.json",{"sha256":digest(raw),"image":image,"harness_sha256":digest(harness)})
            current()
            receipt=original_suite.validate_receipt(NodeImageChecks(directory,image,digest(harness))({"A":raw}),raw,pack)
            current();require(read(directory/"request-pack.json")==raw,"backend repository probe pack changed")
            seal(directory/"receipt.json",receipt)
            cases=receipt["cases"]
            summary.update(state={"suite_passed":"backend_jest_repository_probe_passed",
                                  "suite_mismatch":"backend_jest_repository_probe_mismatch",
                                  "deferred":"backend_jest_repository_probe_deferred"}[receipt["state"]],
                           checks=len(cases),checks_passed=sum(x["passed"] for x in cases))
            break
    except ReadThrottled:
        summary["reason"]="source retrieval throttled; no repeated execution"
    except (RuntimeError,ValueError,KeyError,TypeError,OSError):
        current()
        summary["reason"]="backend repository probe incomplete"
    current()
    summary.update(path=entry,test_path=test,attempted=attempted,inclusive_seconds=time.monotonic()-started)
    seal(directory/"summary.json",summary);print(encode(summary),flush=True)


def main():
    import sys
    os.umask(0o077)
    require(os.getuid()!=0,"run as non-root IBIS operator")
    require(sys.argv[1:] in (["--owner-prepare"],["--owner-build"]),"explicit owner prepare/build required")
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
        root=Path(tempfile.mkdtemp(prefix=head[:12]+"-",dir=parent));private_dir(root)
        print("Backend Jest evidence directory: "+str(root),flush=True)
        for name,raw in zip(lock.SOURCE_FILES,(pm,pl,pw)):frozen(root/name,raw)
        current()
        preflight={"stage":"BF","state":"backend_jest_projection_ready","base_commit":head,
                   "source_blobs":jest.pins(inventory),"exact_versions":versions,"closure":counts,
                   "projected_sha256":{name:digest(raw) for name,raw in zip(lock.SOURCE_FILES,(pm,pl,pw))},
                   "candidate_source_test_pairs":len(jest.candidates(inventory)),
                   "harness_sha256":digest(harness),"runtime_qualified":False,
                   "model_requests":0,"verified_repairs":0,"github_writes":False,
                   "production_modified":False,"deployment_authorized":False}
        seal(root/"projection.json",preflight);print(encode(preflight),flush=True)
        if sys.argv[1:] == ["--owner-build"]:
            receipt=build(root,base,guard,pm,pl,pw,harness,head,inventory,versions,backend=True)
            current();print(encode(receipt),flush=True)
            repository_probe(root,head,inventory,fetch,versions,harness,receipt["image"],current)
        else:
            print("Backend dependency projection complete; no install or image build requested.",flush=True)


if __name__=="__main__":main()
