"""Conservative zero-inference screening for the callable-only BF harness.

Only complete primitive-literal export modules are excluded. All other
syntax, including ambiguous or unsupported constructs, remains eligible.
Lexical callable/branch hints rank candidates; they are not defect evidence.
"""
import re

SCREEN_BATCH = 4
SCREEN_VERSION = "literal-callable-v1"
# Ignore comments and literal contents for scoring. Unrecognized syntax remains
# tokenized as punctuation; this is deliberately not a TypeScript parser.
TOKEN = re.compile(r'''(?P<space>\s+)|(?P<comment>//[^\n]*|/\*[\s\S]*?\*/)|(?P<string>"(?:\\[\s\S]|[^"\\\r\n])*"|'(?:\\[\s\S]|[^'\\\r\n])*'|`(?:\\[\s\S]|[^`\\])*`)|(?P<number>\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)|(?P<word>[A-Za-z_$][\w$]*)|(?P<punct>=>|\?\?|&&|\|\||[^\s])''')


def tokens(raw):
    return [(m.lastgroup,m.group()) for m in TOKEN.finditer(raw.decode("utf-8")) if m.lastgroup not in ("space","comment")]


def primitive(token):
    kind,value=token
    # Even escaped template interpolation is conservatively left unknown.
    return ((kind=="string" and not (value.startswith("`") and "${" in value))
        or kind=="number" or kind=="word" and value in ("true","false","null"))


def literal_only(ts):
    # Entire token stream must be one or more `export const NAME = literal`
    # declarations (optionally concatenated primitives). No inferred syntax,
    # computed expressions, imports, types, callable exports or side effects.
    i=0;count=0
    while i<len(ts):
        if (i+4>=len(ts) or ts[i:i+2]!=[("word","export"),("word","const")]
                or ts[i+2][0]!="word" or ts[i+3][1]!="=" or not primitive(ts[i+4])):return False
        i+=5;count+=1
        while i<len(ts) and ts[i][1]=="+":
            if i+1>=len(ts) or not primitive(ts[i+1]):return False
            i+=2
        if i<len(ts) and ts[i][1]==";":i+=1
    return count>0


def screen_source(raw):
    ts=tokens(raw)
    code=[v if k in ("word","punct") else "<literal>" for k,v in ts]
    joined=" ".join(code)
    direct=len(re.findall(r"\bexport\s+(?:default\s+)?(?:async\s+)?function\b",joined))
    # An exported variable initialized with an arrow/function expression is a
    # hint, not a validated callable. Avoid hard exclusions for other syntax.
    for m in re.finditer(r"\bexport\s+(?:const|let|var)\s+[A-Za-z_$][\w$]*\s*=\s*([^;]{0,800})",joined):
        if re.search(r"=>|\bfunction\b",m[1]):direct+=1
    branches=min(12,sum(v in ("if","switch","case","catch","throw","?","??","&&","||") for v in code))
    # Request objects and hook-dependent behavior often need capabilities the
    # current JSON fixture harness lacks. This is a ranking penalty only.
    complex_hint=min(8,sum(v in ("req","res","request","response","useState","useEffect","useContext","resolve") for v in code))
    return {"classification":"literal_only" if literal_only(ts) else "callable_hint" if direct else "unknown",
            "callable_hints":min(8,direct),"branch_hints":branches,"fixture_complexity_hints":complex_hint}


def priority(row):
    return (row["classification"]!="callable_hint",row["fixture_complexity_hints"],-row["branch_hints"],-row["callable_hints"])
