"""Bounded, deterministic, read-only navigation for broad plan requirements.

Rank literal path tokens, follow relevant citations in pinned plan documents,
and read one hop of inventoried imports. All excerpts are untrusted evidence;
nothing here runs tests, imports code, or changes any source or permissions.
"""
import collections
import json
import math
import posixpath
import re
from urllib.parse import unquote

from . import plan_decomposition as v1
from .autonomous import MAX_SOURCE, eligible_path
from .discovery import valid_path
from .draft_publisher import blob_sha
from .local_context import EXTENSIONS, IMPORT_CLAUSE, NAMED, relative_references
from .prepared import require
from .work_navigation import HEAD, MAX_CONTRACT_TEST, related_tests, source_bytes, test_imports_source

MAX_SOURCES = 6
MAX_SEEDS = 4
MAX_TESTS = 2
MAX_CONFIGS = 1
MAX_CALLER_READS = 2
MAX_EXCERPT = 3800
MAX_DOC_EXCERPT = 4200
STOP = frozenset("the and with from for this that user should issue plan review source file implement existing feature support need "
                 "one real next action simple free owned reuse automatically automatic current add make use new visual "
                 "only into across using working plus without all each".split())
ROLE_NAMES = {"service", "decide", "decision", "survey", "wizard", "builder", "build", "state", "reducer",
              "draft", "apply", "answers", "preview", "route", "page", "controller"}
# These are broad framework buckets, not relevant domain anchors.
GENERIC = {"src","lib","api","modules","components","common","shared","utils","helpers","routes",
           "store","admin","backend","storefront","vendor","panel","main","index","type","types","route"}
LINK = re.compile(r"^\s*[-*]\s+\*\*([A-Z]{1,3}[0-9]{1,4})\*\*.*\(https://github\.com/"
                  +re.escape(v1.REPO)+r"/blob/[a-f0-9]{40}/(.+)\)\s*$")
ALIAS = re.compile(r'''\b(?:import\s+(?:type\s+)?('''+IMPORT_CLAUSE+r''')|export\s+(?:type\s+)?('''+NAMED+r'''|\*))\s+from\s*["'](@/[^"'\n]{1,220})["']''')


def tokens(text):
    text=re.sub(r"([A-Z]+)([A-Z][a-z])",r"\1 \2",text)
    text=re.sub(r"([a-z0-9])([A-Z])",r"\1 \2",text)
    words=set(re.findall(r"[a-z][a-z0-9]{2,}",text.lower()))
    # Small, transparent normalization rather than substring matching.
    result=set()
    for word in words:
        if word in STOP or word in GENERIC:continue
        if word.endswith("ies") and len(word)>5:word=word[:-3]+"y"
        elif word.endswith("s") and len(word)>4 and not word.endswith("ss"):word=word[:-1]
        if word.startswith("recommend"):word="recommend"
        if word in ("creation","creating","created"):word="create"
        if word=="rebuild":result.add("build")
        result.add(word)
    return result


def eligible_row(path,row):
    return (eligible_path(path) and not set(path.split("/"))&{"__tests__","tests","test","node_modules"}
            and row.get("type")=="blob" and row.get("mode")=="100644"
            and type(row.get("size")) is int and 0<row["size"]<=MAX_SOURCE
            and type(row.get("sha")) is str and HEAD.fullmatch(row["sha"]))


def reference_labels(line):
    result=set()
    for group in re.findall(r"\[([A-Z][A-Z0-9,–—\- ]+)\]",line):
        for part in group.split(","):
            part=part.strip()
            m=re.fullmatch(r"([A-Z]{1,3})([0-9]{1,4})[–—-]\1([0-9]{1,4})",part)
            if m and 0<=int(m[3])-int(m[2])<=12:
                result.update(m[1]+str(n).zfill(len(m[2])) for n in range(int(m[2]),int(m[3])+1))
            elif re.fullmatch(r"[A-Z]{1,3}[0-9]{1,4}",part):result.add(part)
    return result


def guidance_hints(documents,query,inventory):
    """Historical links are path hints only, resolved against the *current* tree."""
    hints={}
    for doc_path,content in documents.items():
        links={}
        for line in content.splitlines():
            m=LINK.fullmatch(line)
            if not m:continue
            path=unquote(m[2])
            if path in inventory and eligible_row(path,inventory[path]):
                # Ambiguous IDs are untrusted and cannot boost unrelated paths.
                links.setdefault(m[1],set()).add(path)
        for line in content.splitlines():
            refs=reference_labels(line);matches=tokens(line)&query
            if not refs or len(matches)<2:continue
            for label in refs:
                paths=links.get(label,set())
                if len(paths)!=1:continue
                path=next(iter(paths))
                hint={"document":doc_path,"reference":label,"matched_terms":sorted(matches)}
                if path not in hints or len(matches)>len(hints[path]["matched_terms"]):hints[path]=hint
    return hints


def lane(path):
    if "/api/" in path:return "api"
    if path.endswith((".tsx",".jsx")):return "ui"
    return "core"


def ranking(inventory,requirement,hints):
    query=tokens(requirement.splitlines()[0])
    rows={p:r for p,r in inventory.items() if eligible_row(p,r)}
    paths={p:tokens(p) for p in rows}
    frequency=collections.Counter(w for ws in paths.values() for w in ws if w in query)
    weights={w:max(1,min(10,round(math.log2((len(rows)+1)/(frequency[w]+1))))) for w in query}
    ranked=[]
    for path,row in rows.items():
        words=paths[path];matches=query&words
        hinted=path in hints
        if not matches and not hinted:continue
        name=posixpath.basename(path).rsplit(".",1)[0]
        local=tokens(name)&query
        # Require stronger overlap before rewarding a generic role name.
        role=bool(tokens(name)&ROLE_NAMES or name.lower() in ROLE_NAMES)
        score=sum(weights[w] for w in matches)*3+sum(weights[w] for w in local)*2
        score+=min(24,6*len(hints[path]["matched_terms"])) if hinted else 0
        score+=30 if len(matches)>=2 and role and lane(path)=="core" and "/models/" not in path else 0
        score+=12 if len(matches)>=2 and name.lower() in {"service","decide","decision","reducer","state","controller"} else 0
        score+=18 if matches and role and lane(path)=="ui" else 0
        score-=24 if "/models/" in path and "model" not in query else 0
        score+=4 if len(matches)>=2 and lane(path)=="core" and ("/modules/" in path or "/lib/" in path) else 0
        if score<=0:continue
        ranked.append({"path":path,"score":score,"terms":sorted(matches),"lane":lane(path),
                       "guide":hints.get(path),"role_hint":role})
    return sorted(ranked,key=lambda r:(-r["score"],-len(r["terms"]),r["path"]))


def seeds(ranked):
    if not ranked:return []
    # Avoid filling all slots with near-identical JSX components or generic
    # name matches. Distinct implementation, interaction and API lanes are
    # eligible only when close enough to the strongest path or plan citation.
    best=ranked[0]["score"];selected=[]
    for kind in ("core","ui","api"):
        row=next((r for r in ranked if r["lane"]==kind and
                  (len(r["terms"])>=2 or r["guide"]) and (r["score"]*2>=best or len(r["terms"])>=3)),None)
        if row:selected.append(row)
    while len(selected)<MAX_SEEDS:
        remaining=[r for r in ranked if r not in selected]
        if not remaining:break
        covered={term for r in selected for term in r["terms"]}
        # Prefer independent concepts and an implementation module to a mirror
        # of the same scorer or another same-lane display component.
        chosen=max(remaining,key=lambda r:(r["score"]+22*len(set(r["terms"])-covered)
                    + (20 if r["lane"]=="core" and r["role_hint"] else 0)
                    - (25 if any(posixpath.basename(x["path"])==posixpath.basename(r["path"]) for x in selected) else 0),
                    -ranked.index(r)))
        selected.append(chosen)
    return selected


def excerpt(raw,query,limit):
    """Prioritize matching windows within the budget; preserve exact lines."""
    content=raw.decode("utf-8")
    if len(content)<=limit:return content
    lines=content.splitlines(keepends=True)
    selected=set();budget=0
    # A short header is useful, but must not crowd out the actual matching code.
    for i,line in enumerate(lines[:12]):
        if budget+len(line)+40>min(750,limit//4):break
        selected.add(i);budget+=len(line)+40
    hits=[]
    for i,line in enumerate(lines):
        score=len(tokens(line)&query)*4+int(bool(re.match(r"^\s*(?:export|async)\b",line)))
        if score:hits.append((score,i))
    # Budget pessimistically includes a discontinuity marker per line.
    for _,i in sorted(hits,key=lambda x:(-x[0],x[1])):
        for j in sorted(range(max(0,i-2),min(len(lines),i+5)),key=lambda j:(abs(j-i),j)):
            if j in selected:continue
            cost=len(lines[j])+40
            if budget+cost<=limit:selected.add(j);budget+=cost
    out=[];last=-1
    for i in sorted(selected):
        if i!=last+1:out.append(f"\n... line {i+1} ...\n")
        out.append(lines[i]);last=i
    return "".join(out)


def linked_documents(ctx,path,doc):
    linked={};contents={}
    for link in re.findall(r"\]\(([^()\s]+\.md)\)",doc[:7500]):
        target=posixpath.normpath(posixpath.join(posixpath.dirname(path),link))
        if (link.startswith(("/", ".")) or ":" in link or "\\" in link or not valid_path(link)
                or not valid_path(target) or target==path or target in linked or target not in ctx.inventory):continue
        row=ctx.inventory[target]
        if row.get("type")!="blob" or not 0<row.get("size",0)<=v1.MAX_DOC or row.get("mode")!="100644":continue
        sha,content=v1.document(ctx,target)
        linked[target]=sha;contents[target]=content
        if len(linked)==v1.MAX_LINKS:break
    return linked,contents


def pinned_alias_config(ctx,project,configs):
    """Only the directly declared @/* -> ./src/* case, not guessed aliases."""
    path=project+"/tsconfig.json"
    if path in configs:return configs[path]["supported"]
    if len(configs)>=MAX_CONFIGS:return False
    row=ctx.inventory.get(path,{})
    if (row.get("type")!="blob" or row.get("mode")!="100644" or type(row.get("size")) is not int
            or not 0<row["size"]<=16000 or not HEAD.fullmatch(row.get("sha",""))):return False
    ctx.guard.check();raw=ctx.source.blob(row["sha"])
    require(len(raw)==row["size"] and blob_sha(raw)==row["sha"],"alias config blob binding")
    supported=False
    try:
        data=json.loads(raw.decode("utf-8"));opts=data.get("compilerOptions",{})
        supported=("extends" not in data and opts.get("baseUrl",".") in (".","./")
                   and opts.get("paths",{}).get("@/*")==["./src/*"])
    except (ValueError,KeyError,TypeError,AttributeError):pass
    configs[path]={"blob":row["sha"],"supported":bool(supported)}
    return supported


def references(ctx,path,raw,configs):
    found=relative_references(path,raw,ctx.inventory)
    seen={x["path"] for x in found}
    matches=list(ALIAS.finditer(raw.decode("utf-8")))
    project=path.split("/",1)[0]
    if not matches or not pinned_alias_config(ctx,project,configs):return found
    for m in matches:
        name=m[3];base=posixpath.normpath(project+"/src/"+name[2:])
        if not base.startswith(project+"/src/") or "node_modules" in base.split("/"):continue
        options=[base] if base.endswith(EXTENSIONS) else [base+x for x in EXTENSIONS]+[base+"/index"+x for x in EXTENSIONS]
        present=[p for p in options if p in ctx.inventory]
        if len(present)!=1 or present[0] in seen or present[0]==path:continue
        p=present[0]
        if not eligible_row(p,ctx.inventory[p]):continue
        found.append({"path":p,"specifier":name,"clause":(m[1] or m[2])[:500],
                      "alias_config":project+"/tsconfig.json"});seen.add(p)
    return found


def test_candidates(inventory,path):
    # Existing conventions include PascalCase source and kebab-case tests.
    # Compare normalized complete stems only in literal sibling test folders;
    # no substring search, guessed imports, or expansion outside that folder.
    exact=related_tests(inventory,path)
    folder,name=posixpath.split(path)
    stem=re.sub(r"[^a-z0-9]","",posixpath.splitext(name)[0].lower())
    result=list(exact)
    for p,row in sorted(inventory.items()):
        if p in exact or posixpath.dirname(p) not in (folder,folder+"/__tests__",folder+"/tests"):continue
        m=re.fullmatch(r"(.+?)(?:\.unit)?\.(?:test|spec)\.(?:ts|tsx|js|jsx)",posixpath.basename(p))
        if not m or re.sub(r"[^a-z0-9]","",m[1].lower())!=stem:continue
        if (row.get("type")=="blob" and row.get("mode")=="100644" and type(row.get("size")) is int
                and 0<row["size"]<=MAX_CONTRACT_TEST and HEAD.fullmatch(row.get("sha",""))):result.append(p)
    return result


def test_order(sources,origins):
    # Prefer one orchestration/UI test and one core test rather than taking
    # the first two core-module tests. Exact matches still remain bounded.
    return sorted(sources,key=lambda p:(0 if origins[p]["kind"]=="static_caller" else
                  1 if lane(p)=="core" else 2,p if origins[p]["kind"]=="static_caller" else list(sources).index(p)))


def gather(ctx,signal,requirement):
    path=signal["evidence"]["path"];sha,doc=v1.document(ctx,path)
    query=tokens(requirement.splitlines()[0])
    linked,contents=linked_documents(ctx,path,doc)
    hints=guidance_hints({path:doc,**contents},query,ctx.inventory)
    ranked=ranking(ctx.inventory,requirement,hints);by_path={r["path"]:r for r in ranked}
    selection=seeds(ranked);sources={};raws={};origins={};configs={};edges=[]
    def add(p,origin):
        row=ctx.inventory[p];ctx.guard.check()
        raw=source_bytes(ctx.source,row,getattr(ctx,"source_cache",None))
        require(len(raw)==row["size"],"navigation source size")
        sources[p]={"blob":row["sha"],"excerpt":excerpt(raw,query,MAX_EXCERPT)}
        raws[p]=raw;origins[p]=origin
    for row in selection:add(row["path"],{"kind":"ranked_seed","rank":row})
    related=[]
    for p,raw in raws.copy().items():
        for ref in references(ctx,p,raw,configs):
            target=ref["path"]
            if target in sources:
                if len(edges)<12:edges.append({"from":p,**ref})
                continue
            row=by_path.get(target,{})
            score=row.get("score",0)+6*len(tokens(ref["clause"])&query)
            # Do not consume evidence slots with generic imports unrelated to
            # the requirement; a pinned relationship is relevant but not proof.
            if score>0:related.append((score,p,ref))
    caller_reads=[]
    # A caller can supply the missing orchestration that a displayed leaf
    # component cannot establish. Inspect at most two ranked files in the
    # same directory as inspected UI seeds, and keep only an exact static
    # edge to an inspected source. No recursive graph or repository scan.
    ui_seeds=[p for p in raws if lane(p)=="ui"]
    screened=[r for r in ranked if lane(r["path"])=="ui" and r["path"] not in sources
              and any(posixpath.dirname(r["path"])==posixpath.dirname(p) for p in ui_seeds)]
    screened.sort(key=lambda r:(not r["role_hint"],-r["score"],r["path"]))
    for r in screened[:MAX_CALLER_READS]:
        if len(sources)>=MAX_SOURCES-1:break
        p=r["path"];row=ctx.inventory[p];ctx.guard.check()
        raw=source_bytes(ctx.source,row,getattr(ctx,"source_cache",None))
        require(len(raw)==row["size"],"navigation caller size")
        matches=[ref for ref in references(ctx,p,raw,configs) if ref["path"] in sources]
        caller_reads.append({"path":p,"blob":row["sha"],"matched":bool(matches)})
        if matches:
            edge={"from":p,**matches[0]}
            add(p,{"kind":"static_caller","edge":edge})
            if len(edges)<12:edges.append(edge)
            for ref in references(ctx,p,raw,configs):
                if ref["path"] not in sources:
                    score=by_path.get(ref["path"],{}).get("score",0)+6*len(tokens(ref["clause"])&query)
                    if score>0:related.append((score,p,ref))
            break
    for _,p,ref in sorted(related,key=lambda x:(-x[0],x[1],x[2]["path"])):
        target=ref["path"]
        if target in sources:continue
        if len(sources)>=MAX_SOURCES:break
        edge={"from":p,**ref};add(target,{"kind":"static_import","edge":edge})
        if len(edges)<12:edges.append(edge)
    for row in ranked:
        if len(sources)>=MAX_SOURCES:break
        if row["path"] not in sources:add(row["path"],{"kind":"ranked_fill","rank":row})
    tests={}
    for p in test_order(sources,origins):
        if len(tests)>=MAX_TESTS:break
        # One same-stem test per source; at most two reads. Existing test text
        # is evidence, never an execution receipt or selectable code path.
        candidates=test_candidates(ctx.inventory,p)
        if not candidates:continue
        target=candidates[0]
        if target in tests:continue
        ctx.guard.check();row=ctx.inventory[target];raw=ctx.source.blob(row["sha"])
        require(len(raw)==row["size"] and blob_sha(raw)==row["sha"],"navigation test blob")
        tests[target]={"blob":row["sha"],"source":p,"literal_import_match":test_imports_source(target,raw,p),
                       "excerpt":excerpt(raw,query,2000)}
    return {"repository":v1.REPO,"base_commit":ctx.head,"parent_request":signal["request"],
            "plan_path":path,"plan_blob":sha,"item_sha256":signal["evidence"]["item_sha256"],
            "requirement":requirement,"plan_introduction":doc[:4200],
            "linked_guidance":{p:{"blob":linked[p],"excerpt":excerpt(content.encode(),query,MAX_DOC_EXCERPT)}
                               for p,content in contents.items()},
            "source_evidence":sources,"navigation":{"origins":origins,"edges":edges,"alias_configs":configs,
                "related_test_evidence":tests,"caller_reads":caller_reads,"limits":{"sources":MAX_SOURCES,"seeds":MAX_SEEDS,"tests":MAX_TESTS,
                "configs":MAX_CONFIGS,"caller_reads":MAX_CALLER_READS},"coverage":"bounded path/document ranking and one static import hop; no execution or whole-repository absence proof"}}
