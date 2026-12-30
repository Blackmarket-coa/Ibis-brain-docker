"""Owner-enrolled, bounded backend-native observation lane; never a repair."""
import re
from pathlib import Path
import stat
import subprocess
import time

from . import backend_jest as jest, original_suite as original
from .fedora import load, read, seal
from .prepared import require
from .scheduler import digest, encode
from .source_reads import ReadThrottled, private_file

APPROVAL=Path("/etc/ibis-native-jest.json")
SCHEMA=1
DIRECTORY="backend-original-jest-v1"
MAX_OBSERVATIONS=256
MAX_PREFLIGHTS=4


def proof_pack(pack,intent,head,inventory,versions,harness,image):
    require(type(pack) is dict and pack.get("head")==head
            and (pack.get("entry"),pack.get("test")) in jest.candidates(inventory),
            "backend approved proof source/test scope")
    raw=encode(pack).encode()
    require(intent=={"sha256":digest(raw),"image":image,"harness_sha256":digest(harness)},
            "backend approved proof intent")
    expected=jest.collect(head,pack["entry"],pack["test"],inventory,
                          lambda row:pack["files"][row["path"]]["source"].encode(),versions)
    require(pack==expected,"backend approved proof source bytes")
    return raw


def validate_enrollment(value,head,inventory,base_image,harness,*,public_head=None):
    require(type(value) is dict and type(value.get("schema")) is int,"backend enrollment schema")
    if value["schema"]==2:
        # Reuse only the immutable prior runtime candidate and its original
        # public qualification. A new actual suite receipt must bind the exact
        # private head and the byte-identical previously tested closure.
        require(set(value)=={"schema","candidate","qualification","uncertain","prior_qualification"}
                and type(public_head) is str and public_head!=head
                and value["candidate"]["head"]==public_head,"private backend enrollment authority")
        prior={"schema":1,"candidate":value["candidate"],"qualification":value["prior_qualification"],
               "uncertain":value["uncertain"]}
        validate_enrollment(prior,public_head,inventory,base_image,harness)
        image=value["candidate"]["image"];proof=value["qualification"]
        require(type(proof) is dict and set(proof)=={"pack","intent","receipt"}
                and proof["pack"]=={**prior["qualification"]["pack"],"head":head},
                "private backend qualification inputs changed")
        raw=proof_pack(proof["pack"],proof["intent"],head,inventory,value["candidate"]["versions"],harness,image)
        result=original.validate_receipt(proof["receipt"],raw,proof["pack"])
        require(result["state"]=="suite_passed" and result["cases"]
                and safe_sources(proof["pack"]),"fresh private backend qualification required")
        return value
    require(set(value)=={"schema","candidate","qualification","uncertain"}
            and value["schema"]==SCHEMA,"backend enrollment schema")
    candidate=value["candidate"]
    image=jest.validate_record(candidate,inventory,base_image,harness)
    require(candidate["head"]==head,"backend enrollment pinned head changed")
    versions=candidate["versions"]
    proof=value["qualification"]
    require(type(proof) is dict and set(proof)=={"pack","intent","receipt"},"backend qualification evidence")
    raw=proof_pack(proof["pack"],proof["intent"],head,inventory,versions,harness,image)
    result=original.validate_receipt(proof["receipt"],raw,proof["pack"])
    require(result["state"]=="suite_passed" and result["cases"],"backend original test qualification required")
    uncertain=value["uncertain"]
    require(type(uncertain) is list and len(uncertain)<=1,"backend uncertain owner probe bound")
    if uncertain:
        prior=uncertain[0]
        require(type(prior) is dict and set(prior)=={"pack","intent"},"backend uncertain owner evidence")
        proof_pack(prior["pack"],prior["intent"],head,inventory,versions,harness,image)
        excluded={prior["pack"]["entry"],prior["pack"]["test"]}
        require(not excluded&set(proof["pack"]["files"]),"backend qualification repeats uncertain owner probe")
    return value


def approved(head,inventory,base_image,harness,path=APPROVAL,*,public_head=None):
    path=Path(path)
    if not path.exists() and not path.is_symlink():return None
    s=path.lstat()
    require(stat.S_ISREG(s.st_mode) and s.st_uid==0 and s.st_mode&0o022==0
            and path.resolve()==path and s.st_size<=2**20,"root-owned backend enrollment required")
    return validate_enrollment(load(path),head,inventory,base_image,harness,public_head=public_head)


def excluded_paths(value):
    return {p for x in [value["qualification"],*value["uncertain"]]
            for p in (x["pack"]["entry"],x["pack"]["test"])}


def frontier(inventory,value):
    excluded=excluded_paths(value)
    return [pair for pair in jest.candidates(inventory) if not set(pair)&excluded][:MAX_OBSERVATIONS]


def location(state,head,image,harness):
    return state/DIRECTORY/(head+"-"+digest(harness)[:16]+"-"+image[7:])


def binding(ctx,value,harness,entry,test):
    return {"base_commit":ctx.head,"path":entry,"test_path":test,"image":value["candidate"]["image"],
            "harness_sha256":digest(harness),"enrollment_sha256":digest(encode(value).encode()),
            "source_blob":ctx.inventory[entry]["sha"],"test_blob":ctx.inventory[test]["sha"],
            "repository_test_config_used":False,"full_suite":False,"verified_repairs":0,
            "github_writes":False,"production_modified":False,"deployment_authorized":False,
            "queue_modified":False,"execution_authorized":False}


def load_execution(directory,ctx,value,harness,entry,test):
    for name in ("test.mjs","request-pack.json","execution-intent.json","receipt.json"):
        private_file(directory/name)
    pack=load(directory/"request-pack.json");raw=read(directory/"request-pack.json")
    require(pack.get("entry")==entry and pack.get("test")==test
            and read(directory/"test.mjs")==harness and raw==encode(pack).encode(),
            "backend repository execution scope")
    require(proof_pack(pack,load(directory/"execution-intent.json"),ctx.head,ctx.inventory,
                       value["candidate"]["versions"],harness,value["candidate"]["image"])==raw
            and not excluded_paths(value)&set(pack["files"]),"backend repository execution binding")
    require(safe_sources(pack),"backend mock or host dependency")
    return original.validate_receipt(load(directory/"receipt.json"),raw,pack)


def safe_sources(pack):
    return not any(re.search(r"\b(?:jest|require|process|globalThis|global|eval|Function)\b",x["source"])
                   for x in pack["files"].values())


def poll(ctx,state,value,harness,runner,current,private_dir):
    """Up to four preflight candidates, at most one fresh execution or settlement."""
    if value is None:return None
    image=value["candidate"]["image"];versions=value["candidate"]["versions"]
    root=location(state,ctx.head,image,harness)
    for d in (root.parent,root):private_dir(d)
    preflight_deferrals=0;last=None
    def cycle(data):
        return {**data,"backend_original_preflight_deferrals":preflight_deferrals,
                "backend_original_files_considered":preflight_deferrals+int(last is not data)}
    for entry,test in frontier(ctx.inventory,value):
        directory=root/digest(encode([entry,test]).encode())
        private_dir(directory)
        summary=directory/"summary.json";intent=directory/"execution-intent.json"
        if summary.exists() or summary.is_symlink():continue
        started=time.monotonic()
        def close(status,reason,receipt=None):
            ctx.guard.check()
            cases=receipt["cases"] if receipt else []
            data={**binding(ctx,value,harness,entry,test),"stage":"BF","state":status,
                  "reason":reason[:250],"backend_original_suite":True,
                  "backend_original_checks":len(cases),"backend_original_checks_passed":sum(x["passed"] for x in cases),
                  "inclusive_seconds":time.monotonic()-started}
            seal(summary,data);print(encode(data),flush=True)
            return data
        try:
            if intent.exists() or intent.is_symlink():
                if not (directory/"receipt.json").exists():
                    return cycle(close("backend_original_suite_deferred","uncertain prior execution; never repeat"))
                receipt=load_execution(directory,ctx,value,harness,entry,test)
            else:
                require(not (directory/"receipt.json").exists() and not (directory/"receipt.json").is_symlink(),
                        "backend receipt without intent")
                def fetch(row):
                    ctx.guard.check();return ctx.source.blob(row["sha"])
                pack=jest.collect(ctx.head,entry,test,ctx.inventory,fetch,versions)
                require(not excluded_paths(value)&set(pack["files"]),"backend suite overlaps owner probe")
                require(safe_sources(pack),"backend mock or host dependency")
                raw=encode(pack).encode()
                for name,b in (("test.mjs",harness),("request-pack.json",raw)):
                    f=directory/name
                    if f.exists() or f.is_symlink():
                        private_file(f);require(read(f)==b,"backend frozen input changed")
                    else:seal(f,b)
                current()
                seal(intent,{"sha256":digest(raw),"image":image,"harness_sha256":digest(harness)})
                receipt=original.validate_receipt(runner(directory,harness,{"A":raw}),raw,pack)
                require(read(directory/"request-pack.json")==raw and read(directory/"test.mjs")==harness,
                        "backend native inputs changed")
                seal(directory/"receipt.json",receipt)
            current()
            return cycle(close({"suite_passed":"backend_original_suite_passed","suite_mismatch":"backend_original_suite_mismatch",
                          "deferred":"backend_original_suite_deferred"}[receipt["state"]],receipt["reason"],receipt))
        except ReadThrottled:
            # No summary until a saved receipt can be settled against live head.
            # The intent prevents re-execution on a later cycle.
            raise
        except (RuntimeError,ValueError,KeyError,TypeError,IndexError,OSError,subprocess.TimeoutExpired) as exc:
            data=close("backend_original_suite_deferred",type(exc).__name__+": "+str(exc)[:200])
            # Only fast source-policy rejections BEFORE execution intent are
            # batched. A guard, runner, I/O or approval failure ends the cycle.
            if (isinstance(exc,ValueError) and not intent.exists() and not intent.is_symlink()
                    and not (directory/"request-pack.json").exists()
                    and not (directory/"request-pack.json").is_symlink()
                    and str(exc).startswith(("unsupported backend suite dependency",
                        "missing, ambiguous or protected backend suite import",
                        "backend suite closure ", "backend test does not import exact source",
                        "backend suite protected source", "backend suite overlaps owner probe",
                        "backend mock or host dependency"))):
                preflight_deferrals+=1;last=data
                if preflight_deferrals<MAX_PREFLIGHTS:continue
            return cycle(data)
    return cycle(last) if last is not None else None


def mismatch_lead(ctx,state,value,harness,audits):
    if value is None:return None
    root=location(state,ctx.head,value["candidate"]["image"],harness)
    if not root.is_dir() or root.resolve()!=root:return None
    by_path={a["evidence"]["path"]:a for a in audits}
    leads=[]
    for entry,test in frontier(ctx.inventory,value):
        if entry not in by_path or by_path[entry]["evidence"]["blob"]!=ctx.inventory[entry]["sha"]:continue
        d=root/digest(encode([entry,test]).encode())
        if not d.is_dir() or d.resolve()!=d:continue
        try:
            private_file(d/"summary.json");summary=load(d/"summary.json")
            if summary.get("state")!="backend_original_suite_mismatch":continue
            require(all(summary.get(k)==v for k,v in binding(ctx,value,harness,entry,test).items()),
                    "backend mismatch summary binding")
            receipt=load_execution(d,ctx,value,harness,entry,test)
            n=len(receipt["cases"]);passed=sum(x["passed"] for x in receipt["cases"])
            require(receipt["state"]=="suite_mismatch" and n>passed
                    and summary["backend_original_checks"]==n and summary["backend_original_checks_passed"]==passed,
                    "backend mismatch outcome binding")
        except (RuntimeError,ValueError,KeyError,TypeError,IndexError,OSError,AttributeError):continue
        ctx.guard.check();leads.append((n-passed,by_path[entry]))
    return max(leads,key=lambda x:x[0])[1] if leads else None
