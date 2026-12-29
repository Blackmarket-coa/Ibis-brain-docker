"""Read-only projection of repository-authored tests onto exact helper spans.

This is not a whole-original-module result, a red test, or repair/admission
evidence. Only previously closed, pre-execution native dependency deferrals
are eligible. No changes to native runner, dependencies, approval or source.
"""
import re

from . import original_suite
from .draft_publisher import blob_sha
from .prepared import require
from .scheduler import digest, encode
from .fedora import load, read

DIRECTORY="native-helper-projection-v1"
MAX_CANDIDATES=20
NAME=re.compile(r"[A-Za-z_$][A-Za-z0-9_$]{0,99}")
DEFER_PREFIX="ValueError: unsupported suite dependency"
# Explicit first blockers that cannot be addressed by projecting only the
# source module. Generic older deferrals still receive one bounded inspection.
KNOWN_TEST_BLOCKERS={": fs",": node:fs",": react-dom/server",": path",": node:path"}


def candidate_rows(state,head,image,harness,inventory):
    identity=head+"-"+digest(harness)[:16]+"-"+image[7:23]
    root=state/original_suite.DIRECTORY/identity/"suites"
    if not root.is_dir() or root.resolve()!=root:return []
    rows=[]
    for entry,test in original_suite.candidates(inventory)[:original_suite.MAX_SUITES]:
        # related_tests has already checked blob/mode/hash/name bounds. Keep
        # the stricter native file-size and path constraints for the test.
        if not (original_suite.PATH.fullmatch(test) and all(x not in ("",".","..","node_modules") and not x.startswith(".")
                for x in test.split("/")) and inventory[test]["size"]<=original_suite.MAX_FILE):
            continue
        key=digest(encode([entry,test]).encode())
        prior=root/key
        if not prior.is_dir() or prior.resolve()!=prior:continue
        if any(p.exists() or p.is_symlink() for p in (prior/"execution-intent.json",prior/"receipt.json")):continue
        try:
            data=load(prior/"summary.json")
            reason=data.get("reason")
            if not isinstance(reason,str) or not (reason==DEFER_PREFIX or reason.startswith(DEFER_PREFIX+": ")):continue
            if reason[len(DEFER_PREFIX):] in KNOWN_TEST_BLOCKERS:continue
            if any(data.get(k)!=v for k,v in {
                "state":"original_suite_deferred","base_commit":head,"path":entry,"test_path":test,
                "image":image,"harness_sha256":digest(harness),"original_suite":True,
                "original_suite_checks":0,"original_suite_checks_passed":0,"verified_repairs":0,
                "github_writes":False,"production_modified":False,
                "deployment_authorized":False,"execution_authorized":False,
                "queue_modified":False,"full_suite":False}.items()):continue
            rows.append((entry,test,key,digest(read(prior/"summary.json"))))
        except (RuntimeError,ValueError,KeyError,TypeError,OSError,AttributeError):continue
    return rows[:MAX_CANDIDATES]


def validate_receipt(receipt,request,test_raw,source_raw,entry,test):
    require(type(receipt) is dict and set(receipt)=={"hashes","state","reason","names","specifier","spans","projection_sha256"}
            and receipt["hashes"]=={"A":digest(request),"B":digest(test_raw)}
            and type(receipt["reason"]) is str and len(receipt["reason"])<=100
            and receipt["state"] in ("projected","deferred"),"helper projection receipt")
    if receipt["state"]=="deferred":
        require(receipt["names"]==receipt["spans"]==[] and receipt["specifier"] is None
                and receipt["projection_sha256"] is None,"deferred helper projection")
        return None
    names,spans=receipt["names"],receipt["spans"]
    require(type(names) is list and 0<len(names)<=16 and all(type(n) is str and NAME.fullmatch(n) for n in names)
            and names==sorted(set(names)) and type(spans) is list and len(names)<=len(spans)<=24,
            "helper projection names/spans")
    spec="./"+entry.rsplit("/",1)[-1].rsplit(".",1)[0]
    require(receipt["specifier"]==spec and original_suite.resolve(test,spec,{entry:{"type":"blob","mode":"100644",
         "sha":blob_sha(source_raw),"size":len(source_raw)}})==entry,"helper projection test/source path")
    bits=[];end=0
    for span in spans:
        require(type(span) is list and len(span)==2 and all(type(x) is int for x in span)
                and end<=span[0]<span[1]<=len(source_raw),"helper projection span order")
        a,end=span
        bit=source_raw[a:end];bit.decode("utf-8");bits.append(bit)
    projected=b"\n".join(bits)+b"\n"
    require(0<len(projected)<=original_suite.MAX_FILE and digest(projected)==receipt["projection_sha256"],
            "helper projection bytes")
    return projected


def pack(head,entry,test,source_raw,test_raw,receipt,versions):
    require({"vitest","vite"}<=versions.keys(),"helper projection runner versions")
    return {"mode":"suite","head":head,"entry":entry,"test":test,
            "versions":{k:versions[k] for k in sorted(original_suite.REQUIRED)},
            "files":{entry:{"blob":blob_sha(source_raw),"source":source_raw.decode(),"imports":{}},
                  test:{"blob":blob_sha(test_raw),"source":test_raw.decode(),
                        "imports":{"vitest":"vitest",receipt["specifier"]:entry}}}}
