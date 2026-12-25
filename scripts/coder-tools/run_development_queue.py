"""Scheduled worker for the root-approved immutable pack catalog.

Normal operation never fabricates a repair, promotes a discovered task without
an exact independently prepared pack, auto-publishes, or writes production.
"""
import argparse
import base64
import fcntl
import json
import os
from pathlib import Path
import subprocess
import time

from run_staged_fbm import PublicSource, frozen, IMAGE
from run_discovered_fbm import private_dir, runtime, discovery_scope
from development_agent.discovery import PublicGitHub, discover_parent
from development_agent.draft_publisher import REPO
from development_agent.fedora import seal,read,load
from development_agent.live_intake import admission
from development_agent.owner import OwnerDevelopment
from development_agent.prepared import require,strict_json
from development_agent.review import DevelopmentReviewReader
from development_agent.scheduler import digest,encode
from development_agent.staged import StagedDevelopment,verify_source
from development_agent.qualified_queue import (load_catalog,signal_for,root_for,bound_pack,queue_rows,decision)
from qualified_wave import broker_run

BROKER="/usr/local/libexec/ibis-development-queue-wave"

def current_issue(entry,issues,source_api):
    require(source_api.ref("main")==entry["base_commit"],"source main moved; new qualification required")
    row=issues.get(REPO,"/issues/"+str(entry["issue"]))
    require(row.get("number")==entry["issue"] and row.get("state")=="open" and "pull_request" not in row,
            "issue no longer eligible")

def execute(base,queue,entry,pins,catalog_raw,db,policy,plans):
    request=entry["request"];root=root_for(base,request);private_dir(root)
    with (root/"operator.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        require(not (root/"dispatcher-failure.json").exists(),"previous failure requires reconciliation")
        if (root/"summary.json").exists(): raise RuntimeError("terminal summary differs from queue state")
        if not (root/"started.json").exists(): seal(root/"started.json",{"epoch":time.time()})
        start=load(root/"started.json")["epoch"]
        source,scope_permitted=discovery_scope(base)
        def permitted():
            return (scope_permitted() and not (queue/"PAUSED").exists()
                    and load_catalog()[0]==catalog_raw)
        try:
            owner=OwnerDevelopment(db,policy,plans)
            discover_parent(db,policy,source)
            rows=queue_rows(db);row=rows.get(request)
            require(row is not None and row["status"] in ("paused","queued"),"approved queue row changed")
            already=bool(row["admitted"])
            require((already and row["status"]=="queued") or (not already and row["status"]=="paused" and permitted()),
                    "owner pause or missing approval")
            api,issues=PublicSource(),PublicGitHub()
            if not already:current_issue(entry,issues,api)
            running=sorted(subprocess.check_output(["docker","ps","-q","--no-trunc"],text=True).splitlines())
            for n in ("fbm-coder-19","owner-task-dispatch"):require((base/n/"PAUSED").is_file(),"legacy pause missing")
            require(subprocess.check_output(["getenforce"],text=True).strip()=="Enforcing","SELinux not enforcing")
            frozen(root/"running.json",encode(running).encode())
            engine,model,runtime_pins=runtime(base,root)
            require(all(runtime_pins[str(root/"bin"/n)]==sha for n,sha in pins.items()),"catalog runtime pin mismatch")
            prepared=root/"prepared";private_dir(prepared)
            packed,harness=bound_pack(queue/"packs"/request,entry)
            require(strict_json(packed)["image"]==IMAGE,"only qualified dependency image")
            frozen(prepared/"pack.json",packed);frozen(prepared/"test.mjs",harness)
            runner=broker_run(root,broker=BROKER,request=request)
            runner(["qualified-probe"])
            stage=StagedDevelopment.fedora(owner=owner,base=base,root=root,engine=engine,model=model,pins=runtime_pins,
                                           running=running,pack_sha256=entry["pack_sha256"],run=runner)
            if not already:
                with stage._lease():
                    verify_source(stage.work,api)
                    pre=stage.work.prepare()
                    require(permitted(),"approval withdrawn before admission")
                    current_issue(entry,issues,api)
                    print("Independent red-green: "+json.dumps({n:[sum(pre["baseline"]["checks"][n].values()),
                           sum(pre["reference"]["checks"][n].values())] for n in entry["tasks"]}),flush=True)
                    result=admission(stage.work,source,signal_for(entry["issue"]),allow_new=True)
            else:
                result=admission(stage.work,source,signal_for(entry["issue"]),allow_new=False)
            print("Owner admission: "+json.dumps(result),flush=True)
            last=None;last_time=0
            while True:
                view=owner.view(request)
                if view["owner_status"]=="queued" and not all(t["state"]=="verified" for t in view["tasks"].values()):
                    if owner.active_wave(request) is None:
                        require(permitted(),"approval withdrawn; no new wave")
                        current_issue(entry,issues,api)
                state=stage.tick()
                now=time.monotonic()
                if state!=last or now-last_time>=15:
                    print(json.dumps(state),flush=True);last=state;last_time=now
                if state["state"] in ("awaiting_review","blocked","paused","cancelled"):break
                time.sleep(2)
            stage.runner.guard()
            reader=DevelopmentReviewReader(db,policy,plans)
            status=reader.status(request)
            view=owner.view(request)
            verified=sum(t["state"]=="verified" for t in view["tasks"].values())
            if state["state"]=="awaiting_review":
                require(verified==len(entry["tasks"]),"review component missing")
                for n,t in stage.work.tasks.items():
                    candidate=base64.b64decode(reader.artifact(request,t["path"])["content_base64"],validate=True)
                    require(digest(candidate)==view["publication_index"][t["path"]],"review artifact mismatch")
                    frozen(root/(n+".verified"),candidate)
            seconds=time.time()-start
            summary={"stage":"BC","request":request,"state":state["state"],"completed":state["state"]=="awaiting_review",
                     "verified_repairs":verified,"expected_repairs":len(entry["tasks"]),"inclusive_wall_seconds":seconds,
                     "verified_repairs_per_hour":verified*3600/seconds if seconds>0 else None,"status":status,
                     "scope":"approved finite source pack; independent isolated checks; no full repository or production claim",
                     "production_modified":False,"github_writes":False,"deployment_authorized":False,"unattended":True}
            if summary["completed"] or state["state"] in ("blocked","cancelled"):seal(root/"summary.json",summary)
            print(json.dumps(summary,indent=2),flush=True)
            print("Production container/legacy pause guards: PASS",flush=True)
        except Exception as exc:
            failure=root/"dispatcher-failure.json"
            if not failure.exists():seal(failure,{"type":type(exc).__name__,"message":str(exc)[:500]})
            raise

def main(dispatch):
    os.umask(0o077)
    require(os.getuid()!=0,"non-root operator required")
    base=(Path.home()/"llm-benchmark.r4fQz399").resolve(strict=True)
    queue=base/"development-qualified-queue";private_dir(queue);private_dir(queue/"packs")
    with (queue/"dispatcher.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        raw,catalog=load_catalog()
        db=base/"owner-console/owner.sqlite";policy=base/"ibis-ledger-setup.cE1ExqRG/service/sources.json"
        plans=base/"owner-console/development-plans"
        rows=queue_rows(db)
        failed=[e["request"] for e in catalog["entries"] if (root_for(base,e["request"])/"dispatcher-failure.json").exists()
                or (root_for(base,e["request"])/"summary.json").exists() and rows.get(e["request"],{}).get("status")=="queued"]
        result=decision(catalog,rows,failed)
        # Report the read-only queue even if no qualified work is currently available.
        print(json.dumps({"stage":"BC","state":"eligible" if result["selected"] else "idle",
                          **result,"production_modified":False,"github_writes":False},indent=2),flush=True)
        if dispatch and result["selected"] and not (queue/"PAUSED").exists():
            execute(base,queue,result["selected"],catalog["runtime_pins"],raw,db,policy,plans)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--dispatch",action="store_true")
    main(p.parse_args().dispatch)
