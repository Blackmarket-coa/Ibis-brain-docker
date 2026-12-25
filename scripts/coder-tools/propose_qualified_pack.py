"""Prepare an approval-catalog candidate, without granting authority or running code.

The operator must independently review pack.json, test.mjs, source and tests
before installing the proposed catalog as root. The live runner repeats exact
source checks and red-green verification before admission.
"""
import argparse
from pathlib import Path
from types import SimpleNamespace

from development_agent.qualified_queue import load_catalog,parse_catalog,signal_for,bound_pack
from development_agent.fedora import read
from development_agent.prepared import strict_json,MAX_PACK,PreparedWork,require
from development_agent.scheduler import digest,encode
from run_staged_fbm import IMAGE

def propose(issue,base,catalog):
    request=signal_for(issue)["request"]
    path=base/"development-qualified-queue/packs"/request
    raw=read(path/"pack.json",MAX_PACK)
    p=strict_json(raw)
    harness=read(path/"test.mjs")
    require(p["image"]==IMAGE,"only qualified dependency image")
    e={"issue":issue,"request":request,"base_commit":p["base_commit"],"pack_sha256":digest(raw),
       "harness_sha256":digest(harness),"tasks":[t["id"] for t in p["tasks"]]}
    bound_pack(path,e)
    PreparedWork(path,e["pack_sha256"],None,SimpleNamespace(identity={"image":IMAGE,"harness_sha256":e["harness_sha256"]}))
    old=[x for x in catalog["entries"] if x["request"]==request]
    require(not old or old==[e],"existing approval differs; reconcile, do not replace silently")
    result={**catalog,"entries":catalog["entries"]+([] if old else [e])}
    parse_catalog(encode(result).encode())
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("issue",type=int)
    args=p.parse_args()
    base=(Path.home()/"llm-benchmark.r4fQz399").resolve(strict=True)
    print(encode(propose(args.issue,base,load_catalog()[1])))
