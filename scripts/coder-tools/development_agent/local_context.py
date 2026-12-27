"""Conservative static relative-import lookup against the pinned source tree.

Only unambiguous same-project, already eligible source blobs can be context.
No alias guessing, dependency execution, symlinks, write authority or recursive
module loading. Cache-only reverse lookup is explicitly incomplete.
"""
import posixpath
import re

from .autonomous import eligible_path
from .work_navigation import source_preview, HEAD

MAX_LOCAL_SOURCE = 24000
MAX_IMPORTS = 3
MAX_CALLERS = 1
MAX_CACHED_SCAN = 80
MAX_LOCAL_EXCERPT = 2200
EXTENSIONS = (".ts", ".tsx", ".js", ".jsx")
# Static directory-relative imports and reexports only, including named imports,
# namespaces, and default + named imports. No bare dynamic/module specifiers.
IDENT = r"[A-Za-z_$][\w$]*"
NAMED = r"\{[^}]{1,1500}\}"
NAMESPACE = r"\*\s+as\s+"+IDENT
IMPORT_CLAUSE = r"(?:"+NAMED+"|"+NAMESPACE+"|"+IDENT+r"(?:\s*,\s*(?:"+NAMED+"|"+NAMESPACE+r"))?)"
PATTERN = re.compile(r'''\b(?:import\s+(?:type\s+)?('''+IMPORT_CLAUSE+r''')|export\s+(?:type\s+)?('''+NAMED+r'''|\*))\s+from\s*["'](\.{1,2}/[^"'\n]{1,220})["']''')


def eligible_row(path, row):
    return (eligible_path(path) and row.get("type")=="blob" and row.get("mode")=="100644"
            and type(row.get("size")) is int and 0<row["size"]<=MAX_LOCAL_SOURCE
            and type(row.get("sha")) is str and HEAD.fullmatch(row["sha"]))


def relative_references(path, raw, inventory):
    if not eligible_path(path):return []
    project=path.split("/",1)[0]+"/src/"
    found=[];seen=set()
    for m in PATTERN.finditer(raw.decode("utf-8")):
        specifier=m[3];base=posixpath.normpath(posixpath.join(posixpath.dirname(path),specifier))
        if not base.startswith(project) or "node_modules" in base.split("/"):continue
        # Never guess between same-stem source files or index alternatives.
        names=[base] if base.endswith(EXTENSIONS) else [base+ext for ext in EXTENSIONS]+[base+"/index"+ext for ext in EXTENSIONS]
        matches=[name for name in names if name in inventory]
        if len(matches)!=1:continue
        name=matches[0]
        if name==path or name in seen or not eligible_row(name,inventory[name]):continue
        found.append({"path":name,"specifier":specifier,"clause":(m[1] or m[2])[:500]});seen.add(name)
    return found


def reference_to(from_path, raw, to_path, inventory):
    return next((r for r in relative_references(from_path,raw,inventory) if r["path"]==to_path),None)


def local_excerpt(raw, ref):
    return source_preview(raw,ref["clause"]+" "+ref["specifier"],limit=MAX_LOCAL_EXCERPT)[:MAX_LOCAL_EXCERPT]
