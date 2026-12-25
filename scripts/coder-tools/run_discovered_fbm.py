"""First live scoped discovery-to-review dispatcher. Explicit operator activation only.

Run on Fedora as the existing non-root operator. Resumes the same durable plan;
never enables legacy workers, publishes to GitHub or deploys. The first supported
recipe is deliberately pinned to FBM #97 Written Reviews at the reviewed commit.
Other discovered work remains paused until independently qualified.
"""
import argparse
import base64
import fcntl
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import time

from run_staged_fbm import PublicSource, MODEL_PINS, IMAGE, frozen, b64
from development_agent.discovery import ACCEPTANCE, PublicGitHub, discover_parent, finding, parse_config
from development_agent.draft_publisher import REPO, blob_sha
from development_agent.fedora import seal, read, load
from development_agent.live_intake import admission
from development_agent.owner import OwnerDevelopment
from development_agent.prepared import require, strict_json
from development_agent.review import DevelopmentReviewReader
from development_agent.scheduler import digest, encode
from development_agent.staged import StagedDevelopment, verify_source
from followups import create_followup

ISSUE = 97
COMMIT = "faee8f75411f296c031e7154f0e11f14a78f1656"
PATH = "storefront/src/app/[locale]/(main)/user/reviews/written/page.tsx"
BLOB = "093187e041f75bb6d7f4acb870f8b06c8a7be002"
SIGNAL = finding(REPO,"issue",ISSUE,f"Investigate open GitHub issue {REPO}#{ISSUE}.","normal",{"number":ISSUE})
REQUEST = SIGNAL["request"]
ROOT = "model-lab-development-ba-fbm97"
GOOD = ["signed_out","auth_pending","auth_error","reviews_error","review_failure_flag",
        "success","empty","metadata","navigation"]
RECOVER = ["recover_"+n for n in ("network","rate","server","edge","statusCode","response","cause")]
REFUSE = ["propagate_"+n for n in ("unauthorized","forbidden","bad","missing","outside","priority","invalid")]
ANCHOR = b"  const orders = await listOrders()\n"
RECOVERY = """  if (orders === null) {
    return <AccountLoadingState title="Reviews" description="We couldn't load your reviews. Please try again in a moment." />
  }
"""
BOUNDARY = """  const orders = await listOrders().catch((error: unknown) => {
    const failure = error as {
      status?: number
      statusCode?: number
      response?: { status?: number }
      cause?: { status?: number }
    } | null | undefined
    const status =
      failure?.status ??
      failure?.statusCode ??
      failure?.response?.status ??
      failure?.cause?.status
    if (
      status !== undefined &&
      status !== 429 &&
      !(typeof status === "number" && status >= 500 && status <= 599)
    ) {
      throw error
    }
    return null
  })
"""

def pack_for(raw, harness):
    require(blob_sha(raw) == BLOB and raw.count(ANCHOR) == 1, "exact approved source required")
    correct = raw.replace(ANCHOR,(BOUNDARY+RECOVERY).encode())
    broad = raw.replace(ANCHOR,("  const orders = await listOrders().catch(() => null)\n"+RECOVERY).encode())
    return {"request":REQUEST,"base_commit":COMMIT,"capacity":1,"image":IMAGE,
            "harness_sha256":digest(harness),"integration_checks":["preserved"],
            "tasks":[{"id":"A","path":PATH,"base":b64(raw),"reference":"p2","reviewed":["p2"],
            "choices":{"p1":b64(broad),"p2":b64(correct),"p3":b64(raw)},
            "requirements":("Only handle listOrders rejections with no status, 429 or numeric 500–599 "
                            "by showing the existing Reviews account loading state with a generic retry description. "
                            "Use first non-nullish status/statusCode/response.status/cause.status. "
                            "Propagate all other statuses unchanged. Preserve authentication, getReviews behavior, "
                            "success/empty results, metadata and navigation. Do not expose backend details."),
            "checks":GOOD+RECOVER+REFUSE}]}

def check_preflight(receipt):
    red=receipt["baseline"]["checks"]["A"]
    green=receipt["reference"]["checks"]["A"]
    require(set(red)==set(green)==set(GOOD+RECOVER+REFUSE) and
            all(red[n] is True for n in GOOD+REFUSE) and all(red[n] is False for n in RECOVER) and
            all(v is True for v in green.values()), "unexpected baseline/reference behavior")

def current_issue(api, source_api):
    require(source_api.ref("main")==COMMIT, "FBM main moved; requalify this recipe")
    row=api.get(REPO,"/issues/"+str(ISSUE))
    require(row.get("number")==ISSUE and row.get("state")=="open" and "pull_request" not in row,
            "issue no longer eligible")

def private_dir(path):
    path.mkdir(mode=0o700,exist_ok=True)
    require(path.resolve()==path and path.is_dir() and path.stat().st_uid==os.getuid()
            and path.stat().st_mode&0o077==0, "private owned development directory required")

def runtime(base, root):
    old=base/"model-lab-07d-g-ij-tdd-u.EgEibbGn"
    for manifest in ("workflow.sha256","runtime.sha256"):
        subprocess.run(["sha256sum","-c",manifest],cwd=old,check=True,stdout=subprocess.DEVNULL)
    archived={line.split()[1].lstrip("*"):line.split()[0] for line in (old/"workflow.sha256").read_text().splitlines()}
    engine=Path("/opt/ibis-runtime/llama.cpp/b12977/llama-server")
    model=base/"models/Qwen4-35B-A3B-Q8_0/Qwen4-35B-A3B-Q8_0-00001-of-00003.gguf"
    pins={str(engine):(old/"runtime.sha256").read_text().split()[0]}
    private_dir(root/"bin")
    for name in ("wave.py","review.py","stream_decoder.py"):
        raw=read(old/"bin"/name);pin=archived["bin/"+name]
        require(digest(raw)==pin,"archive runtime mismatch")
        frozen(root/"bin"/name,raw);pins[str(root/"bin"/name)]=pin
    for i,pin in enumerate(MODEL_PINS,1):
        pins[str(model.with_name(model.name.replace("00001",f"{i:05}")))]=pin
    return engine,model,pins

def discovery_scope(base):
    root=base/"development-discovery"
    cfg=root/"config.json"
    require(root.resolve()==root and root.stat().st_uid==os.getuid() and root.stat().st_mode&0o077==0
            and cfg.stat().st_uid==os.getuid() and cfg.stat().st_mode&0o077==0,"private discovery configuration")
    raw=read(cfg,16384)
    config=parse_config(strict_json(raw))
    sources=[s for s in config["sources"] if s["repository"]==REPO]
    require(len(sources)==1,"FBM outside approved discovery scope")
    def permitted():
        return not (root/"PAUSED").exists() and (root/"INTAKE_ENABLED").is_file() and read(cfg,16384)==raw
    return sources[0],permitted

def existing(owner):
    with owner._transaction() as db:
        # No CREATE of the admission table for read-only presence check.
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='owner_development_admissions'").fetchone():
            return db.execute("SELECT 1 FROM owner_development_admissions WHERE request=?",(REQUEST,)).fetchone() is not None
        return False

def main(activate):
    os.umask(0o077)
    require(os.getuid()!=0,"non-root lab operator required")
    base=(Path.home()/"llm-benchmark.r4fQz399").resolve(strict=True)
    root=base/ROOT;private_dir(root)
    with (root/"operator.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (root/"summary.json").exists():
            print(json.dumps(load(root/"summary.json"),indent=2));return
        if not (root/"started.json").exists(): seal(root/"started.json",{"epoch":time.time()})
        started=load(root/"started.json")["epoch"]
        source,permitted=discovery_scope(base)
        db=base/"owner-console/owner.sqlite";policy=base/"ibis-ledger-setup.cE1ExqRG/service/sources.json"
        plans=base/"owner-console/development-plans"
        owner=OwnerDevelopment(db,policy,plans)
        parent=discover_parent(db,policy,source)
        already=existing(owner)
        require(already or (activate and permitted()),"explicit activation and approved discovery required")
        api=PublicSource();issues=PublicGitHub()
        if not already: current_issue(issues,api)
        running=sorted(subprocess.check_output(["docker","ps","-q","--no-trunc"],text=True).splitlines())
        for name in ("fbm-coder-19","owner-task-dispatch"):
            require((base/name/"PAUSED").is_file(),"legacy worker pause missing")
        require(subprocess.check_output(["getenforce"],text=True).strip()=="Enforcing","SELinux not enforcing")
        frozen(root/"running.json",encode(running).encode())
        print("=== LIVE DISCOVERED WORK: FBM #97 ===",flush=True)
        engine,model,pins=runtime(base,root)
        prepared=root/"prepared";private_dir(prepared)
        p=prepared/"A.source"
        raw=read(p) if p.exists() else api.blob(BLOB)
        require(blob_sha(raw)==BLOB,"source pin mismatch");frozen(p,raw)
        harness=read(Path(__file__).with_name("discovered_fbm_test.mjs"))
        frozen(prepared/"test.mjs",harness)
        pack=pack_for(raw,harness);encoded=encode(pack).encode();frozen(prepared/"pack.json",encoded)
        stage=StagedDevelopment.fedora(owner=owner,base=base,root=root,engine=engine,model=model,
                                       pins=pins,running=running,pack_sha256=digest(encoded))
        if not already:
            with stage._lease():
                verify_source(stage.work,api)
                pre=stage.work.prepare()
                check_preflight(pre)
                require(activate and permitted(),"discovery paused or approval missing")
                current_issue(issues,api)
                print("Independent red-green: "+str(sum(pre["baseline"]["checks"]["A"].values()))+
                      "/"+str(len(GOOD+RECOVER+REFUSE))+" -> "+str(sum(pre["reference"]["checks"]["A"].values())),flush=True)
                # Only create this exact observed issue if max-new intake has not reached it yet.
                with sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True) as conn:
                    present=conn.execute("SELECT 1 FROM tasks WHERE request=?",(REQUEST,)).fetchone()
                if not present:
                    require(permitted(),"intake paused")
                    create_followup(db,policy,request=REQUEST,parent_request=parent["request"],
                                    instruction=SIGNAL["instruction"],acceptance=ACCEPTANCE,priority=SIGNAL["priority"],
                                    start_paused=True,expected_parent_scope_sha256=source["parent_scope_sha256"])
                subprocess.run(["sudo","-v"],check=True)
                require(permitted(),"discovery paused")
                result=admission(stage.work,source,SIGNAL,allow_new=True)
        else:
            result=admission(stage.work,source,SIGNAL,allow_new=False)
            if result["owner_status"] in ("queued","cancelled"):
                subprocess.run(["sudo","-v"],check=True)
        print("Owner admission: "+json.dumps(result),flush=True)
        last=None;last_time=0
        while True:
            view=owner.view(REQUEST)
            if view["owner_status"]=="queued" and not all(t["state"]=="verified" for t in view["tasks"].values()):
                if owner.active_wave(REQUEST) is None:
                    require(permitted(),"discovery paused; no new wave")
                    current_issue(issues,api)
                    subprocess.run(["sudo","-v"],check=True)
            state=stage.tick()
            now=time.monotonic()
            if state!=last or now-last_time>=15:
                print(json.dumps(state),flush=True);last=state;last_time=now
            if state["state"] in ("awaiting_review","blocked","paused","cancelled"):break
            time.sleep(2)
        stage.runner.guard()
        status=DevelopmentReviewReader(db,policy,plans).status(REQUEST)
        view=owner.view(REQUEST)
        verified=sum(t["state"]=="verified" for t in view["tasks"].values())
        if state["state"]=="awaiting_review":
            require(verified==1,"review component missing")
            artifact=DevelopmentReviewReader(db,policy,plans).artifact(REQUEST,PATH)
            candidate=base64.b64decode(artifact["content_base64"],validate=True)
            require(digest(candidate)==view["publication_index"][PATH],"review artifact mismatch")
            frozen(root/"A.verified.tsx",candidate)
        elapsed=time.time()-started
        summary={"stage":"BA","request":REQUEST,"state":state["state"],"completed":state["state"]=="awaiting_review",
                 "status":status,"verified_repairs":verified,"expected_repairs":1,"inclusive_wall_seconds":elapsed,
                 "verified_repairs_per_hour":verified*3600/elapsed if elapsed>0 else None,
                 "scope":"live owner ledger; one independently prepared finite source repair; isolated full TSX fixture checks; not full issue/browser/authentication or repository suite",
                 "model_selected_trusted_edit":True,"production_modified":False,"deployment_authorized":False,
                 "github_writes":False,"automatic_unrestricted_dispatch":False}
        # Paused or cancelled means owner action required, not a successful closure.
        if summary["completed"] or state["state"] in ("blocked","cancelled"): seal(root/"summary.json",summary)
        print(json.dumps(summary,indent=2),flush=True)
        print("Production container/legacy pause guards: PASS",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--activate",action="store_true",help="Authorize this one reviewed discovery recipe")
    main(p.parse_args().activate)
