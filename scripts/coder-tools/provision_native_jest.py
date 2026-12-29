"""Explicit owner-only backend Jest runtime candidate generation.

No worker enrollment, production dependencies, repository scripts or automatic
activation. First qualify immutable projected inputs; optional owner build uses
the same disposable-container guards as Vitest, with a larger storage floor.
"""
import fcntl
import json
import os
from pathlib import Path
import tempfile
import re
import time

from development_agent import backend_jest as jest, backend_jest_lock as lock, backend_jest_observe as observe, original_suite
from development_agent.prepared import require
from development_agent.source_reads import CachedSource, SourceCooldown, ReadThrottled, private_file
from development_agent.fedora import seal, read, load
from development_agent.isolated_checks import NodeImageChecks
from development_agent.scheduler import digest, encode
from provision_native_vitest import build, command, free_floor, MIN_FINAL
from run_autonomous_development import HostGuard, HERE
from run_discovered_fbm import discovery_scope, private_dir
from run_staged_fbm import PublicSource, IMAGE, frozen


def repository_probe(root,head,inventory,fetch,versions,harness,image,current,*,directory=None,frontier=None,excluded=()):
    """One owner-qualification observation; not an autonomous repair or full suite."""
    directory=directory or root/"repository-probe";private_dir(directory);started=time.monotonic()
    entry=test=None;attempted=0
    summary={"stage":"BF","base_commit":head,"image":image,"harness_sha256":digest(harness),
             "state":"backend_jest_repository_probe_deferred","checks":0,"checks_passed":0,
             "verified_repairs":0,"github_writes":False,"production_modified":False,
             "deployment_authorized":False,"full_suite":False,"repository_test_config_used":False}
    try:
        current()
        for candidate,case_file in (jest.candidates(inventory)[:5] if frontier is None else frontier):
            try:
                pack=jest.collect(head,candidate,case_file,inventory,fetch,versions)
                if any(path in pack["files"] for path in excluded):continue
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
        if not attempted:summary["reason"]="no bounded original repository suite eligible"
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


def bind_candidate(parent,name,head,inventory,projected,harness,preflight):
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
    return root,record


def bind_resume(parent,name,head,inventory,projected,harness,preflight):
    root,record=bind_candidate(parent,name,head,inventory,projected,harness,preflight)
    return root,record,resume_directory(root)


def probe_history(root):
    """Inspect private immutable history; never erase an uncertain intent."""
    prior=sorted(p for p in root.iterdir() if p.name.startswith("repository-probe"))
    require(len(prior)<=9,"backend repository history bound")
    executed=[]
    for p in prior:
        require(re.fullmatch(r"repository-probe(?:-(?:resume|alternate)-[1-4])?",p.name)
                and p.is_dir(),"unexpected repository probe evidence")
        private_dir(p)
        intent=p/"execution-intent.json";receipt=p/"receipt.json";summary=p/"summary.json"
        if intent.exists() or intent.is_symlink():
            private_file(intent);executed.append(p)
        else:
            require(not receipt.exists() and not receipt.is_symlink(),"receipt without repository intent")
            if summary.exists() or summary.is_symlink():
                private_file(summary);s=load(summary)
                require(s.get("state")=="backend_jest_repository_probe_deferred" and s.get("attempted")==0,
                        "backend repository history inconsistent")
    return executed


def bound_execution(directory,head,inventory,fetch,versions,harness,image):
    """Reconstruct the prior pack from exact source, not a claimed test result."""
    for name in ("execution-intent.json","request-pack.json","test.mjs"):
        private_file(directory/name)
    raw=read(directory/"request-pack.json");pack=load(directory/"request-pack.json")
    require(read(directory/"test.mjs")==harness and load(directory/"execution-intent.json")
            =={"sha256":digest(raw),"image":image,"harness_sha256":digest(harness)},
            "backend repository prior execution binding")
    require(type(pack) is dict and pack.get("head")==head
            and (pack.get("entry"),pack.get("test")) in jest.candidates(inventory),
            "backend repository prior source/test scope")
    expected=jest.collect(head,pack["entry"],pack["test"],inventory,fetch,versions)
    require(raw==encode(expected).encode() and pack==expected,"backend repository prior pack changed")
    return pack,raw


def alternate_plan(root,head,inventory,fetch,versions,harness,image):
    """One distinct test after exactly one prior receipt-less execution."""
    executed=probe_history(root)
    require(len(executed)==1 and "-alternate-" not in executed[0].name,
            "at most one alternate repository execution")
    original=executed[0]
    receipt=original/"receipt.json"
    require(not receipt.exists() and not receipt.is_symlink(),"prior repository receipt exists; reconcile instead")
    summary=original/"summary.json"
    if summary.exists() or summary.is_symlink():
        private_file(summary);s=load(summary)
        require(s.get("state")=="backend_jest_repository_probe_deferred" and s.get("attempted")==1,
                "prior repository probe already settled")
    pack,raw=bound_execution(original,head,inventory,fetch,versions,harness,image)
    pairs=jest.candidates(inventory)
    index=pairs.index((pack["entry"],pack["test"]))
    require(index<5,"original probe outside initial bounded frontier")
    excluded=(pack["entry"],pack["test"])
    # A separate bounded frontier, excluding both the previous source and
    # test; skip any candidate whose closure still includes either.
    frontier=[pair for pair in pairs[index+1:index+6] if not set(pair)&set(excluded)]
    require(frontier,"no distinct backend repository candidate")
    for i in range(1,5):
        directory=root/f"repository-probe-alternate-{i}"
        if not directory.exists() and not directory.is_symlink():break
    else:raise ValueError("backend alternate resume limit")
    binding={"prior_directory":original.name,"prior_intent_sha256":digest(read(original/"execution-intent.json")),
             "prior_pack_sha256":digest(raw),"excluded":list(excluded),
             "frontier":[list(pair) for pair in frontier],"image":image,"head":head}
    return directory,frontier,excluded,binding


def reconcile_probe(root,head,inventory,fetch,versions,harness,image,current):
    """Settle a saved independent receipt after fresh head validation, no runner."""
    executed=probe_history(root)
    require(executed,"no backend repository execution to reconcile")
    directory=executed[-1]
    # Prefer the one actual alternate execution, if present, not the older
    # uncertain attempt (lexicographic ordering of resume paths is irrelevant).
    alternate=[p for p in executed if "-alternate-" in p.name]
    if alternate:
        require(len(alternate)==1 and len(executed)==2,"backend alternate history inconsistent")
        directory=alternate[0]
    else:require(len(executed)==1,"backend repository execution history inconsistent")
    if alternate:
        original=next(p for p in executed if p!=directory)
        require(not (original/"receipt.json").exists() and not (original/"receipt.json").is_symlink(),
                "original receipt already exists; alternate history inconsistent")
        prior,old_raw=bound_execution(original,head,inventory,fetch,versions,harness,image)
        pairs=jest.candidates(inventory);index=pairs.index((prior["entry"],prior["test"]))
        require(index<5,"original probe outside initial bounded frontier")
        excluded=(prior["entry"],prior["test"])
        frontier=[pair for pair in pairs[index+1:index+6] if not set(pair)&set(excluded)]
        binding={"prior_directory":original.name,"prior_intent_sha256":digest(read(original/"execution-intent.json")),
                 "prior_pack_sha256":digest(old_raw),"excluded":list(excluded),
                 "frontier":[list(pair) for pair in frontier],"image":image,"head":head}
        private_file(directory/"alternate-binding.json")
        require(load(directory/"alternate-binding.json")==binding,"alternate repository binding changed")
    f=directory/"reconciliation.json"
    require(not f.exists() and not f.is_symlink(),"backend repository already reconciled")
    summary=directory/"summary.json"
    if summary.exists() or summary.is_symlink():
        private_file(summary);s=load(summary)
        require(s.get("state")=="backend_jest_repository_probe_deferred" and s.get("attempted")==1,
                "backend repository probe already settled")
    pack,raw=bound_execution(directory,head,inventory,fetch,versions,harness,image)
    if alternate:
        require((pack["entry"],pack["test"]) in frontier and not set(pack["files"])&set(excluded),
                "alternate repository execution overlaps prior scope")
    private_file(directory/"receipt.json")
    receipt=original_suite.validate_receipt(load(directory/"receipt.json"),raw,pack)
    require(receipt["state"] in ("suite_passed","suite_mismatch"),"no completed original suite result")
    current()
    result={"stage":"BF","state":{"suite_passed":"backend_jest_repository_probe_passed",
             "suite_mismatch":"backend_jest_repository_probe_mismatch"}[receipt["state"]],
             "base_commit":head,"image":image,"harness_sha256":digest(harness),
             "path":pack["entry"],"test_path":pack["test"],"attempted":1,
             "checks":len(receipt["cases"]),"checks_passed":sum(x["passed"] for x in receipt["cases"]),
             "reconciled":True,"receipt_sha256":digest(read(directory/"receipt.json")),
             "execution_intent_sha256":digest(read(directory/"execution-intent.json")),
             "verified_repairs":0,"github_writes":False,"production_modified":False,
             "deployment_authorized":False,"full_suite":False,"repository_test_config_used":False}
    seal(f,result);print(encode(result),flush=True)
    return result



def prepare_enrollment(root,head,inventory,fetch,versions,harness,record,current):
    """Seal a proposed enrollment; only root's explicit install enables the worker."""
    executed=probe_history(root)
    require(1<=len(executed)<=2,"backend owner qualification history")
    proof=None;uncertain=[]
    # Bind a settled alternate to exactly the original uncertain intent and
    # the bounded alternate frontier; no credit from a substituted receipt.
    alternate=[p for p in executed if "-alternate-" in p.name]
    if len(executed)==2:
        require(len(alternate)==1,"backend alternate qualification history")
        original=next(p for p in executed if p!=alternate[0])
        require(not (original/"receipt.json").exists() and not (original/"receipt.json").is_symlink(),
                "original receipt already exists; alternate history inconsistent")
        prior,old_raw=bound_execution(original,head,inventory,fetch,versions,harness,record["image"])
        pairs=jest.candidates(inventory);index=pairs.index((prior["entry"],prior["test"]))
        require(index<5,"original probe outside initial bounded frontier")
        excluded=(prior["entry"],prior["test"])
        frontier=[pair for pair in pairs[index+1:index+6] if not set(pair)&set(excluded)]
        binding={"prior_directory":original.name,"prior_intent_sha256":digest(read(original/"execution-intent.json")),
                 "prior_pack_sha256":digest(old_raw),"excluded":list(excluded),
                 "frontier":[list(pair) for pair in frontier],"image":record["image"],"head":head}
        private_file(alternate[0]/"alternate-binding.json")
        require(load(alternate[0]/"alternate-binding.json")==binding,"alternate enrollment binding changed")
        next_pack,_=bound_execution(alternate[0],head,inventory,fetch,versions,harness,record["image"])
        require((next_pack["entry"],next_pack["test"]) in frontier and not set(next_pack["files"])&set(excluded),
                "alternate enrollment scope overlaps prior execution")
    else:
        require(not alternate,"alternate enrollment lacks original intent")
    for directory in executed:
        pack,raw=bound_execution(directory,head,inventory,fetch,versions,harness,record["image"])
        if not alternate:
            require((pack["entry"],pack["test"]) in jest.candidates(inventory)[:5],
                    "owner qualification outside initial bounded frontier")
        intent=load(directory/"execution-intent.json")
        receipt_path=directory/"receipt.json"
        if not receipt_path.exists() and not receipt_path.is_symlink():
            uncertain.append({"pack":pack,"intent":intent})
            continue
        private_file(receipt_path)
        receipt=original_suite.validate_receipt(load(receipt_path),raw,pack)
        require(receipt["state"]=="suite_passed" and proof is None,"passing owner repository test required")
        summary_path=directory/"reconciliation.json"
        if not summary_path.exists() and not summary_path.is_symlink():summary_path=directory/"summary.json"
        private_file(summary_path);summary=load(summary_path)
        require(all(summary.get(k)==v for k,v in {
            "state":"backend_jest_repository_probe_passed","attempted":1,"base_commit":head,
            "image":record["image"],"harness_sha256":digest(harness),
            "path":pack["entry"],"test_path":pack["test"],"checks":len(receipt["cases"]),
            "checks_passed":len(receipt["cases"]),"full_suite":False,"verified_repairs":0,
            "github_writes":False,"production_modified":False,"deployment_authorized":False}.items()),
            "backend owner qualification outcome binding")
        if summary_path.name=="reconciliation.json":
            require(summary.get("reconciled") is True and summary.get("receipt_sha256")==digest(read(receipt_path))
                    and summary.get("execution_intent_sha256")==digest(read(directory/"execution-intent.json")),
                    "backend owner reconciliation binding")
        proof={"pack":pack,"intent":intent,"receipt":receipt}
    require(proof is not None,"no settled passing original backend test")
    value={"schema":observe.SCHEMA,"candidate":record,"qualification":proof,"uncertain":uncertain}
    observe.validate_enrollment(value,head,inventory,IMAGE,harness)
    current()
    path=root/"worker-enrollment.json";frozen(path,encode(value).encode())
    print(encode({"stage":"BF","state":"backend_worker_enrollment_ready","base_commit":head,
                  "image":record["image"],"enrollment_sha256":digest(read(path)),
                  "qualification_checks":len(proof["receipt"]["cases"]),"uncertain_excluded":len(uncertain),
                  "enrollment_authorized":False,"verified_repairs":0,"github_writes":False,
                  "production_modified":False,"deployment_authorized":False}),flush=True)
    print("Owner enrollment proposal: "+str(path),flush=True)

def main():
    import sys
    os.umask(0o077)
    require(os.getuid()!=0,"run as non-root IBIS operator")
    args=sys.argv[1:]
    resume=len(args)==2 and args[0] in ("--owner-resume","--owner-alternate","--owner-reconcile","--owner-enrollment-prepare")
    require(resume or args in (["--owner-prepare"],["--owner-build"]),"explicit owner prepare/build/resume/alternate/reconcile/enrollment-prepare required")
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
            root,receipt=bind_candidate(parent,args[1],head,inventory,(pm,pl,pw),harness,preflight)
            docker_root=Path(command(["docker","info","--format","{{.DockerRootDir}}"]))
            require(docker_root.is_absolute(),"Docker storage path")
            free_floor(base,docker_root,MIN_FINAL)
            guard.check()
            image=receipt["image"]
            info=json.loads(command(["docker","image","inspect",image]))
            require(type(info) is list and len(info)==1 and info[0]["Id"]==image
                    and info[0]["Config"].get("WorkingDir")==jest.PROJECT_ROOT
                    and not info[0]["Config"].get("Volumes"),"unsafe or unavailable backend candidate image")
            print("Continuing repository qualification with existing image: "+image,flush=True)
            if args[0]=="--owner-enrollment-prepare":
                prepare_enrollment(root,head,inventory,fetch,versions,harness,receipt,current)
                guard.check();free_floor(base,docker_root,MIN_FINAL)
                return 0
            if args[0]=="--owner-reconcile":
                summary=reconcile_probe(root,head,inventory,fetch,versions,harness,image,current)
            elif args[0]=="--owner-alternate":
                directory,frontier,excluded,binding=alternate_plan(root,head,inventory,fetch,versions,harness,image)
                private_dir(directory);seal(directory/"alternate-binding.json",binding)
                summary=repository_probe(root,head,inventory,fetch,versions,harness,image,current,
                                         directory=directory,frontier=frontier,excluded=excluded)
            else:
                directory=resume_directory(root)
                summary=repository_probe(root,head,inventory,fetch,versions,harness,image,current,directory=directory)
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
