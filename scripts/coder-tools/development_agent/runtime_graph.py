"""Pinned, read-only runtime closure for the isolated verification lane.

Discovery is conservative: a TypeScript AST check inside the pinned image
independently checks the static graph before execution or model inference.
No package installation, alias guessing, mutable refs or protected paths.
"""
import posixpath
import re

from .autonomous import eligible_path, validate_tests
from .draft_publisher import blob_sha
from .local_context import IMPORT_CLAUSE, NAMED
from .prepared import require

MAX_MODULES = 24
MAX_BYTES = 64000
MAX_DEPTH = 8
MAX_MODULE_BYTES = 24000
NATIVE = {"crypto", "node:crypto"}
# Static import/reexport candidates (the independent TS AST must agree).
REFERENCE = re.compile(r"""\b(?:import\s+(?:type\s+)?"""+IMPORT_CLAUSE+
                       r"""|export\s+(?:type\s+)?(?:"""+NAMED+
                       r"""|\*))\s+from\s*["']([^"'\n]{1,220})["']""")


def allowed(path, row, project):
    return (eligible_path(path) and path.startswith(project)
            and path.endswith((".ts", ".js")) and "/api/" not in path
            and "/models/" not in path and not re.search(r"feature[-_]?flags?",path,re.I)
            and row.get("type")=="blob" and row.get("mode")=="100644"
            and type(row.get("size")) is int and 0<row["size"]<=MAX_MODULE_BYTES
            and type(row.get("sha")) is str and re.fullmatch(r"[0-9a-f]{40}",row["sha"]))


def references(path, raw, inventory, project):
    result={}
    for m in REFERENCE.finditer(raw.decode("utf-8")):
        if re.match(r"(?:import|export)\s+type\s",m[0]):continue
        spec=m[1]
        if spec in NATIVE:
            result[spec]="@native/sha256"
            continue
        require(spec.startswith(("./","../")), "unsupported runtime dependency: "+spec)
        target=posixpath.normpath(posixpath.join(posixpath.dirname(path),spec))
        require(target.startswith(project) and "node_modules" not in target.split("/"),"runtime dependency outside project")
        names=[target] if target.endswith((".ts",".js",".tsx",".jsx")) else [
            target+e for e in (".ts",".js",".tsx",".jsx")]+[
            target+"/index"+e for e in (".ts",".js",".tsx",".jsx")]
        matches=[n for n in names if n in inventory]
        require(len(matches)==1,"missing or ambiguous runtime dependency: "+spec)
        require(allowed(matches[0],inventory[matches[0]],project),"runtime dependency outside bounded scope")
        result[spec]=matches[0]
    return result


def collect(head, entry, inventory, fetch):
    """Build a closed, bounded source graph; every fetched blob verified."""
    project=entry.split("/",1)[0]+"/src/"
    modules={};visiting=set();total=0
    def visit(path,depth):
        nonlocal total
        require(depth<=MAX_DEPTH and path not in visiting,"runtime graph depth or cycle")
        if path in modules:return
        row=inventory.get(path,{})
        require(len(modules)<MAX_MODULES and allowed(path,row,project),"runtime graph module scope/count")
        raw=fetch(row)
        require(type(raw) is bytes and len(raw)==row["size"] and blob_sha(raw)==row["sha"],"runtime graph blob identity")
        total+=len(raw)
        require(total<=MAX_BYTES,"runtime graph byte bound")
        refs=references(path,raw,inventory,project)
        modules[path]={"blob":row["sha"],"source":raw.decode("utf-8"),"imports":refs}
        visiting.add(path)
        for target in sorted(set(refs.values())-{"@native/sha256"}):visit(target,depth+1)
        visiting.remove(path)
    visit(entry,0)
    require(len(modules)>1,"no local runtime dependency to execute")
    return {"version":1,"head":head,"entry":entry,"modules":modules}


def validate_graph(graph, head, entry, inventory):
    require(type(graph) is dict and set(graph)=={"version","head","entry","modules"}
            and graph["version"]==1 and graph["entry"]==entry and graph["head"]==head
            and type(graph["modules"]) is dict and 1<len(graph["modules"])<=MAX_MODULES,"runtime graph identity")
    by_blob={}
    for path,row in graph["modules"].items():
        require(type(row) is dict and set(row)=={"blob","source","imports"} and type(row["source"]) is str,
                "runtime graph module record")
        require(path in inventory and row["blob"]==inventory[path]["sha"],"runtime graph pin")
        by_blob[row["blob"]]=row["source"].encode()
    expected=collect(head,entry,inventory,lambda row:by_blob[row["sha"]])
    require(expected==graph,"runtime graph changed or incomplete")
    return graph


def validate_spec(spec):
    validate_tests(spec,verification_only=True)
    for case in spec["cases"]:
        require(not case.get("mocks") and not case.get("globals"),"runtime graph cases cannot use mocks or globals")
        require(set(case["expected"]) in ({"return"},{"throws"},{"undefined"},{"at","equals"}),
                "runtime graph requires a return, throw, undefined or property projection")
    return spec
