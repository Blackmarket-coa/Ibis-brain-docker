"""One private staged acceptance of merged IBIS on two fresh FBM pages."""
import base64
import fcntl
import http.client
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from followups import create_followup
from development_agent.draft_publisher import GitHubDraftAPI, REPO, MAX_REPLY, blob_sha
from development_agent.fedora import seal, read, load
from development_agent.owner import OwnerDevelopment
from development_agent.review import DevelopmentReviewReader
from development_agent.scheduler import digest
from development_agent.staged import StagedDevelopment
from development_agent.source_reads import github_read_error

FBM = "0a5ddf18c240bb2591fe5c399c12a264c31a2d58"
IMAGE = "sha256:340f0c05487d19429f42345c341296cbfc1f82b7929df607b1a1aa08cda6391c"
BLOBS = {"A":"58e152c1df255494305aa0882e2ccf2cc2c6ff9d","B":"a89c4298571a3a8aff6945e8a09f10e87ee4a15b"}
MODEL_PINS = (
    "b03df4acf9c15005f646f0fe5800e08f6612d8e91542037c5efec740752afe97",
    "3c4409015f3c39342f41797094ba5d0789c4001c8cf5ad0162292f9737146ff7",
    "1711040e2f336c3772a028c25efd184327278ee07461ae4f2e913da883f15a8d")
REQUEST = "fbm-orders-reviews-resilience-at"
CHECKS = ["signed_out","auth_pending","auth_error","success","empty","metadata","navigation"] + [
    "recover_"+n for n in ("network","rate","server","edge","statusCode","response","cause")] + [
    "propagate_"+n for n in ("unauthorized","forbidden","bad","missing","outside","priority","invalid")]


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


class PublicSource(GitHubDraftAPI):
    def __init__(self):
        pass
    def _call(self, method, endpoint, payload=None, missing=False):
        require(method == "GET" and payload is None, "read-only source API")
        conn = http.client.HTTPSConnection("api.github.com", timeout=30)
        try:
            conn.request("GET", "/repos/"+REPO+endpoint,
                         headers={"User-Agent":"ibis-private-staging","Accept":"application/vnd.github+json"})
            response = conn.getresponse()
            if response.status != 200:raise github_read_error(response,"FBM source retrieval failed")
            raw = response.read(MAX_REPLY+1)
            require(len(raw)<=MAX_REPLY, "oversized GitHub response")
            return json.loads(raw)
        finally:
            conn.close()


def frozen(path, raw):
    if path.exists():
        require(read(path, 16*2**20)==raw, "frozen file changed: "+path.name)
    else:
        seal(path, raw)


def b64(raw):
    return base64.b64encode(raw).decode()


def pack_for(source, harness):
    tasks=[]
    for c,title in (("A","Orders"),("B","Reviews")):
        raw=source[c]
        require(blob_sha(raw)==BLOBS[c], "FBM source hash changed")
        anchor=b"  const orders = await listOrders()\n"
        require(raw.count(anchor)==1, "exact source anchor")
        recovery=("  if (orders === null) {\n"
                  f'    return <AccountLoadingState title="{title}" description="We couldn\'t load your {title.lower()}. Please try again in a moment." />\n'
                  "  }\n")
        boundary="""  const orders = await listOrders().catch((error: unknown) => {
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
        correct=raw.replace(anchor,(boundary+recovery).encode())
        broad=raw.replace(anchor,("  const orders = await listOrders().catch(() => null)\n"+recovery).encode())
        choices={"p1":b64(broad),"p2":b64(raw),"p3":b64(correct)} if c=="A" else {"p1":b64(correct),"p2":b64(broad),"p3":b64(raw)}
        ref="p3" if c=="A" else "p1"
        tasks.append({"id":c,"path":f"storefront/src/app/[locale]/(main)/user/{title.lower()}/page.tsx",
            "base":b64(raw),"requirements":(
            "Preserve existing authentication, lookup failure, successful and empty data, metadata and navigation. "
            "Only on listOrders rejection with no status, 429 or numeric 500–599, show the existing AccountLoadingState "
            "with the appropriate title and generic retry description. Propagate all other statuses unchanged. "
            "Use first non-nullish status from status, statusCode, response.status, cause.status. "
            "Do not convert errors to empty purchases or expose backend details."),
            "choices":choices,"reference":ref,"reviewed":[ref],"checks":CHECKS})
    return {"request":REQUEST,"base_commit":FBM,"capacity":2,"tasks":tasks,
            "integration_checks":["auth_and_success"],"harness_sha256":digest(harness),"image":IMAGE}


def main(root):
    os.umask(0o077)
    base=(Path.home()/"llm-benchmark.r4fQz399").resolve(strict=True)
    root=root.resolve(strict=True)
    require(root.parent==base and root.name=="model-lab-development-at-881300f0"
            and root.stat().st_mode&0o077==0 and root.stat().st_uid==os.getuid(), "private staging root required")
    with (root/"operator.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        started=root/"started.json"
        if not started.exists(): seal(started,{"epoch":time.time()})
        if (root/"summary.json").exists():
            print(json.dumps(load(root/"summary.json"),indent=2));return
        old=base/"model-lab-07d-g-ij-tdd-u.EgEibbGn"
        running=sorted(subprocess.check_output(["docker","ps","-q","--no-trunc"],text=True).splitlines())
        require(running and running==sorted((old/"running-after.txt").read_text().splitlines()),"production inventory drift")
        for part in ("fbm-coder-19","owner-task-dispatch"):
            require((base/part/"PAUSED").is_file(),"legacy worker pause missing")
        require(subprocess.check_output(["getenforce"],text=True).strip()=="Enforcing","SELinux not enforcing")
        frozen(root/"running.json",json.dumps(running).encode())
        print("=== VERIFY SEALED RUNTIME AND PREPARE FBM SOURCE ===",flush=True)
        for manifest in ("workflow.sha256","runtime.sha256"):
            subprocess.run(["sha256sum","-c",manifest],cwd=old,check=True,stdout=subprocess.DEVNULL)
        archived={line.split()[1].lstrip("*"):line.split()[0] for line in (old/"workflow.sha256").read_text().splitlines()}
        engine=Path("/opt/ibis-runtime/llama.cpp/b12977/llama-server")
        engine_hash=(old/"runtime.sha256").read_text().split()[0]
        model=base/"models/Qwen4-35B-A3B-Q8_0/Qwen4-35B-A3B-Q8_0-00001-of-00003.gguf"
        pins={str(engine):engine_hash}
        (root/"bin").mkdir(exist_ok=True)
        for name in ("wave.py","review.py","stream_decoder.py"):
            raw=read(old/"bin"/name,2**20)
            pin=archived["bin/"+name]
            require(digest(raw)==pin,"archive runtime mismatch")
            frozen(root/"bin"/name,raw)
            pins[str(root/"bin"/name)]=pin
        for i,pin in enumerate(MODEL_PINS,1):
            pins[str(model.with_name(model.name.replace("00001",f"{i:05}")))]=pin
        prepared=root/"prepared";prepared.mkdir(exist_ok=True)
        api=PublicSource()
        source={}
        for c,sha in BLOBS.items():
            p=prepared/(c+".source")
            raw=read(p) if p.exists() else api.blob(sha)
            require(blob_sha(raw)==sha,"source mismatch")
            frozen(p,raw);source[c]=raw
        harness=read(Path(__file__).with_name("staged_fbm_test.mjs"))
        frozen(prepared/"test.mjs",harness)
        pack=pack_for(source,harness)
        raw=json.dumps(pack,sort_keys=True,separators=(",",":")).encode()
        frozen(prepared/"pack.json",raw)
        pin=digest(raw)
        directory=root/"owner";directory.mkdir(exist_ok=True)
        db=directory/"owner.sqlite";policy=directory/"policy.json";plans=directory/"plans";plans.mkdir(exist_ok=True)
        origin="github:"+REPO+"@"+FBM
        frozen(policy,json.dumps({"parent":{"source":origin,"digest":pin}},sort_keys=True).encode())
        with sqlite3.connect(db) as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY,request TEXT UNIQUE,instruction TEXT,acceptance TEXT,source TEXT,digest TEXT,status TEXT)")
            conn.execute("INSERT OR IGNORE INTO tasks VALUES(?,?,?,?,?,?,?)",("parent","approved-parent","source","source",origin,pin,"completed"))
            exists=conn.execute("SELECT 1 FROM tasks WHERE request=?",(REQUEST,)).fetchone()
        if not exists:
            create_followup(db,policy,request=REQUEST,parent_request="approved-parent",instruction="Improve authenticated Orders and Reviews resilience",acceptance="Frozen full-module fixtures, independent tests and review only. No deployment.")
        owner=OwnerDevelopment(db,policy,plans)
        print("Verifying the three pinned Qwen4 shards (one pass)...",flush=True)
        staged=StagedDevelopment.fedora(owner=owner,base=base,root=root,engine=engine,model=model,pins=pins,running=running,pack_sha256=pin)
        with owner._transaction() as conn:
            _,identity,policy_sha=owner._owner(conn,REQUEST)
            registered=conn.execute("SELECT 1 FROM owner_development_plans WHERE request=?",(REQUEST,)).fetchone()
        if not registered:
            approval=owner.approval(identity,policy_sha,staged.work.plan["tasks"],2)
            pre=staged.prepare(approval,api)
            print("Independent red-green:",json.dumps({stage:{n:sum(v.values()) for n,v in pre[stage]["checks"].items()} for stage in ("baseline","reference")}),flush=True)
        else:
            staged.work._ready(REQUEST)
        if owner.view(REQUEST)["owner_status"]=="queued":
            subprocess.run(["sudo","-v"],check=True)
        print("=== LIVE PARALLEL STAGED DEVELOPMENT ===",flush=True)
        last=None;last_time=0
        while True:
            result=staged.tick()
            now=time.monotonic()
            if result!=last or now-last_time>=15:
                print(json.dumps(result),flush=True);last=result;last_time=now
            if result["state"] in ("awaiting_review","blocked","paused","cancelled"):break
            time.sleep(2)
        staged.runner.guard()
        reader=DevelopmentReviewReader(db,policy,plans)
        status=reader.status(REQUEST)
        view=owner.view(REQUEST)
        verified=sum(t["state"]=="verified" for t in view["tasks"].values())
        if result["state"]=="awaiting_review":
            require(verified==2,"review missing components")
            for task in pack["tasks"]:
                artifact=reader.artifact(REQUEST,task["path"])
                candidate=base64.b64decode(artifact["content_base64"],validate=True)
                require(digest(candidate)==view["publication_index"][task["path"]],"review artifact hash")
                frozen(root/(task["id"]+".verified.tsx"),candidate)
        elapsed=time.time()-load(started)["epoch"]
        summary={"completed":True,"stage":"AT","state":result["state"],"status":status,"verified_repairs":verified,
            "expected_repairs":2,"inclusive_wall_seconds":elapsed,"verified_repairs_per_hour":verified*3600/elapsed if elapsed>0 else None,
            "scope":"private staged owner ledger; finite choices; full TSX execution with fixtures; no production API, browser or full repository suite; elapsed includes setup and disconnection time",
            "production_modified":False,"github_writes":False,"deployment_authorized":False}
        seal(root/"summary.json",summary)
        print(json.dumps(summary,indent=2),flush=True)
        print("Production protection: PASS",flush=True)


if __name__=="__main__":
    main(Path(sys.argv[1]))
