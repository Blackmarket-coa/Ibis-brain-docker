"""Owner-approved, server-local Git draft commits from BF review evidence.

No checkout, source execution, push, live change, or authority advancement.
The private candidate store is never a model input or publication source.
"""
import fcntl
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from . import autonomous as auto
from . import local_git_source as local
from .draft_publisher import REPO, OwnerReviewSource, blob_sha, decode_blob
from .fedora import load, read, seal
from .prepared import require
from .review import DevelopmentReviewReader
from .scheduler import digest, encode
from .source_reads import private_file

DIRECTORY = "owner-local-candidate-v1"
REQUEST = re.compile(r"ibis-discovery-[0-9a-f]{64}")
SHA256 = re.compile(r"[0-9a-f]{64}")
ZERO = "0"*40


def absent(path):
    require(not path.exists() and not path.is_symlink(),
            "local candidate already started; never overwrite")


def private_dir(path):
    path.mkdir(mode=0o700, exist_ok=True)
    require(path.resolve()==path and path.is_dir() and path.stat().st_uid==os.getuid()
            and path.stat().st_mode&0o077==0, "private candidate directory required")


def record_file(path):
    private_file(path)
    return load(path)


def git(repo, args, *, payload=None, index=None, seed=None):
    # Only the exact local authority path is usable during seeding. All
    # subsequent operations have every Git transport disabled.
    env = {"PATH":"/usr/bin:/bin", "HOME":"/nonexistent", "LANG":"C",
           "GIT_CONFIG_NOSYSTEM":"1", "GIT_CONFIG_GLOBAL":"/dev/null",
           "GIT_NO_LAZY_FETCH":"1", "GIT_TERMINAL_PROMPT":"0",
           "GIT_ATTR_NOSYSTEM":"1", "GIT_AUTHOR_NAME":"IBIS Local Draft",
           "GIT_AUTHOR_EMAIL":"ibis-local@localhost",
           "GIT_COMMITTER_NAME":"IBIS Local Draft",
           "GIT_COMMITTER_EMAIL":"ibis-local@localhost"}
    if index is not None:
        env["GIT_INDEX_FILE"]=str(index)
    cmd=[local.GIT,"--no-replace-objects","--literal-pathspecs","-c","core.hooksPath=/dev/null",
         "-c","protocol.allow=never","-c","gc.auto=0","-c","maintenance.auto=false",
         "-c","commit.gpgSign=false","-c","safe.directory="+str(repo)]
    if seed is not None:
        cmd+=["-c","protocol.file.allow=always","-c","safe.directory="+str(seed)]
    result=subprocess.run([*cmd,"--git-dir="+str(repo),*args], input=payload,
                          stdin=subprocess.DEVNULL if payload is None else None,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          env=env, cwd="/", timeout=180)
    require(result.returncode==0 and len(result.stdout)<=local.MAX_REPLY,
            "local candidate Git operation failed")
    return result.stdout


def binding(source, head, tree):
    require(source.private and source.ref("main")==head and local.SHA.fullmatch(head)
            and tree["truncated"] is False and local.SHA.fullmatch(tree["sha"]),
            "private source identity")
    return {"schema":1,"repository":REPO,"head":head,"tree":tree["sha"],
            "public_head":source.record["public_head"]}


def verify_store(root, source, head, tree, current):
    require(root.is_dir() and (root/"candidate.git").is_dir(), "local candidate missing")
    private_dir(root)
    repo=root/"candidate.git"
    private_dir(repo)
    # Reuse the strict complete, local-only Git layout and pin checks.
    candidate=local.LocalGitSource(repo,source.record,current,uid=os.getuid())
    require(candidate.commit(head)["tree"]["sha"]==tree["sha"]
            and candidate.excluded==source.excluded,"local candidate base mismatch")
    config=git(repo,["config","--local","--null","--list"]).split(b"\0")
    require(set(config)=={b"",b"core.repositoryformatversion\n0",
            b"core.filemode\ntrue",b"core.bare\ntrue",
            b"core.hookspath\n/dev/null",b"protocol.allow\nnever"},
            "unexpected local candidate Git configuration")
    require(git(repo,["symbolic-ref","HEAD"])==b"refs/heads/main\n"
            and git(repo,["remote"])==b"","local candidate must have no remote")
    current()
    return repo


def store_check(root, source, head, tree, current):
    want=binding(source,head,tree)
    require(record_file(root/"workspace-receipt.json")==want
            and record_file(root/"workspace-intent.json")==want,
            "local candidate workspace binding changed")
    return verify_store(root,source,head,tree,current)


def source_storage(source):
    total=0
    for directory,_,files in os.walk(source.repo/"objects",followlinks=False):
        for name in files:
            p=Path(directory)/name
            total+=local.trusted(p,source.uid).st_size
            require(total<=2*2**30,"local candidate storage bound")
    return total


def prepare(root, source, head, tree, current):
    private_dir(root)
    for name in ("workspace-intent.json","workspace-receipt.json","candidate.git"):
        absent(root/name)
    want=binding(source,head,tree)
    source_storage(source)
    current()
    seal(root/"workspace-intent.json",want)
    repo=root/"candidate.git"
    # Neither a checkout nor a clone with an origin; seed exactly one ref.
    git(repo,["init","--bare","--template=","--object-format=sha1","--initial-branch=main"])
    git(repo,["config","--local","core.hooksPath","/dev/null"])
    git(repo,["config","--local","protocol.allow","never"])
    git(repo,["fetch","--no-tags","--no-write-fetch-head","--no-recurse-submodules",
              "--no-auto-maintenance",str(source.repo),head+":refs/heads/main"],seed=source.repo)
    current()
    require(git(repo,["rev-parse","--verify","refs/heads/main"])==head.encode()+b"\n"
            and git(repo,["rev-parse",head+"^{tree}"])==tree["sha"].encode()+b"\n"
            and git(repo,["for-each-ref","--format=%(refname)"])==b"refs/heads/main\n",
            "local candidate seed mismatch")
    # Never retry an uncertain seed; check complete local object structure
    # before sealing the workspace receipt.
    require(git(repo,["fsck","--full","--strict","--no-reflogs","--unreachable"])==b"",
            "unexpected candidate Git objects")
    current()
    verify_store(root,source,head,tree,current)
    seal(root/"workspace-receipt.json",want)
    return want


def evidence(state, source, head, inventory, request, review):
    """Rebind a real BF plan, frozen test and owner-reviewed artifact."""
    require(REQUEST.fullmatch(request), "BF request identity required")
    root=state/(request+"-"+head+"-bf1")
    require(root.resolve()==root and root.is_dir() and root.stat().st_uid==os.getuid()
            and root.stat().st_mode&0o077==0, "private BF evidence required")
    def raw(name):
        p=root/name
        require(p.resolve()==p,"unsafe review evidence path")
        private_file(p)
        return read(p)
    plan_bytes=raw("plan.json")
    plan=auto.strict_json(plan_bytes)
    path=plan["path"]
    require(plan["request"]==request and plan["base_commit"]==head
            and "qualification" not in plan and auto.eligible_path(path)
            and path in inventory and path not in source.excluded
            and inventory[path]["mode"]=="100644" and inventory[path]["type"]=="blob",
            "review outside active BF source scope")
    before=raw("baseline.ts")
    tests=raw("tests.json")
    spec=auto.strict_json(tests)
    require(spec.pop("path")==path,"test path changed")
    auto.validate_tests(spec)
    require(blob_sha(before)==inventory[path]["sha"]==plan["blob"]
            and source.blob(plan["blob"])==before and digest(before)==plan["source_sha256"]
            and digest(tests)==plan["test_sha256"],"review base or tests changed")
    auto.red_green_baseline(auto.test_receipt(plan["baseline"],before,tests,spec),spec)
    require(auto.review_ok(auto.object_response(raw("test-review.response.json"))),
            "test review not approved")

    status,bases=review.snapshot(request)
    require(status["request"]==request and status["owner_status"]=="awaiting_review"
            and status["scheduler_initialized"] is True and status["deployment_authorized"] is False
            and bases=={path:digest(before)} and set(status["tasks"])=={"A"}
            and status["tasks"]["A"]["state"]=="verified"
            and set(status["publication_index"])=={path},"complete BF owner review required")
    a=review.artifact(request,path)
    candidate=decode_blob(a["content_base64"])
    require(a["request"]==request and a["path"]==path and a["deployment_authorized"] is False
            and a["sha256"]==status["publication_index"][path]==digest(candidate)
            and candidate!=before,"review artifact changed")
    # The worker already gates preservation and native controls before its
    # verified outbox settlement. Independently bind the actual positive
    # attempt to the same authored patch, red/green checks and review bytes.
    n=status["tasks"]["A"]["attempts"]
    require(type(n) is int and n in (1,2),"review attempt identity")
    prefix="attempt-"+str(n)+"/"
    grade=auto.strict_json(raw(prefix+"grade.json"))
    response=raw(prefix+"settlement-response.json")
    require(grade["pass"] is True and grade["candidate_sha256"]==digest(candidate)
            and grade["response_sha256"]==digest(response)
            and grade["binding"]["attempt"]==n
            and raw(prefix+"artifact.ts")==candidate
            and candidate==auto.apply_edits(before,auto.object_response(response)),
            "authored repair evidence changed")
    result=auto.test_receipt(auto.strict_json(raw(prefix+"test-result.json")),candidate,tests,spec)
    require(auto.candidate_green(plan["baseline"],result,spec)
            and auto.review_ok(auto.object_response(raw(prefix+"review.response.json"))),
            "positive repair evidence required")
    require(review.snapshot(request)==(status,bases)
            and review.artifact(request,path)==a and source.ref("main")==head,
            "review or source changed")
    return {"request":request,"base_commit":head,"path":path,
            "base_sha256":digest(before),"base_blob":blob_sha(before),
            "plan_sha256":digest(plan_bytes),"artifact_sha256":digest(candidate),
            "artifact_blob":blob_sha(candidate)},candidate


def commit_draft(root, repo, head, approved, candidate, current):
    """Atomic new local ref from the exact approved single-file artifact."""
    request=approved["request"]; path=approved["path"]
    require(REQUEST.fullmatch(request) and auto.eligible_path(path)
            and approved["base_commit"]==head and local.SHA.fullmatch(head)
            and SHA256.fullmatch(approved["plan_sha256"])
            and approved["artifact_sha256"]==digest(candidate)
            and approved["artifact_blob"]==blob_sha(candidate)
            and local.SHA.fullmatch(approved["base_blob"])
            and approved["base_blob"]!=approved["artifact_blob"],
            "local commit approval binding")
    current()
    require(git(repo,["rev-parse","--verify","refs/heads/main"])==head.encode()+b"\n"
            and git(repo,["ls-tree","-z",head,"--",path])==
                ("100644 blob "+approved["base_blob"]+"\t"+path+"\0").encode()
            and digest(git(repo,["cat-file","blob",approved["base_blob"]]))==approved["base_sha256"],
            "local candidate base bytes changed")
    dest=root/request
    private_dir(dest)
    for name in ("commit-intent.json","commit-receipt.json"):
        absent(dest/name)
    ref="refs/heads/drafts/"+request
    require(git(repo,["for-each-ref","--format=%(refname)",ref])==b"",
            "local draft ref already exists")
    seal(dest/"commit-intent.json",approved)
    current()
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        index=Path(tmp)/"index"
        git(repo,["read-tree",head],index=index)
        blob=git(repo,["hash-object","-w","--stdin"],payload=candidate).decode().strip()
        require(blob==approved["artifact_blob"],"local candidate blob mismatch")
        git(repo,["update-index","--cacheinfo","100644",blob,path],index=index)
        tree=git(repo,["write-tree"],index=index).decode().strip()
        require(local.SHA.fullmatch(tree),"local candidate tree identity")
        # commit-tree writes an unreachable object first, never a branch.
        commit=git(repo,["commit-tree",tree,"-p",head,"-m","IBIS owner-approved local repair"]).decode().strip()
    require(local.SHA.fullmatch(commit)
            and git(repo,["rev-list","--parents","-n","1",commit])==(commit+" "+head+"\n").encode()
            and git(repo,["rev-parse",commit+"^{tree}"])==tree.encode()+b"\n"
            and git(repo,["diff-tree","--no-commit-id","--name-only","--no-renames","-r","-z",head,commit])==(path+"\0").encode()
            and git(repo,["ls-tree","-z",commit,"--",path])==
                ("100644 blob "+blob+"\t"+path+"\0").encode()
            and git(repo,["cat-file","blob",blob])==candidate,
            "local candidate commit scope mismatch")
    current()
    git(repo,["update-ref",ref,commit,ZERO])
    current()
    require(git(repo,["rev-parse","--verify",ref])==commit.encode()+b"\n"
            and git(repo,["rev-parse","--verify","refs/heads/main"])==head.encode()+b"\n",
            "local draft ref identity")
    receipt={**approved,"local_commit":commit,"tree":tree,"ref":ref,
             "production_modified":False,"github_writes":False,"deployment_authorized":False}
    seal(dest/"commit-receipt.json",receipt)
    return receipt


def main():
    args=sys.argv[1:]
    require(os.getuid()!=0 and (args==["--owner-prepare"]
            or len(args)==2 and args[0]=="--owner-preview" and REQUEST.fullmatch(args[1])
            or len(args)==4 and args[0]=="--owner-commit" and REQUEST.fullmatch(args[1])
            and all(SHA256.fullmatch(x) for x in args[2:])),
            "explicit owner preparation, preview or hash-bound commit required")
    os.umask(0o077)
    from run_discovered_fbm import discovery_scope
    from run_autonomous_development import HostGuard
    base=(Path.home()/"llm-benchmark.r4fQz399").resolve(strict=True)
    state=base/"development-autonomous"
    private_dir(state)
    with (state/"controller.lock").open("a") as lease,(base/"fbm-coder-19/worker.lock").open("rb") as old:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        fcntl.flock(old,fcntl.LOCK_EX|fcntl.LOCK_NB)
        _,permitted=discovery_scope(base)
        guard=HostGuard(base,permitted)
        source=local.approved()
        require(source is not None and source.private,"owner-enrolled private authority required")
        head=source.ref("main"); tree=source.tree(source.commit(head)["tree"]["sha"])
        inventory=source.inventory(tree)
        def current():
            guard.check()
            require(source.ref("main")==head,"local candidate source changed")
        guard.check(initial=True)
        parent=base/DIRECTORY
        private_dir(parent)
        root=parent/head
        if args[0]=="--owner-prepare":
            require(shutil.disk_usage(base).free >= 48*2**30+2*source_storage(source)+128*2**20,
                    "insufficient exact free space for local candidate seed")
            prepare(root,source,head,tree,current)
            status="owner_local_candidate_ready"
        else:
            repo=store_check(root,source,head,tree,current)
            review=OwnerReviewSource(DevelopmentReviewReader(base/"owner-console/owner.sqlite",
                base/"ibis-ledger-setup.cE1ExqRG/service/sources.json",base/"owner-console/development-plans"))
            approval,candidate=evidence(state,source,head,inventory,args[1],review)
            if args[0]=="--owner-preview":
                # Only digests/path for the owner to match against the existing
                # authenticated review. No private head or raw code in output.
                print(encode({k:approval[k] for k in ("request","path","plan_sha256","artifact_sha256")}))
                return
            require(args[2:]==[approval["plan_sha256"],approval["artifact_sha256"]],
                    "explicit review digest mismatch")
            def still_current():
                current()
                require(store_check(root,source,head,tree,current)==repo,"local candidate changed")
                require(evidence(state,source,head,inventory,args[1],review)==(approval,candidate),
                        "local repair review changed")
            commit_draft(root,repo,head,approval,candidate,still_current)
            status="owner_local_candidate_committed"
        print(encode({"stage":"BF","state":status,"local_only":True,
                      "production_modified":False,"github_writes":False,
                      "deployment_authorized":False,"source_authority_modified":False,
                      "verified_repairs":0}),flush=True)

if __name__=="__main__":
    try:
        main()
    except Exception:
        # Never emit private paths, commit identities, model data or Git stderr.
        print(encode({"stage":"BF","state":"owner_local_candidate_deferred",
                      "production_modified":False,"github_writes":False,
                      "deployment_authorized":False,"verified_repairs":0}),flush=True)
        raise SystemExit(1)
