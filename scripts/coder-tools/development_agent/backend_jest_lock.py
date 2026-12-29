"""Read-only projection of the exact backend pnpm lock for a future isolated Jest runner.

No installs, registry requests, package scripts or production dependencies.
Every retained package/snapshot record is an unchanged span of the pinned lock.
"""
import json
import re

from . import original_suite as original
from .prepared import require

PROJECT = "backend"
NAMES = {"jest", "@swc/core", "@swc/jest", "@types/jest", "@types/node",
         "typescript", "zod", "ulid"}
SOURCE_FILES = ("package.json", "pnpm-lock.yaml", "pnpm-workspace.yaml")
MANAGER = "11.28.8"
NAME = r"(?:@[a-z0-9_.-]+/)?[a-z0-9_.-]+"
VERSION = r"[0-9]+\.[0-9]+\.[0-9]+(?:-[a-zA-Z0-9.-]+)?"
ROOT = re.compile(NAME + "@" + VERSION)
GROUPS = {"dependencies", "optionalDependencies", "transitivePeerDependencies", "optional"}
MAX_CLOSURE = 512


def inputs(inventory, fetch):
    return tuple(original.exact(inventory[PROJECT+"/"+n], fetch, 2**20 if n=="pnpm-lock.yaml" else 32000)
                 for n in SOURCE_FILES)


def records(region):
    # The pnpm v9 mapping uses two-space keys and exactly preserved bodies.
    out = {}
    name = None
    for line in region.splitlines():
        if not line.strip():
            continue
        require("\t" not in line and "\r" not in line, "unsupported lock record whitespace")
        if line.startswith("  ") and not line.startswith("   "):
            m = re.fullmatch(r"  (.+?):(?: \{\})?", line)
            require(m is not None, "unsupported lock record header")
            name = original.scalar(m[1])
            require(0 < len(name) <= 8192 and name not in out, "ambiguous lock record")
            out[name] = [line]
        else:
            require(name is not None and line.startswith("    "), "unsupported lock record nesting")
            out[name].append(line)
    require(out and len(out)<=4000, "bounded lock record inventory")
    return out


def root_rows(region):
    lines = region.strip("\n").splitlines()
    require(lines and lines[0]=="  .:", "backend single root importer required")
    groups={};group=None;i=1
    while i<len(lines):
        line=lines[i]
        if not line: i+=1;continue
        if line in ("    dependencies:","    devDependencies:"):
            group=line.strip()[:-1]
            require(group not in groups,"duplicate backend dependency group")
            groups[group]={};i+=1;continue
        m=re.fullmatch(r"      ('[^']+'|[A-Za-z0-9_@./-]+):",line)
        require(group is not None and m is not None and i+2<len(lines),"backend importer row")
        name=original.scalar(m[1])
        spec=re.fullmatch(r"        specifier: (.+)",lines[i+1])
        val=re.fullmatch(r"        version: (.+)",lines[i+2])
        require(spec and val and name not in groups[group],"backend importer record")
        groups[group][name]=(original.scalar(spec[1]),original.scalar(val[1]),lines[i:i+3])
        i+=3
    require(set(groups)=={"dependencies","devDependencies"},"backend importer groups")
    return groups


def snapshot_keys(key, body):
    """Only exact literal registry edge values in the supported snapshot grammar."""
    base=key.split("(",1)[0]
    require(ROOT.fullmatch(base) and len(key)<=8192 and re.fullmatch(r"[A-Za-z0-9@/_.()+-]+",key)
            and key.count("(")==key.count(")") and "patch_hash" not in key,
            "unsupported selected backend snapshot")
    group=None;seen=set();deps=[];names=set()
    if body[0].endswith(": {}"):
        require(len(body)==1,"nonempty empty snapshot")
    for line in body[1:]:
        if line.startswith("    ") and not line.startswith("     "):
            m=re.fullmatch(r"    ([A-Za-z]+):(?: (true))?",line)
            require(m and m[1] in GROUPS and m[1] not in seen
                    and ((m[1]=="optional")==bool(m[2])),"unsupported backend snapshot group")
            group=m[1];seen.add(group);continue
        if group in ("dependencies","optionalDependencies"):
            m=re.fullmatch(r"      (.+?): (.+)",line)
            require(m is not None,"unsupported backend snapshot edge")
            name=original.scalar(m[1]);val=original.scalar(m[2])
            require(re.fullmatch(NAME,name) and (group,name) not in names
                    and ROOT.fullmatch((name+"@"+val).split("(",1)[0]),"unsupported snapshot dependency identity")
            names.add((group,name));deps.append(name+"@"+val)
        elif group=="transitivePeerDependencies":
            require(re.fullmatch(r"      - ['\"]?"+NAME+r"['\"]?",line),"unsupported peer metadata")
        else:raise ValueError("unsupported snapshot content")
    return base,deps


def workspace_patches(raw):
    lines=raw.decode("utf-8").splitlines()
    starts=[i for i,line in enumerate(lines) if line=="patchedDependencies:"]
    require(len(starts)<=1,"ambiguous workspace patch mapping")
    if not starts:return set()
    keys=set()
    for line in lines[starts[0]+1:]:
        if not line.strip() or line.lstrip().startswith("#"):continue
        if not line[0].isspace():break
        m=re.fullmatch(r"  (.+?): (.+)",line)
        require(m is not None,"unsupported workspace patch mapping")
        name=original.scalar(m[1]);path=original.scalar(m[2])
        require(ROOT.fullmatch(name) and name not in keys
                and re.fullmatch(r"patches/[A-Za-z0-9_@./-]+\.patch",path)
                and all(x not in ("",".","..") and not x.startswith(".") for x in path.split("/")),
                "unsupported workspace patch reference")
        keys.add(name)
    require(keys,"empty workspace patch mapping")
    return keys


def projection(manifest_raw, lock_raw, workspace_raw):
    require(all(type(x) is bytes and 0<len(x)<=2**20 for x in (manifest_raw,lock_raw,workspace_raw)),
            "bounded backend lock inputs")
    manifest=json.loads(manifest_raw)
    require(manifest.get("packageManager")=="pnpm@"+MANAGER and not manifest.get("pnpm",{}).get("overrides"),
            "backend package manager identity")
    text=lock_raw.decode("utf-8")
    require(text.startswith("lockfileVersion: '9.0'\n") and all(text.count("\n"+x+":\n")==1 for x in ("importers","packages","snapshots")),
            "backend pnpm v9 lock layout")
    header,tail=text.split("\nimporters:\n")
    importer,tail=tail.split("\npackages:\n")
    packages,snapshots=tail.split("\nsnapshots:\n")
    require("\nsettings:\n" in header,"backend lock settings")
    overrides=original.flat_overrides(workspace_raw)
    require(overrides==original.flat_overrides(lock_raw),"backend workspace/lock override mismatch")
    patched=set()
    if "\npatchedDependencies:\n" in header:
        require(header.count("\npatchedDependencies:\n")==1,"ambiguous patch mapping")
        header,patches=header.split("\npatchedDependencies:\n")
        for line in patches.splitlines():
            if not line:continue
            m=re.fullmatch(r"  (.+?): ([0-9a-f]{64})",line)
            require(m is not None,"unsupported backend patch lock")
            key=original.scalar(m[1])
            require(ROOT.fullmatch(key) and key not in patched,"unsupported patch identity")
            patched.add(key)
        require(patched,"empty patch mapping")
    require(patched==workspace_patches(workspace_raw),"backend workspace/lock patch keys differ")
    # Emit only the exact validated lock override map and standard pnpm v9 settings.
    # No workspace allowBuilds, patched dependency, local source, custom registries,
    # or repository scripts enter the isolated package.
    expected_head="lockfileVersion: '9.0'\n\nsettings:\n  autoInstallPeers: true\n  excludeLinksFromLockfile: false"
    require(header.split("\n\noverrides:",1)[0].strip()==expected_head,"unsupported backend lock settings")
    rows=root_rows(importer);package_rows=records(packages);snapshot_rows=records(snapshots)
    projected={"name":"ibis-native-backend-jest-runtime","version":"0.0.0","private":True,
               "packageManager":"pnpm@"+MANAGER}
    importer_out=["","  .:"];queue=[];versions={};chosen=set()
    for group in ("dependencies","devDependencies"):
        declared=manifest.get(group,{})
        selected={k:v for k,v in declared.items() if k in NAMES}
        require(not (chosen&selected.keys()),"duplicate selected direct package")
        projected[group]=selected;chosen.update(selected);importer_out.append("    "+group+":")
        for key,(spec,val,record) in rows[group].items():
            if key not in selected:continue
            effective=overrides.get(key,selected[key]);version=val.split("(",1)[0]
            require(spec==effective and original.stable_range(effective,version)
                    and original.stable_range(selected[key],version),"backend direct lock version mismatch")
            versions[key]=version;queue.append(key+"@"+val);importer_out.extend(record)
    require(chosen==set(versions)==NAMES,"backend exact required direct pins")
    seen=set();used=set()
    while queue:
        key=queue.pop()
        if key in seen:continue
        require(len(seen)<MAX_CLOSURE and key in snapshot_rows,"missing or excessive backend snapshot closure")
        base,children=snapshot_keys(key,snapshot_rows[key])
        require(base in package_rows and base not in patched,"selected patched or missing package")
        resolution=[x for x in package_rows[base] if x.startswith("    resolution:")]
        require(len(resolution)==1 and re.fullmatch(r"    resolution: \{integrity: sha512-[A-Za-z0-9+/]+={0,2}\}",resolution[0]),
                "selected nonregistry or nonintegrity package")
        # Retained package metadata cannot redirect a registry request.
        require(not any(re.search(r"^\s*(?:tarball|directory|repo|path):",x) for x in package_rows[base]),
                "selected external package metadata")
        seen.add(key);used.add(base);queue.extend(children)
    lock_overrides="\n".join("  "+json.dumps(k)+": "+json.dumps(v) for k,v in sorted(overrides.items()))
    workspace_out=("overrides:\n"+lock_overrides+"\n").encode()
    def emit(table,keys):return "\n\n".join("\n".join(table[k]) for k in table if k in keys)
    lock_out=(expected_head+"\n\noverrides:\n"+lock_overrides+"\n\nimporters:\n"+"\n".join(importer_out)
              +"\n\npackages:\n\n"+emit(package_rows,used)+"\n\nsnapshots:\n\n"+emit(snapshot_rows,seen)+"\n").encode()
    manifest_out=(json.dumps(projected,sort_keys=True,indent=2)+"\n").encode()
    require(len(lock_out)<=2**20,"projected backend lock bound")
    return manifest_out,lock_out,workspace_out,versions,{"packages":len(used),"snapshots":len(seen)}
