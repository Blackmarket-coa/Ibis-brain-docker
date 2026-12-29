"""Pinned original Vitest test-file qualification, read-only observations.

Do not use package scripts, repository configs, downloads, generated tests,
arbitrary model commands, or production dependencies. One bounded source
closure, from the approved repository, with exact direct dependency versions
from its lockfile. A selected suite is NOT the full repository suite.
"""
import json
import posixpath
import re

from .autonomous import eligible_path
from .draft_publisher import blob_sha
from .local_context import EXTENSIONS
from .runtime_graph import REFERENCE
from .work_navigation import related_tests, test_imports_source
from .prepared import require
from .scheduler import digest, encode

PROJECT="vendor-panel"
PREFIX=PROJECT+"/src/"
DIRECTORY="original-vitest-v2"
PRIOR_DIRECTORY="original-vitest-v1"
PRIOR_OVERRIDE_DEFERRAL="ValueError: manifest/lock direct specifier differs"
WORKSPACE="pnpm-workspace.yaml"
PACKAGES={"vitest","vite","react","react-dom","date-fns","zod","lodash","@tanstack/react-query"}
REQUIRED={"vitest","vite"}
MAX_FILES=16
MAX_BYTES=96000
MAX_FILE=24000
MAX_SUITES=32
SHA=re.compile(r"[0-9a-f]{40}")
VERSION=re.compile(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?")
PATH=re.compile(r"vendor-panel/src/[A-Za-z0-9_./-]+\.(?:ts|tsx|js|jsx)")


def file_ok(path,row):
    return (PATH.fullmatch(path) and eligible_path(path)
            and all(x not in ("",".","..","node_modules") and not x.startswith(".") for x in path.split("/"))
            and row.get("type")=="blob" and row.get("mode")=="100644"
            and type(row.get("size")) is int and 0<row["size"]<=MAX_FILE
            and type(row.get("sha")) is str and SHA.fullmatch(row["sha"]))


def exact(row,fetch,limit):
    require(row.get("type")=="blob" and row.get("mode")=="100644"
            and type(row.get("size")) is int and 0<row["size"]<=limit
            and type(row.get("sha")) is str and SHA.fullmatch(row["sha"]),"suite input metadata")
    raw=fetch(row)
    require(type(raw) is bytes and len(raw)==row["size"] and blob_sha(raw)==row["sha"],"suite input blob identity")
    return raw


def scalar(text):
    # Only flat scalar text; do not interpret YAML quoting/escapes, aliases,
    # tags, mapping values, commands or embedded configuration.
    if text[:1] in ("'",'"'):
        require(len(text)>=2 and text[-1]==text[0] and text[0] not in text[1:-1],
                "unsupported quoted lock scalar")
        text=text[1:-1]
    require(text and not any(c in text for c in ("'",'"',"\\","\n","\r","\t")),
            "unsupported lock scalar")
    return text


def stable_range(specifier,version):
    m=re.fullmatch(r"(\^|~|>=)?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)",specifier)
    v=re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)",version)
    require(m is not None and v is not None,"unsupported direct stable semver range")
    base=tuple(map(int,m.groups()[1:]));actual=tuple(map(int,v.groups()))
    op=m[1]
    if op==">=":return actual>=base
    if op=="~":return base<=actual<(base[0],base[1]+1,0)
    if op=="^":
        upper=(base[0]+1,0,0) if base[0] else ((0,base[1]+1,0) if base[1] else (0,0,base[2]+1))
        return base<=actual<upper
    return actual==base


def flat_overrides(raw):
    if raw is None:return {}
    lines=raw.decode("utf-8").splitlines()
    starts=[i for i,line in enumerate(lines) if line=="overrides:"]
    require(len(starts)<=1,"duplicate overrides block")
    if not starts:return {}
    data={}
    for line in lines[starts[0]+1:]:
        if not line.strip() or line.lstrip().startswith("#"):continue
        if not line[0].isspace():break
        m=re.fullmatch(r"""  (['"][A-Za-z0-9_@./-]+['"]|[A-Za-z0-9_@./-]+): (.+)""",line)
        require(m is not None,"unsupported workspace/lock override syntax")
        name=scalar(m[1]);value=scalar(m[2])
        require(name not in data,"duplicate workspace/lock override key")
        require(re.fullmatch(r"(?:\^|~|>=)?[0-9]+\.[0-9]+\.[0-9]+",value),
                "unsupported workspace/lock override value")
        data[name]=value
    return data


def locked_versions(manifest_raw,lock_raw,workspace_raw=None):
    """Pinned pnpm v9 single-root importer + matching workspace overrides."""
    manifest=json.loads(manifest_raw)
    require(not manifest.get("pnpm",{}).get("overrides"),"legacy manifest overrides unsupported")
    declared={}
    for key in ("dependencies","devDependencies"):
        for name,specifier in manifest.get(key,{}).items():
            if name in PACKAGES:
                require(name not in declared and type(specifier) is str,"ambiguous direct dependency")
                declared[name]=specifier
    overrides=flat_overrides(workspace_raw)
    require(overrides==flat_overrides(lock_raw),"workspace/lock override mappings differ")
    lines=lock_raw.decode("utf-8").splitlines()
    require(lines and lines[0]=="lockfileVersion: '9.0'","unsupported lockfile format")
    starts=[i for i,line in enumerate(lines) if line=="importers:"]
    require(len(starts)==1,"lock importer identity")
    start=starts[0]+1; end=next((i for i in range(start,len(lines)) if lines[i] and not lines[i][0].isspace()),len(lines))
    region=lines[start:end]
    roots=[line.strip() for line in region if re.fullmatch(r"  \S+:",line)]
    require(roots==[".:"],"only the exact root importer supported")
    versions={}
    for i,line in enumerate(region):
        m=re.fullmatch(r"      ('[^']+'|[A-Za-z0-9_@./-]+):",line)
        if not m:continue
        name=scalar(m[1])
        if name not in declared:continue
        require(name not in versions and i+2<len(region),"duplicate lock package")
        spec=re.fullmatch(r"        specifier: (.+)",region[i+1])
        val=re.fullmatch(r"        version: (.+)",region[i+2])
        effective=overrides.get(name,declared[name])
        require(spec and val and scalar(spec[1])==effective,"manifest/workspace/lock direct specifier differs: "+name)
        v=scalar(val[1]).split("(",1)[0]
        require(VERSION.fullmatch(v) and stable_range(effective,v) and stable_range(declared[name],v),
                "locked version outside supported declared/effective range: "+name)
        versions[name]=v
    require(REQUIRED<=versions.keys() and set(versions)==set(declared),"direct lock entries missing")
    return versions


def inputs(inventory,fetch):
    manifest=exact(inventory[PROJECT+"/package.json"],fetch,32000)
    lock=exact(inventory[PROJECT+"/pnpm-lock.yaml"],fetch,2**20)
    path=PROJECT+"/"+WORKSPACE
    workspace=exact(inventory[path],fetch,32000) if path in inventory else None
    return manifest,lock,workspace,locked_versions(manifest,lock,workspace)


def resolve(path,specifier,inventory):
    if specifier in PACKAGES:return specifier
    if specifier.startswith(("./","../")):
        base=posixpath.normpath(posixpath.join(posixpath.dirname(path),specifier))
    elif specifier.startswith("@/"):
        base=posixpath.normpath(PREFIX+specifier[2:])
    else:
        # Bounded diagnostic only. Do not echo URLs, free-form import strings,
        # arbitrary paths, or any raw source. No new package is admitted.
        if re.fullmatch(r"(?:node:)?(?:@[a-z0-9_-]+/)?[a-z0-9][a-z0-9_.-]*(?:/[a-z0-9][a-z0-9_.-]*){0,3}",specifier) and len(specifier)<=80:
            raise ValueError("unsupported suite dependency: "+specifier)
        raise ValueError("unsupported suite dependency: non-package specifier")
    choices=[base] if base.endswith(EXTENSIONS) else [base+e for e in EXTENSIONS]+[base+"/index"+e for e in EXTENSIONS]
    matches=[p for p in choices if p in inventory]
    require(len(matches)==1 and file_ok(matches[0],inventory[matches[0]]),"missing, ambiguous, or protected suite dependency")
    return matches[0]


def collect(head,entry,test,inventory,fetch,versions):
    require(SHA.fullmatch(head) and file_ok(entry,inventory[entry]) and test in related_tests(inventory,entry),
            "original suite scope")
    files={};bytes_used=0;deps=set(REQUIRED)
    def visit(path):
        nonlocal bytes_used
        if path in files:return
        require(len(files)<MAX_FILES,"suite closure count")
        raw=exact(inventory[path],fetch,MAX_FILE);bytes_used+=len(raw)
        require(bytes_used<=MAX_BYTES,"suite closure bytes")
        if path==test:require(test_imports_source(path,raw,entry),"test does not import exact source")
        else:require(file_ok(path,inventory[path]),"suite source scope")
        imports={}
        source=raw.decode("utf-8")
        files[path]={"blob":inventory[path]["sha"],"source":source,"imports":imports}
        for m in REFERENCE.finditer(source):
            if re.match(r"(?:import|export)\s+type\s",m[0]):continue
            name=m[1];target=resolve(path,name,inventory);imports[name]=target
            if target in PACKAGES:deps.add(target)
            else:visit(target)
    visit(test)
    require(entry in files and "vitest" in files[test]["imports"],"test must statically import real Vitest and source")
    require(deps<=versions.keys(),"suite direct dependency not locked")
    return {"mode":"suite","head":head,"entry":entry,"test":test,"versions":{k:versions[k] for k in sorted(deps)},
            "files":files}


def candidates(inventory):
    rows=[]
    for path,row in inventory.items():
        if not file_ok(path,row):continue
        for test in related_tests(inventory,path):
            rows.append((not path.endswith((".ts",".js")),row["size"],inventory[test]["size"],path,test))
    return [(x[-2],x[-1]) for x in sorted(rows)]


def validate_receipt(result,request_bytes,pack):
    require(type(result) is dict and set(result)=={"hashes","state","reason","versions","cases"}
            and result["hashes"]=={"A":digest(request_bytes)}
            and type(result["reason"]) is str and len(result["reason"])<=160
            and result["state"] in ("runtime_ready","suite_passed","suite_mismatch","deferred"),"original suite receipt")
    versions=result["versions"];cases=result["cases"]
    require(type(versions) is dict and set(versions)<=set(pack["versions"])
            and all(versions[k]==pack["versions"][k] for k in versions)
            and type(cases) is list and len(cases)<=100,"original suite versions/count")
    seen=set()
    for case in cases:
        require(type(case) is dict and set(case)=={"id","passed"} and type(case["id"]) is str
                and re.fullmatch(r"[0-9a-f]{64}",case["id"]) and case["id"] not in seen
                and type(case["passed"]) is bool,"original suite case identity")
        seen.add(case["id"])
    state=result["state"]
    if state=="deferred":require(not cases,"deferred suite cannot claim tests")
    else:
        require(versions==pack["versions"],"original suite lock mismatch")
        if pack["mode"]=="probe":require(state=="runtime_ready" and not cases,"runtime probe result")
        else:require(cases and state==("suite_passed" if all(c["passed"] for c in cases) else "suite_mismatch"),
                     "suite outcomes inconsistent")
    return result
