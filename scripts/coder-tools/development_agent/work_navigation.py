"""Scope-preserving source navigation and autonomous audit identities.

Findings are evidence, not commands or authorization. A source audit may only
create an owner queue item after a frozen baseline and test review pass.
"""
import posixpath
import re

from .autonomous import ranked_paths, MAX_SOURCE, eligible_path
from .discovery import finding
from .draft_publisher import REPO, blob_sha
from .prepared import require
from .scheduler import digest, encode

HEAD = re.compile(r"[0-9a-f]{40}")
# Do not infer authority from a cross-repository issue. Its actual scope must
# be registered separately through the existing owner policy.
CROSS = re.compile(r"^\s*\[([^\]]+)\]|work belongs in the ([\w.-]+) repo", re.I | re.M)
OWNER = re.compile(r"settings\s*[→>-]+\s*(?:general|actions)|"
                   r"operator work, not engineering work|"
                   r"qualified reviewer has signed off|"
                   r"enable issues on|enable github actions", re.I)
SENSITIVE_ISSUE = re.compile(r"(?i)(stripe connect.*(?:disburse|payout)|"
                             r"(?:disburse|payout).*stripe connect|"
                             r"reviewed by a lawyer)")
AUDIT_PREFIX = "Investigate reproducible defects in pinned source "
MAX_CONTRACT_TEST = 24000
CONTRACT_LIMIT = 2
CONTRACT_EXCERPT = 4000


def related_tests(inventory, path):
    """Bounded, exact-name lookup; neither a glob nor write authorization."""
    if not eligible_path(path):return []
    directory, filename=posixpath.split(path)
    stem, extension=posixpath.splitext(filename)
    rows=[]
    for folder in (directory, directory+"/__tests__", directory+"/tests"):
        for suffix in (".test", ".spec", ".unit.test", ".unit.spec"):
            for ext in (extension, *[x for x in (".ts", ".tsx", ".js", ".jsx") if x!=extension]):
                name=folder+"/"+stem+suffix+ext
                row=inventory.get(name,{})
                if (row.get("type")=="blob" and row.get("mode")=="100644"
                        and type(row.get("size")) is int and 0<row["size"]<=MAX_CONTRACT_TEST
                        and type(row.get("sha")) is str and HEAD.fullmatch(row["sha"])):
                    rows.append(name)
    return rows


def test_imports_source(test_path, raw, source_path):
    """Check a literal import reference, not the correctness of the test."""
    source_stem=posixpath.splitext(source_path)[0]
    for name in re.findall(r'''(?:\bfrom\s*|\b(?:require|import)\s*\(\s*)["']([^"'\n]+)["']''',raw.decode("utf-8")):
        if name.startswith("./") or name.startswith("../"):
            resolved=posixpath.normpath(posixpath.join(posixpath.dirname(test_path),name))
        elif name.startswith("@/") and "/src/" in test_path:
            resolved=posixpath.normpath(test_path.split("/src/",1)[0]+"/src/"+name[2:])
        else:continue
        if resolved in (source_path,source_stem) or (source_stem.endswith("/index") and resolved==source_stem[:-6]):
            return True
    return False


def issue_triage(requirement):
    title=requirement.splitlines()[0]
    # These are deferral categories, NOT authorization to edit other repos,
    # enable Actions, change legal text, or touch money movement.
    if OWNER.search(requirement) or SENSITIVE_ISSUE.search(title):
        return "owner_decision_required"
    m=CROSS.search(requirement)
    if m and (m.group(1) or m.group(2)).lower() in ("blackout","blackstar","blackmask","ibis","forge"):
        return "outside_approved_repository"
    return None


def audit_signal(path, sha):
    require(eligible_path(path) and type(sha) is str and HEAD.fullmatch(sha), "audit source identity")
    return finding(REPO,"source-audit",[path,sha],
            AUDIT_PREFIX+REPO+"/"+path+" (blob "+sha+").","low",{"path":path,"blob":sha})


def parse_audit(instruction, inventory):
    m=re.fullmatch(re.escape(AUDIT_PREFIX+REPO+"/")+r"(.+) \(blob ([0-9a-f]{40})\)\.",instruction)
    require(m is not None,"audit instruction")
    path,sha=m.groups()
    require(path in inventory and inventory[path]["sha"]==sha,"audit source superseded")
    return audit_signal(path,sha)


def audit_requirement(signal):
    return ("Independently inspect the pinned source for a concrete, demonstrable correctness defect. "
            "Use its documented or directly implied functional contract and actual observed behavior; "
            "do not invent feature requirements, change public contracts, refactor, or alter security, "
            "payments, identity, authorization or production configuration. If no such defect can be "
            "reproduced under available tests, stop without creating a task. Source: "+signal["evidence"]["path"])


def source_preview(raw, requirement, limit=8500):
    text=raw.decode("utf-8")
    if len(text)<=limit:return text
    lines=text.splitlines(keepends=True)
    words={w for w in re.findall(r"[a-zA-Z][a-zA-Z0-9]{3,}",requirement.lower())
           if w not in {"with","this","that","source","current","requirement","actual","behavior","should","implement"}}
    # Heading/imports plus relevant nearby code and export definitions.
    hits=[]
    for i,line in enumerate(lines):
        score=sum(1 for w in words if w in line.lower())
        if re.match(r"^\s*export\b",line):score+=2
        if score:hits.append((score,i))
    selected=set(range(min(35,len(lines))))
    for _,i in sorted(hits,key=lambda x:(-x[0],x[1]))[:18]:
        selected.update(range(max(i-4,0),min(i+9,len(lines))))
    out=[];size=0;last=-2
    for i in sorted(selected):
        if i!=last+1:
            marker=f"\n... line {i+1} ...\n";out.append(marker);size+=len(marker)
        line=lines[i]
        if size+len(line)>limit:break
        out.append(line);size+=len(line);last=i
    return "".join(out)


def source_bytes(source, row, cache=None):
    # GitHub blob identity is checked every time; cache is memory-only per run.
    sha=row["sha"]
    if cache is not None and sha in cache:raw=cache[sha]
    else:
        raw=source.blob(sha)
        require(blob_sha(raw)==sha and 0<len(raw)<=MAX_SOURCE,"source binding")
        raw.decode("utf-8")
        if cache is not None:
            # Limit total memory, not disk, and never discard evidence files.
            if len(cache)<48:cache[sha]=raw
    require(blob_sha(raw)==sha and 0<len(raw)<=MAX_SOURCE,"cached source binding")
    return raw


def inspection_paths(reply, available):
    require(type(reply) is dict and set(reply)=={"paths","reason"}
            and type(reply["paths"]) is list and len(reply["paths"])<=4
            and all(type(p) is str and p in available for p in reply["paths"])
            and len(set(reply["paths"]))==len(reply["paths"])
            and type(reply["reason"]) is str and 0<len(reply["reason"])<=1000,"read-only navigation response")
    return reply["paths"]


def audit_candidates(inventory, known_requests, state, head):
    # Stable, rotating coverage without an issue-specific recipe.
    # Prefer modules with existing contract evidence, then bounded non-JSX
    # modules. Access to tests is evidence only, not a new edit scope.
    rows=[]
    for path,row in inventory.items():
        if (not eligible_path(path) or not isinstance(row.get("size"),int)
                or not 0<row["size"]<=MAX_SOURCE):
            continue
        signal=audit_signal(path,row["sha"])
        request=signal["request"]
        if request in known_requests or (state/(request+"-"+head+"-bf1")/"summary.json").exists():
            continue
        if re.search(r"/(?:utils?|helpers?|lib)/",path):priority=0
        elif "/hooks/" in path:priority=1
        elif "/components/" in path:priority=2
        else:priority=3
        if re.search(r"/(?:index|types|constants)\.[jt]sx?$",path):priority+=4
        # Resume a pre-admission plan before selecting a fresh audit.
        pending=(state/(request+"-"+head+"-bf1")/"plan.json").is_file()
        rows.append((not pending,not bool(related_tests(inventory,path)),
                     not (path.endswith((".ts",".js")) and 600<=row["size"]<=16000),
                     priority,digest(encode([head,path]).encode()),signal))
    return [r[-1] for r in sorted(rows,key=lambda r:r[:-1])]
