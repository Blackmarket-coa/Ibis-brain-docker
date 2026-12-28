"""Owner-enrolled, immutable native-test dependency image.

This is distinct from the existing BF image. The autonomous worker never
installs dependencies, builds images, modifies enrollment, or trusts a tag.
"""
import json
import os
from pathlib import Path
import re
import stat

from . import original_suite
from .draft_publisher import blob_sha
from .prepared import require
from .scheduler import digest,encode
from .fedora import load,read

SCHEMA=1
APPROVAL=Path("/etc/ibis-native-vitest.json")
PACKAGE_MANAGER="11.28.8"
PROJECT_ROOT="/ibis-native-vendor"
SOURCE_FILES=("package.json","pnpm-lock.yaml","pnpm-workspace.yaml")
EXTRA={"@types/node"}
NAMES=original_suite.PACKAGES|EXTRA
IMAGE_PATTERN=re.compile(r"sha256:[a-f0-9]{64}")
HEX=re.compile(r"[a-f0-9]{64}")
SHA=re.compile(r"[a-f0-9]{40}")


def projection(manifest_raw,lock_raw,workspace_raw):
    """Keep the exact selected root importer rows and all original snapshots.

    No new resolution, no repository scripts/config execution. pnpm's frozen
    install independently checks the projection before using its resolutions.
    """
    versions=original_suite.locked_versions(manifest_raw,lock_raw,workspace_raw)
    require(set(versions)==original_suite.PACKAGES,"native image requires all approved dependencies")
    manifest=json.loads(manifest_raw)
    require(manifest.get("packageManager")=="pnpm@"+PACKAGE_MANAGER,"unsupported pinned package manager")
    text=lock_raw.decode("utf-8")
    require(text.count("\nimporters:\n")==1 and text.count("\npackages:\n")==1
            and text.count("\nsnapshots:\n")==1,"native lock layout")
    before,rest=text.split("\nimporters:\n",1)
    importer,snapshots=rest.split("\npackages:\n",1)
    lines=importer.strip("\n").splitlines()
    require(lines and lines[0]=="  .:","native lock root importer")
    groups={}
    section=None;cursor=1
    while cursor<len(lines):
        line=lines[cursor]
        if line=="":cursor+=1;continue
        if line in ("    dependencies:","    devDependencies:"):
            section=line.strip()[:-1]
            require(section not in groups,"duplicate native importer group")
            groups[section]={};cursor+=1;continue
        m=re.fullmatch(r"      ('[^']+'|[A-Za-z0-9_@./-]+):",line)
        require(section is not None and m and cursor+2<len(lines),"unsupported native importer record")
        name=original_suite.scalar(m[1])
        spec=re.fullmatch(r"        specifier: (.+)",lines[cursor+1])
        version=re.fullmatch(r"        version: (.+)",lines[cursor+2])
        require(spec and version and name not in groups[section],"native importer record shape")
        groups[section][name]=lines[cursor:cursor+3];cursor+=3
    require(set(groups)=={"dependencies","devDependencies"},"native dependency groups")
    projected={"name":"ibis-native-vitest-runtime","version":"0.0.0","private":True,
               "type":"module","packageManager":"pnpm@"+PACKAGE_MANAGER}
    body=["","  .:"]
    chosen=set()
    for section in ("dependencies","devDependencies"):
        declared=manifest.get(section,{})
        selected={n:v for n,v in declared.items() if n in NAMES}
        require(not (chosen & set(selected)) and set(selected)<=groups[section].keys(),"projected dependency identity")
        chosen.update(selected)
        projected[section]=selected
        body.append("    "+section+":")
        for n,row in groups[section].items():
            if n in selected:body.extend(row)
    require(chosen==NAMES,"native image missing allowed dependency")
    # Preserve the actual locked @types/node peer pin, not a new resolution.
    peer=groups["devDependencies"]["@types/node"]
    spec=original_suite.scalar(peer[1].split(": ",1)[1])
    ver=original_suite.scalar(peer[2].split(": ",1)[1])
    require(spec==projected["devDependencies"]["@types/node"]
            and original_suite.stable_range(spec,ver),"native Node type peer lock")
    # All source package resolutions remain original security-pinned entries.
    # Refuse non-registry source references/lock resolutions rather than
    # allowing Git, local dependencies, custom tarballs, or arbitrary URLs.
    package_section=snapshots.split("\nsnapshots:\n",1)[0]
    entries=re.split(r"(?m)^  (?=\S.*:$)",package_section)
    require(len(entries)>1 and not entries[0].strip(),"native package resolution inventory")
    for entry in entries[1:]:
        resolutions=[line for line in entry.splitlines() if line.startswith("    resolution:")]
        require(len(resolutions)==1 and re.fullmatch(r"    resolution: \{integrity: sha512-[A-Za-z0-9+/]+={0,2}\}",resolutions[0]),
                "unsupported non-integrity package resolution")
    require(not re.search(r"(?m)^\s*(?:specifier|version|tarball|directory|repo):\s*['\"]?(?:file:|link:|workspace:|git\+|https?://)",text),
            "unsupported external lock source")
    projected_lock=(before+"\nimporters:\n"+"\n".join(body)+"\n\npackages:\n"+snapshots).encode()
    projected_manifest=(json.dumps(projected,sort_keys=True,indent=2)+"\n").encode()
    # Only the verified override scalars are emitted. Do not carry other
    # repository workspace settings, allowBuilds, registries or hooks.
    overrides=original_suite.flat_overrides(workspace_raw)
    generated_workspace=("overrides:\n"+"".join("  "+json.dumps(k)+": "+json.dumps(v)+"\n"
                        for k,v in sorted(overrides.items()))).encode()
    require(original_suite.locked_versions(projected_manifest,projected_lock,generated_workspace)==versions,
            "projected lock changed direct versions")
    return projected_manifest,projected_lock,generated_workspace,versions


def smoke_pack(head,versions):
    entry="vendor-panel/src/ibis-smoke/arithmetic.ts"
    test="vendor-panel/src/ibis-smoke/arithmetic.test.ts"
    src=b"export function twice(value: number) { return value * 2 }\n"
    test_src=b'import { test, expect } from "vitest"; import { twice } from "./arithmetic"; test("native smoke", () => expect(twice(3)).toBe(6))\n'
    return {"mode":"suite","head":head,"entry":entry,"test":test,"versions":versions,
            "files":{entry:{"blob":blob_sha(src),"source":src.decode(),"imports":{}},
                     test:{"blob":blob_sha(test_src),"source":test_src.decode(),"imports":{"vitest":"vitest","./arithmetic":entry}}}}


def pins(inventory):
    out={}
    for name in SOURCE_FILES:
        row=inventory[original_suite.PROJECT+"/"+name]
        require(row.get("type")=="blob" and row.get("mode")=="100644" and SHA.fullmatch(row.get("sha","")),
                "native image dependency input identity")
        out[name]=row["sha"]
    return out


def validate_record(record,inventory,base_image,harness):
    require(type(record) is dict and set(record)=={"schema","image","base_image","head","source_blobs",
            "projected_manifest_sha256","projected_lock_sha256","workspace_sha256","harness_sha256",
            "versions","package_manager","probe","smoke"},"native image receipt schema")
    require(record["schema"]==SCHEMA and IMAGE_PATTERN.fullmatch(record["image"])
            and record["image"]!=base_image and record["base_image"]==base_image
            and SHA.fullmatch(record["head"]) and record["source_blobs"]==pins(inventory)
            and record["harness_sha256"]==digest(harness),"native image pin/input identity")
    for key in ("projected_manifest_sha256","projected_lock_sha256","workspace_sha256"):
        require(type(record[key]) is str and HEX.fullmatch(record[key]),"native image projection digest")
    versions=record["versions"];pm=record["package_manager"]
    require(type(versions) is dict and set(versions)==original_suite.PACKAGES
            and all(type(v) is str and original_suite.VERSION.fullmatch(v) for v in versions.values()),
            "native image version receipt")
    require(type(pm) is dict and set(pm)=={"version","integrity"} and pm["version"]==PACKAGE_MANAGER
            and type(pm["integrity"]) is str and re.fullmatch(r"sha512-[A-Za-z0-9+/]+={0,2}",pm["integrity"]),
            "native image package manager receipt")
    probe={"mode":"probe","versions":versions}
    smoke=smoke_pack(record["head"],versions)
    require(original_suite.validate_receipt(record["probe"],encode(probe).encode(),probe)["state"]=="runtime_ready",
            "native image direct runtime probe")
    require(original_suite.validate_receipt(record["smoke"],encode(smoke).encode(),smoke)["state"]=="suite_passed"
            and len(record["smoke"]["cases"])==1,"native image actual runner smoke")
    return record["image"]


def approved_image(inventory,base_image,harness,path=APPROVAL):
    """Only a root-owned, non-writable enrollment can select a new image."""
    path=Path(path)
    if not path.exists() and not path.is_symlink():return None
    s=path.lstat()
    require(stat.S_ISREG(s.st_mode) and s.st_uid==0 and s.st_mode&0o022==0
            and path.resolve()==path and s.st_size<=32000,"root-owned native image enrollment required")
    return validate_record(load(path),inventory,base_image,harness)
