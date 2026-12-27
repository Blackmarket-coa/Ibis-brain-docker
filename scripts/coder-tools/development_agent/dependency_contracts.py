"""Bounded read-only npm declaration evidence from an exact local image.

The selected source and repository package manifest are immutable Git blobs.
Only exact direct dependency versions are eligible. Installed declarations are
context, not runtime code or proof that an input is supported by the app.
"""
import re

from .prepared import require, strict_json
from .scheduler import digest, encode

PACKAGE = re.compile(r"(?:@[a-z0-9][a-z0-9_.-]*/)?[a-z0-9][a-z0-9_.-]*")
VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?")
SYMBOL = re.compile(r"[A-Z][A-Za-z0-9_$]{0,99}")
MAX_MANIFEST = 65536
MAX_PACKAGES = 2
MAX_SYMBOLS = 6
MAX_EXCERPTS = 4
MAX_EXCERPT = 2400


def imported_symbols(raw):
    text=raw.decode("utf-8");found={}
    # Static named and namespace imports only. A literal reference is a lookup
    # hint, never an instruction to load a module or interpret its JavaScript.
    pattern=r'''\bimport\s+(?:type\s+)?(\{[^}]{1,2000}\}|\*\s+as\s+[A-Za-z_$][\w$]*)\s+from\s*["']([^"'\n]+)["']'''
    for clause,package in re.findall(pattern,text):
        if not PACKAGE.fullmatch(package):continue
        names=[]
        if clause.startswith("*"):
            names=[(None,clause.split()[-1])]
        else:
            for part in clause[1:-1].split(","):
                m=re.fullmatch(r"\s*(?:type\s+)?([A-Za-z_$][\w$]*)(?:\s+as\s+([A-Za-z_$][\w$]*))?\s*",part)
                if m:names.append((m[1],m[2] or m[1]))
        for original,local in names:
            qualified=re.findall(r"(?<![\w$])"+re.escape(local)+r"\s*\.\s*([A-Z][A-Za-z0-9_$]{0,99})\b",text)
            # Prefer a qualified leaf to the namespace itself (e.g. AdminPromotion).
            candidates=qualified or ([original] if original and SYMBOL.fullmatch(original) else [])
            for symbol in candidates:
                if SYMBOL.fullmatch(symbol) and symbol not in found.setdefault(package,[]):found[package].append(symbol)
    return {p:sorted(s)[:MAX_SYMBOLS] for p,s in found.items() if s}


def declaration_requests(raw, manifest):
    value=strict_json(manifest);require(type(value) is dict,"package manifest object")
    result=[]
    for package,symbols in imported_symbols(raw).items():
        versions={v[package] for key in ("dependencies","devDependencies","peerDependencies")
                  if type(v:=value.get(key)) is dict and type(v.get(package)) is str}
        if len(versions)!=1:continue
        version=next(iter(versions))
        if VERSION.fullmatch(version):result.append({"package":package,"version":version,"symbols":symbols})
    return result[:MAX_PACKAGES]


def declaration_parent(symbol, excerpt):
    # A simple one-level named parent/alias in the same package. No arbitrary
    # symbol lookup, recursive graph traversal or claim of a complete contract.
    name=re.escape(symbol)
    match=re.search(r"\b(?:interface|class)\s+"+name+r"\s+extends\s+([A-Z][A-Za-z0-9_$]{0,99})\b",excerpt)
    if match is None:match=re.search(r"\btype\s+"+name+r"\s*=\s*([A-Z][A-Za-z0-9_$]{0,99})\b",excerpt)
    return match[1] if match else None


def validate_receipt(receipt, requests, manifest):
    require(type(receipt) is dict and set(receipt)=={"hashes","excerpts"},"declaration receipt schema")
    require(receipt["hashes"]=={"A":digest(encode(requests).encode()),"B":digest(manifest)},"declaration input binding")
    excerpts=receipt["excerpts"]
    allowed={(r["package"],r["version"],s) for r in requests for s in r["symbols"]}
    require(type(excerpts) is list and len(excerpts)<=MAX_EXCERPTS,"declaration count")
    seen=set();direct={}
    for entry in excerpts:
        keys={"package","version","symbol","path","excerpt"}
        require(type(entry) is dict and set(entry) in (keys,keys|{"related_to"}),"declaration row schema")
        key=(entry["package"],entry["version"],entry["symbol"]);p=entry["path"];x=entry["excerpt"]
        require(all(type(v) is str for v in key) and SYMBOL.fullmatch(key[2]),"declaration symbol schema")
        if "related_to" in entry:
            parent_key=(*key[:2],entry["related_to"])
            require(type(entry["related_to"]) is str and parent_key in direct
                and declaration_parent(entry["related_to"],direct[parent_key])==key[2],"unbound declaration parent")
        else:require(key in allowed,"unrequested declaration")
        require(key not in seen and type(p) is str and len(p)<=240
                and re.fullmatch(r"[A-Za-z0-9_.@/-]+\.d\.(?:ts|mts|cts)",p)
                and all(part not in ("", ".", "..", "node_modules") for part in p.split("/"))
                and type(x) is str and 0<len(x)<=MAX_EXCERPT,"declaration evidence bounds")
        require(re.search(r"\b(?:interface|type|class|enum|namespace|function|const)\s+"+re.escape(entry["symbol"])+r"\b",x),"declaration symbol missing")
        seen.add(key)
        if "related_to" not in entry:direct[key]=x
    return excerpts
