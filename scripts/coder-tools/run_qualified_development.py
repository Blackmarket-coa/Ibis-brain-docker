"""Approved two-file product-type date-filter repair, with durable resume."""
import argparse
import base64
import fcntl
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import time

from run_staged_fbm import PublicSource, IMAGE, frozen, b64
from run_discovered_fbm import private_dir, runtime, discovery_scope
from qualified_wave import broker_run
from development_agent.discovery import ACCEPTANCE, PublicGitHub, discover_parent, finding
from development_agent.draft_publisher import REPO, blob_sha
from development_agent.fedora import seal, read, load
from development_agent.live_intake import admission
from development_agent.owner import OwnerDevelopment
from development_agent.prepared import require
from development_agent.review import DevelopmentReviewReader
from development_agent.scheduler import digest, encode
from development_agent.staged import StagedDevelopment, verify_source
from followups import create_followup

ISSUE = 270
COMMIT = "faee8f75411f296c031e7154f0e11f14a78f1656"
PATHS = {"A":"vendor-panel/src/hooks/api/product-types.tsx",
         "B":"backend/src/api/vendor/product-types/route.ts"}
BLOBS = {"A":"7e1acb8409697c52e7fd8df34958194ece91a01f",
         "B":"d6e4c85060f7f33512d24f2ca46eddfd497cdf01"}
SIGNAL = finding(REPO,"issue",ISSUE,f"Investigate open GitHub issue {REPO}#{ISSUE}.","normal",{"number":ISSUE})
REQUEST = SIGNAL["request"]
ROOT = "model-lab-development-bb-fbm270"
GOOD = {"A":["ordinary","empty","options","query_key","other_hook","string","null"],
        "B":["auth","ordinary","pagination","sort","service_error","empty_object"]}
RED = {"A":["created","updated","both"],
       "B":["created","updated","both","bad_json","bad_shape","bad_operator","bad_date","oversize","bad_value"]}

def replace(raw, old, new):
    old=old.encode()
    require(raw.count(old)==1,"exact source anchor required")
    return raw.replace(old,new.encode())

def choices_for(raw):
    require(set(raw)==set(BLOBS) and all(blob_sha(raw[n])==BLOBS[n] for n in raw),"exact approved sources required")
    anchor='        query: query as { [key: string]: string | number },'
    serialize="""        query: (query ? {
          ...query,
          created_at: query.created_at == null ? undefined :
            typeof query.created_at === "string" ? query.created_at : JSON.stringify(query.created_at),
          updated_at: query.updated_at == null ? undefined :
            typeof query.updated_at === "string" ? query.updated_at : JSON.stringify(query.updated_at),
        } : undefined) as { [key: string]: string | number },"""
    # Only change the product-type list query, not the shared SDK client.
    a=replace(raw["A"],anchor,serialize)
    b=replace(raw["B"],"      value,\n      limit","      value,\n      created_at,\n      updated_at,\n      limit")
    b=replace(b,"    // Build filters", """    // Decode the vendor client's bounded JSON date ranges.
    const parseDateRange = (input: unknown): Record<string, string> | undefined | null => {
      if (input === undefined) return undefined
      if (typeof input !== "string" || input.length > 1024) return null
      let range: unknown
      try {
        range = JSON.parse(input)
      } catch {
        return null
      }
      if (!range || typeof range !== "object" || Array.isArray(range)) return null
      const entries = Object.entries(range)
      const output: Record<string, string> = {}
      for (const [operator, date] of entries) {
        if (!["$gte", "$lte", "$gt", "$lt"].includes(operator) ||
            typeof date !== "string" || !Number.isFinite(Date.parse(date)) ||
            new Date(date).toISOString() !== date) return null
        output[operator] = date
      }
      return entries.length ? output : undefined
    }
    const createdRange = parseDateRange(created_at)
    const updatedRange = parseDateRange(updated_at)
    if (createdRange === null || updatedRange === null) {
      return res.status(400).json({ message: "Invalid product type date filter" })
    }

    // Build filters""")
    b=replace(b,"    const filters: Record<string, unknown> = {}", """    const filters: Record<string, unknown> = {}
    if (createdRange) filters.created_at = createdRange
    if (updatedRange) filters.updated_at = updatedRange""")
    return {"A":{"p1":a,"p2":raw["A"]},"B":{"p1":raw["B"],"p2":b}}

def pack_for(raw,harness):
    choices=choices_for(raw)
    req={
      "A":"Preserve query key/options and all ordinary fields. Serialize only created_at and updated_at objects as JSON for the vendor fetchQuery string transport; preserve already serialized strings, omit null or undefined date fields. No changes to other hooks.",
      "B":"Preserve authorization, search, sort and pagination. Decode both optional JSON date filter fields with only $gt/$gte/$lt/$lte and canonical UTC ISO date values. Empty object means no filter; reject malformed, oversized or unsupported supplied filters with HTTP 400 before listing. Forward valid ranges to listAndCountProductTypes."
    }
    ref={"A":"p1","B":"p2"}
    return {"request":REQUEST,"base_commit":COMMIT,"capacity":2,"image":IMAGE,
            "harness_sha256":digest(harness),"integration_checks":["preserved","compatible_when_ready"],
            "tasks":[{"id":n,"path":PATHS[n],"base":b64(raw[n]),"reference":ref[n],"reviewed":[ref[n]],
                      "choices":{k:b64(v) for k,v in choices[n].items()},"requirements":req[n],
                      "checks":GOOD[n]+RED[n]} for n in "AB"]}

def check_preflight(receipt):
    for n in "AB":
        red=receipt["baseline"]["checks"][n]
        green=receipt["reference"]["checks"][n]
        require(set(red)==set(green)==set(GOOD[n]+RED[n]) and
                all(red[k] is True for k in GOOD[n]) and all(red[k] is False for k in RED[n]) and
                all(v is True for v in green.values()),"unexpected red-green behavior: "+n)

def current_issue(api, source_api):
    require(source_api.ref("main")==COMMIT, "FBM main moved; requalify this recipe")
    row=api.get(REPO,"/issues/"+str(ISSUE))
    require(row.get("number")==ISSUE and row.get("state")=="open" and "pull_request" not in row,
            "issue no longer eligible")

def existing(owner):
    with owner._transaction() as db:
        # No CREATE of the admission table for read-only presence check.
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='owner_development_admissions'").fetchone():
            return db.execute("SELECT 1 FROM owner_development_admissions WHERE request=?",(REQUEST,)).fetchone() is not None
        return False

def main(activate, unattended=False):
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
        print("=== BB: PRODUCT TYPE DATE FILTERS ===",flush=True)
        engine,model,pins=runtime(base,root)
        prepared=root/"prepared";private_dir(prepared)
        raw={}
        for n in "AB":
            p=prepared/(n+".source")
            raw[n]=read(p) if p.exists() else api.blob(BLOBS[n])
            require(blob_sha(raw[n])==BLOBS[n],"source pin mismatch");frozen(p,raw[n])
        harness=read(Path(__file__).with_name("product_types_test.mjs"))
        frozen(prepared/"test.mjs",harness)
        pack=pack_for(raw,harness);encoded=encode(pack).encode();frozen(prepared/"pack.json",encoded)
        stage=StagedDevelopment.fedora(owner=owner,base=base,root=root,engine=engine,model=model,
                                       pins=pins,running=running,pack_sha256=digest(encoded),
                                       run=broker_run(root) if unattended else None)
        def authenticate():
            if unattended:
                broker_run(root)(["qualified-probe"])
            else:
                subprocess.run(["sudo","-v"],check=True)
        if not already:
            with stage._lease():
                verify_source(stage.work,api)
                pre=stage.work.prepare()
                check_preflight(pre)
                require(activate and permitted(),"discovery paused or approval missing")
                current_issue(issues,api)
                print("Independent red-green: "+json.dumps({n:[sum(pre["baseline"]["checks"][n].values()),sum(pre["reference"]["checks"][n].values())] for n in "AB"}),flush=True)
                # Only create this exact observed issue if max-new intake has not reached it yet.
                with sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True) as conn:
                    present=conn.execute("SELECT 1 FROM tasks WHERE request=?",(REQUEST,)).fetchone()
                if not present:
                    require(permitted(),"intake paused")
                    create_followup(db,policy,request=REQUEST,parent_request=parent["request"],
                                    instruction=SIGNAL["instruction"],acceptance=ACCEPTANCE,priority=SIGNAL["priority"],
                                    start_paused=True,expected_parent_scope_sha256=source["parent_scope_sha256"])
                authenticate()
                require(permitted(),"discovery paused")
                result=admission(stage.work,source,SIGNAL,allow_new=True)
        else:
            result=admission(stage.work,source,SIGNAL,allow_new=False)
            if result["owner_status"] in ("queued","cancelled"):
                authenticate()
        print("Owner admission: "+json.dumps(result),flush=True)
        last=None;last_time=0
        while True:
            view=owner.view(REQUEST)
            if view["owner_status"]=="queued" and not all(t["state"]=="verified" for t in view["tasks"].values()):
                if owner.active_wave(REQUEST) is None:
                    require(permitted(),"discovery paused; no new wave")
                    current_issue(issues,api)
                    authenticate()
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
            require(verified==2,"review component missing")
            reader=DevelopmentReviewReader(db,policy,plans)
            for n,path in PATHS.items():
                artifact=reader.artifact(REQUEST,path)
                candidate=base64.b64decode(artifact["content_base64"],validate=True)
                require(digest(candidate)==view["publication_index"][path],"review artifact mismatch")
                frozen(root/(n+".verified"),candidate)
        elapsed=time.time()-started
        summary={"stage":"BB","request":REQUEST,"state":state["state"],"completed":state["state"]=="awaiting_review",
                 "status":status,"verified_repairs":verified,"expected_repairs":2,"inclusive_wall_seconds":elapsed,
                 "verified_repairs_per_hour":verified*3600/elapsed if elapsed>0 else None,
                 "scope":"live owner ledger; two independently prepared finite source repairs; full TS/TSX fixture execution and combined wire contract; not browser/Medusa DB or full repository suite",
                 "model_selected_trusted_edit":True,"production_modified":False,"deployment_authorized":False,
                 "github_writes":False,"automatic_unrestricted_dispatch":False,"unattended":unattended}
        # Paused or cancelled means owner action required, not a successful closure.
        if summary["completed"] or state["state"] in ("blocked","cancelled"): seal(root/"summary.json",summary)
        print(json.dumps(summary,indent=2),flush=True)
        print("Production container/legacy pause guards: PASS",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--activate",action="store_true",help="Authorize this one reviewed discovery recipe")
    p.add_argument("--unattended",action="store_true")
    args=p.parse_args()
    try:
        main(args.activate,args.unattended)
    except Exception as exc:
        # Stop repeated failures; no retry of an uncertain privileged launch.
        if args.unattended:
            root=(Path.home()/"llm-benchmark.r4fQz399").resolve()/ROOT
            private_dir(root)
            failure=root/"dispatcher-failure.json"
            if not failure.exists():
                seal(failure,{"type":type(exc).__name__,"message":str(exc)[:500]})
        raise
