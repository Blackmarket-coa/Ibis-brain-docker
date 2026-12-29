"""Backend Jest test closure and separate owner-qualified runtime identity.

No autonomous use until actual immutable runtime qualification and explicit
owner enrollment. Existing Vitest image/harness approvals are unchanged.
"""
import posixpath
import re

from . import backend_jest_lock as lock, original_suite as original
from .autonomous import eligible_path
from .runtime_graph import REFERENCE
from .work_navigation import related_tests, test_imports_source
from .draft_publisher import blob_sha
from .prepared import require
from .scheduler import digest, encode

SCHEMA=1
PROJECT_ROOT="/ibis-native-backend-jest"
IMAGE_PATTERN=re.compile(r"sha256:[0-9a-f]{64}")
SHA=re.compile(r"[0-9a-f]{40}")
HEX=re.compile(r"[0-9a-f]{64}")
RUNTIME_IMPORTS={"zod","ulid"}
TEST=re.compile(r"backend/src/.+/__tests__/[^/]+\.unit\.spec\.[jt]s")
PATH=re.compile(r"backend/src/[A-Za-z0-9_./-]+\.[jt]s")


def source_ok(path,row):
    return (bool(PATH.fullmatch(path)) and eligible_path(path)
            and "/__tests__/" not in path and "/models/" not in path and "/api/" not in path
            and all(p not in ("",".","..","node_modules") and not p.startswith(".") for p in path.split("/"))
            and row.get("type")=="blob" and row.get("mode")=="100644"
            and type(row.get("size")) is int and 0<row["size"]<=original.MAX_FILE
            and bool(SHA.fullmatch(row.get("sha",""))))


def candidates(inventory):
    pairs=[]
    for path,row in inventory.items():
        if not source_ok(path,row):continue
        for test in related_tests(inventory,path):
            if TEST.fullmatch(test):
                pairs.append((row["size"],inventory[test]["size"],path,test))
    return [(x[-2],x[-1]) for x in sorted(pairs)]


def resolve(path,spec,inventory):
    if spec in RUNTIME_IMPORTS:return spec
    label=spec if re.fullmatch(r"[A-Za-z0-9@_./:+-]{1,100}",spec) else "(noncanonical specifier)"
    require(spec.startswith(("./","../")),"unsupported backend suite dependency: "+label)
    base=posixpath.normpath(posixpath.join(posixpath.dirname(path),spec))
    choices=[base] if base.endswith((".ts",".js")) else [base+ext for ext in (".ts",".js")]+[base+"/index"+ext for ext in (".ts",".js")]
    matching=[x for x in choices if x in inventory]
    require(len(matching)==1 and source_ok(matching[0],inventory[matching[0]]),
            "missing, ambiguous or protected backend suite import: "+label)
    return matching[0]


def collect(head,entry,test,inventory,fetch,versions):
    require(SHA.fullmatch(head) and source_ok(entry,inventory[entry])
            and TEST.fullmatch(test) and test in related_tests(inventory,entry)
            and set(versions)==lock.NAMES,"backend suite scope")
    files={};total=0
    def visit(path):
        nonlocal total
        if path in files:return
        require(len(files)<original.MAX_FILES,"backend suite closure count")
        raw=original.exact(inventory[path],fetch,original.MAX_FILE)
        total+=len(raw);require(total<=original.MAX_BYTES,"backend suite closure bytes")
        if path==test:require(test_imports_source(test,raw,entry),"backend test does not import exact source")
        else:require(source_ok(path,inventory[path]),"backend suite protected source")
        refs={};source=raw.decode("utf-8")
        files[path]={"blob":inventory[path]["sha"],"source":source,"imports":refs}
        for m in REFERENCE.finditer(source):
            if re.match(r"(?:import|export)\s+type\s",m[0]):continue
            name=m[1];target=resolve(path,name,inventory);refs[name]=target
            if target not in RUNTIME_IMPORTS:visit(target)
    visit(test);require(entry in files,"missing backend entry")
    return {"mode":"suite","head":head,"entry":entry,"test":test,"versions":versions,"files":files}


def pins(inventory):
    result={}
    for name in lock.SOURCE_FILES:
        row=inventory[lock.PROJECT+"/"+name]
        require(row.get("type")=="blob" and row.get("mode")=="100644" and SHA.fullmatch(row.get("sha","")),
                "backend runtime input identity")
        result[name]=row["sha"]
    return result


def smoke_pack(head,versions):
    entry="backend/src/ibis-smoke/arithmetic.ts"
    test="backend/src/ibis-smoke/__tests__/arithmetic.unit.spec.ts"
    code='import { z } from "zod"; export function twice(x: number) { return z.number().parse(x) * 2 }\n'
    checks='import { twice } from "../arithmetic"; describe("backend smoke", () => { it("uses real transform and zod", () => expect(twice(3)).toBe(6)); it("rejects invalid input", () => expect(() => twice(NaN)).toThrow()); });\n'
    return {"mode":"suite","head":head,"entry":entry,"test":test,"versions":versions,
            "files":{entry:{"blob":blob_sha(code.encode()),"source":code,"imports":{"zod":"zod"}},
                     test:{"blob":blob_sha(checks.encode()),"source":checks,"imports":{"../arithmetic":entry}}}}


def validate_record(record,inventory,base_image,harness):
    require(type(record) is dict and set(record)=={"schema","image","base_image","head","source_blobs",
        "projected_manifest_sha256","projected_lock_sha256","workspace_sha256","harness_sha256",
        "versions","package_manager","probe","smoke"},"Jest runtime receipt schema")
    require(record["schema"]==SCHEMA and IMAGE_PATTERN.fullmatch(record["image"])
            and record["image"]!=base_image and record["base_image"]==base_image
            and SHA.fullmatch(record["head"]) and record["source_blobs"]==pins(inventory)
            and record["harness_sha256"]==digest(harness),"Jest image identity")
    for k in ("projected_manifest_sha256","projected_lock_sha256","workspace_sha256"):
        require(type(record[k]) is str and HEX.fullmatch(record[k]),"Jest projection digest")
    v=record["versions"];pm=record["package_manager"]
    require(type(v) is dict and set(v)==lock.NAMES and all(type(x) is str and original.VERSION.fullmatch(x) for x in v.values()),
            "Jest runtime dependency versions")
    require(type(pm) is dict and set(pm)=={"version","integrity"} and pm["version"]==lock.MANAGER
            and re.fullmatch(r"sha512-[A-Za-z0-9+/]+={0,2}",pm["integrity"]),"Jest manager evidence")
    probe={"mode":"probe","versions":v};smoke=smoke_pack(record["head"],v)
    require(original.validate_receipt(record["probe"],encode(probe).encode(),probe)["state"]=="runtime_ready",
            "Jest probe result")
    require(original.validate_receipt(record["smoke"],encode(smoke).encode(),smoke)["state"]=="suite_passed"
            and len(record["smoke"]["cases"])==2,"Jest actual native smoke result")
    return record["image"]
