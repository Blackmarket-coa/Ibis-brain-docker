"""Reusable, explicitly approved FBM issue-pack queue. No model or network here."""
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
import stat
import os

from .discovery import finding
from .draft_publisher import REPO
from .prepared import require, strict_json, MAX_PACK
from .scheduler import digest, encode
from .fedora import read

HASH=re.compile(r"[0-9a-f]{64}")
SHA=re.compile(r"[0-9a-f]{40}")
RUNTIME=("wave.py","review.py","stream_decoder.py")
CATALOG=Path("/etc/ibis-development-queue/catalog.json")

def signal_for(issue):
    require(type(issue) is int and 0<issue<2**31,"bounded issue number")
    return finding(REPO,"issue",issue,f"Investigate open GitHub issue {REPO}#{issue}.",
                   "normal",{"number":issue})

def parse_catalog(raw):
    require(len(raw)<=65536,"catalog size")
    value=strict_json(raw)
    require(type(value) is dict and set(value)=={"schema","runtime_pins","entries"}
            and type(value["schema"]) is int and value["schema"]==1,"catalog schema")
    pins=value["runtime_pins"]
    require(type(pins) is dict and set(pins)==set(RUNTIME) and
            all(type(v) is str and HASH.fullmatch(v) for v in pins.values()),"runtime pins")
    entries=value["entries"]
    require(type(entries) is list and len(entries)<=32,"catalog entry bound")
    seen=set()
    for e in entries:
        require(type(e) is dict and set(e)=={"issue","request","base_commit","pack_sha256","harness_sha256","tasks"},
                "catalog entry schema")
        request=signal_for(e["issue"])["request"]
        require(e["request"]==request and request not in seen and
                type(e["base_commit"]) is str and SHA.fullmatch(e["base_commit"]) and
                all(type(e[k]) is str and HASH.fullmatch(e[k]) for k in ("pack_sha256","harness_sha256")) and
                e["tasks"] in (["A"],["A","B"]),"catalog identity")
        seen.add(request)
    return value

def load_catalog(path=CATALOG, *, uid=0):
    require(path.resolve()==path,"catalog symlink")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        s=os.fstat(f.fileno())
        require(stat.S_ISREG(s.st_mode) and s.st_uid==uid and not s.st_mode&0o022,
                "root-owned immutable approval catalog required")
        raw=f.read(65537)
    return raw,parse_catalog(raw)

def root_for(base,request):
    require(type(request) is str and re.fullmatch(r"ibis-discovery-[0-9a-f]{64}",request),"request identity")
    return base/("model-lab-development-queue-"+request.removeprefix("ibis-discovery-"))

def bound_pack(directory,entry):
    require(directory.resolve()==directory and directory.is_dir() and directory.stat().st_uid==os.getuid()
            and directory.stat().st_mode&0o077==0,"private approved pack directory required")
    raw=read(directory/"pack.json",MAX_PACK)
    harness=read(directory/"test.mjs")
    require(digest(raw)==entry["pack_sha256"] and digest(harness)==entry["harness_sha256"],"approved pack changed")
    p=strict_json(raw)
    require(p["request"]==entry["request"] and p["base_commit"]==entry["base_commit"]
            and p["harness_sha256"]==entry["harness_sha256"] and [t["id"] for t in p["tasks"]]==entry["tasks"]
            and p["capacity"]==len(entry["tasks"]),"catalog/pack binding")
    return raw,harness

def queue_rows(database):
    # One read transaction: do not mutate, resume or register unapproved tasks.
    with closing(sqlite3.connect(Path(database).resolve(strict=True).as_uri()+"?mode=ro",uri=True)) as db, db:
        db.row_factory=sqlite3.Row
        db.execute("BEGIN")
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        admission="EXISTS(SELECT 1 FROM owner_development_admissions a WHERE a.request=t.request)" if "owner_development_admissions" in tables else "0"
        rows=db.execute(f"""SELECT t.request,t.status,t.instruction,{admission} AS admitted
          FROM tasks t WHERE t.request LIKE 'ibis-discovery-%' ORDER BY t.request LIMIT 2001""").fetchall()
        require(len(rows)<=2000,"discovery queue exceeds audit bound")
        return {r["request"]:dict(r) for r in rows if re.fullmatch(r"ibis-discovery-[0-9a-f]{64}",r["request"])}

def decision(catalog,rows,failed_requests=()):
    """Recover queued admitted work first; never auto-resume a paused admission."""
    approved={e["request"]:e for e in catalog["entries"]}
    queued=[k for k,r in rows.items() if r["admitted"] and r["status"]=="queued"]
    # A queue outside our authority may still have an active wave.
    require(len(queued)<=1,"more than one admitted queued request; reconcile")
    paused_admitted=sum(r["admitted"] and r["status"]=="paused" for r in rows.values())
    if queued:
        k=queued[0]
        require(k in approved and k not in failed_requests,"unresolved admitted work; reconcile before new dispatch")
        selected=approved[k]
    else:
        selected=None
        for k,e in (approved.items() if not paused_admitted else ()):
            r=rows.get(k)
            if r and not r["admitted"] and r["status"]=="paused" and k not in failed_requests:
                selected=e;break
    return {"selected":selected,
            "approved":len(approved),
            "unqualified_paused":sum(r["status"]=="paused" and not r["admitted"] and k not in approved for k,r in rows.items()),
            "awaiting_review":[{"request":k,"instruction":r["instruction"]} for k,r in rows.items()
                               if r["admitted"] and r["status"]=="awaiting_review"],
            "waiting_discovery":sum(k not in rows for k in approved),
            "paused_admitted":paused_admitted,
            "failed_approved":len(set(failed_requests)&set(approved))}
