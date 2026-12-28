"""Deterministic, conservative replay of pinned repository-authored assertions.

No test-file evaluation, Jest configuration, arbitrary expressions, model
inference, generated test expectations, repair admission or parent settlement.
The lexical grammar deliberately supports only literal direct-call examples.
"""
import json
import math
import posixpath
import re
from dataclasses import dataclass

from .prepared import require
from .scheduler import digest, encode
from .work_navigation import related_tests, MAX_CONTRACT_TEST
from .draft_publisher import blob_sha

DIRECTORY="repository-behavior-replay-v1"
MAX_CASES=8
MAX_BYTES=12000
MAX_FILES=2
SAFE=re.compile(r"[A-Za-z][A-Za-z0-9_]{0,100}\Z")
BLOCKED={"__proto__","constructor","prototype"}
HOOKS={"jest","vi","beforeEach","afterEach","beforeAll","afterAll","mock","spyOn"}
TOKEN=re.compile(r"[A-Za-z_$][A-Za-z0-9_$]*|[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?|=>|[^\s]")


@dataclass(frozen=True)
class Token:
    text: str
    line: int
    pos: int
    end: int


def lex(source):
    """Skip comments and strings as atomic tokens, reject ambiguous templates/slashes."""
    out=[];i=0;line=1
    while i<len(source):
        c=source[i];start=i;start_line=line
        if c.isspace():
            line+=int(c=="\n");i+=1;continue
        if source.startswith("//",i):
            j=source.find("\n",i);i=len(source) if j<0 else j;continue
        if source.startswith("/*",i):
            j=source.find("*/",i+2);require(j>=0,"unterminated test comment")
            i=j+2;line+=source[start:i].count("\n");continue
        if c in ("'",'"'):
            i+=1
            while i<len(source) and source[i]!=c:
                require(source[i] not in "\r\n","multiline test string unsupported")
                if source[i]=="\\":i+=1
                i+=1
            require(i<len(source),"unterminated test string");i+=1
        elif c=="`":raise ValueError("template-bearing test source unsupported")
        elif c=="/":
            # Slash is accepted only in a clear regex-literal position.
            require(out and out[-1].text in ("(","=",",",":","!"),"ambiguous test slash")
            i+=1;group=False
            while i<len(source):
                x=source[i];require(x not in "\r\n","unterminated test regex")
                if x=="\\":i+=2;continue
                if x=="[":group=True
                if x=="]":group=False
                if x=="/" and not group:break
                i+=1
            require(i<len(source),"unterminated test regex");i+=1
            while i<len(source) and source[i].isalpha():i+=1
        else:
            m=TOKEN.match(source,i);require(m is not None,"test token");i=m.end()
        out.append(Token(source[start:i],start_line,start,i))
        require(len(out)<=10000,"test token bound")
    return out


def text_value(raw):
    if raw.startswith('"'):
        val=json.loads(raw)
        require(type(val) is str,"literal test string")
        val.encode("utf-8")
        return val
    require(raw.startswith("'") and raw.endswith("'") and "\\" not in raw[1:-1],"unsupported JS string literal")
    return raw[1:-1]


class Cursor:
    def __init__(self,tokens):
        self.t=tokens;self.i=0
    def peek(self):return self.t[self.i].text if self.i<len(self.t) else ""
    def take(self,word=None):
        require(self.i<len(self.t),"incomplete literal test")
        raw=self.t[self.i].text;self.i+=1
        require(word is None or raw==word,"unsupported literal test syntax")
        return raw
    def literal(self,depth=0):
        require(depth<=8,"literal depth")
        raw=self.take()
        if raw.startswith(('"',"'")):return text_value(raw)
        if raw in ("true","false","null"):return {"true":True,"false":False,"null":None}[raw]
        if raw in ("[","{"):
            obj=raw=="{";end="}" if obj else "]";out={} if obj else []
            while self.peek()!=end:
                require(len(out)<40,"literal members")
                if obj:
                    key=self.take()
                    if key.startswith(('"',"'")):key=text_value(key)
                    require(re.fullmatch(r"[A-Za-z_$][A-Za-z0-9_$]*",key) and key not in BLOCKED and key not in out,"literal object key")
                    self.take(":");out[key]=self.literal(depth+1)
                else:out.append(self.literal(depth+1))
                if self.peek()==end:break
                self.take(",")
            self.take(end);return out
        if raw=="-":raw+=self.take()
        require(re.fullmatch(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?",raw),"literal test number")
        val=json.loads(raw)
        require(not (raw.startswith("-") and val==0),"negative zero unsupported")
        require(math.isfinite(val) and abs(val)<=2**53-1,"bounded literal number")
        return val
    def arguments(self):
        self.take("(");args=[]
        while self.peek()!=")":
            require(len(args)<8,"literal argument count")
            args.append(self.literal())
            if self.peek()==")":break
            self.take(",")
        self.take(")");return args


def pairs(tokens):
    out={};stack=[]
    for i,t in enumerate(tokens):
        if t.text in ("(","[","{"):stack.append((i,t.text))
        elif t.text in (")","]","}"):
            require(stack and {"(":")","[":"]","{":"}"}[stack[-1][1]]==t.text,"unbalanced test source")
            j,_=stack.pop();out[j]=i
    require(not stack,"unbalanced test source");return out


def imports(tokens,test_path,entry,matching):
    """Only named, direct relative imports of the exact source module."""
    result={}
    for i,t in enumerate(tokens):
        if t.text!="import" or i+1>=len(tokens) or tokens[i+1].text!="{":continue
        close=matching[i+1]
        if close+2>=len(tokens) or tokens[close+1].text!="from":continue
        label=tokens[close+2].text
        if not label.startswith(('"',"'")):continue
        label=text_value(label)
        if not label.startswith(("./","../")):continue
        target=posixpath.normpath(posixpath.join(posixpath.dirname(test_path),label))
        if target not in (entry,posixpath.splitext(entry)[0]):continue
        cur=Cursor(tokens[i+2:close])
        while cur.peek():
            name=cur.take()
            if name=="type":
                cur.take()
                if cur.peek()=="as":cur.take();cur.take()
            else:
                alias=name
                if cur.peek()=="as":cur.take();alias=cur.take()
                require(SAFE.fullmatch(name) and SAFE.fullmatch(alias) and name not in BLOCKED and alias not in result,"direct named test import")
                result[alias]=name
            if cur.peek():cur.take(",")
    return result


def test_body(tokens,names):
    """All statements must be direct literal exact assertions; never run test code."""
    cur=Cursor(tokens);cases=[]
    while cur.peek():
        if cur.peek()==";":cur.take();continue
        start=cur.t[cur.i].line
        cur.take("expect");cur.take("(");name=cur.take()
        require(name in names,"assertion does not call pinned export directly")
        args=cur.arguments();projection=[]
        while cur.peek()==".":
            cur.take(".");key=cur.take()
            require(SAFE.fullmatch(key) and key not in BLOCKED and len(projection)<8,"literal projection")
            projection.append(key)
        cur.take(")");cur.take(".");matcher=cur.take()
        require(matcher in ("toBe","toEqual","toBeNull"),"unsupported test matcher")
        args_expected=cur.arguments()
        if matcher=="toBeNull":
            require(not args_expected,"toBeNull arity");expected=None
        else:
            require(len(args_expected)==1,"matcher arity");expected=args_expected[0]
            # Jest toBe is identity for objects; do not reinterpret it as deep equality.
            require(matcher!="toBe" or not isinstance(expected,(list,dict)),"nonprimitive toBe")
        check={"at":projection,"equals":expected} if projection else {"return":expected}
        cases.append((names[name],args,check,start))
        require(len(cases)<=MAX_CASES,"test body assertion bound")
    require(cases,"empty literal test body")
    return cases


def extract(test_path,raw,entry):
    """Extract whole recognized synchronous test bodies from root/describe blocks."""
    require(type(raw) is bytes and 0<len(raw)<=MAX_CONTRACT_TEST,"test source bound")
    tokens=lex(raw.decode("utf-8"));matching=pairs(tokens)
    # No globally mocked/setup-dependent suite. No template interpretation.
    require(not any(t.text in HOOKS for t in tokens),"mock/setup-bearing test source unsupported")
    names=imports(tokens,test_path,entry,matching)
    if not names:return []
    # Conservative shadowing check: only direct import bindings may be called.
    for i,t in enumerate(tokens[:-1]):
        if t.text in ("const","let","var","function","class") and tokens[i+1].text in names:
            return []
    found=[]
    def visit(low,high,depth=0):
        require(depth<=8,"test describe depth")
        i=low
        while i<high and len(found)<MAX_CASES:
            t=tokens[i]
            # Do not attribute conditionally registered tests to unconditional suites.
            if t.text in ("if","for","while","switch","try","return","throw"):return
            if (t.text in ("describe","it","test") and i+7<high
                    and (i==low or tokens[i-1].text in (";","}") or tokens[i-1].line<t.line)
                    and [x.text for x in tokens[i+3:i+8]]==[",","(",")","=>","{"]
                    and tokens[i+1].text=="(" and tokens[i+2].text.startswith(('"',"'"))
                    and matching.get(i+7,-1)+1==matching.get(i+1,-2)):
                end=matching[i+7];title=text_value(tokens[i+2].text)
                if t.text=="describe":visit(i+8,end,depth+1)
                else:
                    try:
                        rows=test_body(tokens[i+8:end],names)
                        if len(title)<=200:
                            for name,args,expected,line in rows:
                                found.append({"export":name,"args":args,"expected":expected,"line":line,"title":title})
                    except (ValueError,TypeError,OverflowError):pass
                i=matching[i+1]+1;continue
            if i in matching:i=matching[i]+1
            else:i+=1
    visit(0,len(tokens))
    return found[:MAX_CASES]


def wire(value):
    # Preserve input object insertion order (canonicalization is itself testable).
    return json.dumps(value,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()


def plan(entry,files):
    cases=[];provenance=[];seen=set()
    for row in files:
        try:found=extract(row["path"],row["source"].encode(),entry)
        except (ValueError,TypeError,OverflowError):continue
        for hit in found:
            key=wire([hit["export"],hit["args"]])
            if key in seen:continue # never inflate duplicate invocations
            cid="repo_"+str(len(cases)+1)
            case={"id":cid,"kind":"preserve",**{k:hit[k] for k in ("export","args","expected")}}
            if len(wire(case))>4096:continue
            cases.append(case);seen.add(key)
            provenance.append({"id":cid,"test_path":row["path"],"test_blob":row["blob"],"line":hit["line"],"title":hit["title"]})
            if len(cases)>=MAX_CASES:break
        if len(cases)>=MAX_CASES:break
    spec={"requirement":"Replay bounded literal assertions from pinned repository-authored tests only","cases":cases}
    require(len(wire(spec))<=MAX_BYTES,"repository replay plan size")
    return spec,provenance


def binding_for(snapshot,proposal,step,inventory):
    from . import proposal_qualification as q
    binding=q.binding_for(snapshot,proposal,step,inventory)
    stem=posixpath.splitext(binding["path"])[0]
    alternatives={stem+ext for ext in (".ts",".tsx",".js",".jsx")} | {stem+"/index"+ext for ext in (".ts",".tsx",".js",".jsx")}
    require({p for p in alternatives if p in inventory}=={binding["path"]},"ambiguous test import target")
    tests=related_tests(inventory,binding["path"])[:MAX_FILES]
    require(tests,"no exact related unit test file")
    return {**binding,"verification_only":True,"repository_replay":True,
            "test_files":[{"path":p,"blob":inventory[p]["sha"],"size":inventory[p]["size"]} for p in tests]}


def choose(ctx,rows,result_root):
    from . import proposal_qualification as q, plan_decomposition_v3 as v3
    fallback=None
    for request,row in sorted(rows.items()):
        parent=result_root(request)
        if not (parent/v3.DIRECTORY/"proposal.json").is_file():continue
        try:snapshot,proposal=q.bound_proposal(row,parent,ctx.head,ctx.inventory,planner=v3)
        except (RuntimeError,ValueError,KeyError,TypeError,IndexError,OSError):continue
        for step in proposal["steps"]:
            try:
                binding=binding_for(snapshot,proposal,step,ctx.inventory)
                _,old=q.route_binding(snapshot,proposal,step,ctx.inventory,parent)
                if old.exists() and any(old.iterdir()) and not (old/"summary.json").is_file():continue
                if (old/"summary.json").is_file():
                    from .fedora import load
                    if load(old/"summary.json").get("state") in ("proposal_behavior_checks_passed","proposal_qualified"):continue
                directory=parent/v3.DIRECTORY/DIRECTORY/binding["proposal_id"]
                if not (directory/"summary.json").exists():
                    choice=row,parent,binding,directory
                    if old.parent.name==q.GRAPH_PROPERTY_DIRECTORY and (old/"summary.json").is_file():return choice
                    if fallback is None:fallback=choice
            except (RuntimeError,ValueError,KeyError,TypeError,IndexError,OSError):continue
    return fallback
