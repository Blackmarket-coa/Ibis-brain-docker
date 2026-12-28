"""Bounded autonomous repair planning, authorship and independent-role review.

All model outputs are inert JSON data. No model-selected executable, path outside
a frozen inventory, writable checkout, credentials, reference answer or shell.
"""
import difflib
import json
import re

from .contracts import valid_source_path
from .prepared import require, strict_json
from .scheduler import encode, digest

PREFIXES = ("storefront/src/", "backend/src/", "vendor-panel/src/", "admin-panel/src/")
SENSITIVE = re.compile(r"auth|session|password|credential|secret|token|payment|stripe|checkout|"
                       r"wallet|permission|security|migration|blackmask|payout|disbursement|financial|hawala|legal|identity|"
                       r"oidc|mxid|entitlement|saml|rbac|access[-_]?control|sign[-_]?in|sign[-_]?up|log[-_]?in|log[-_]?out|"
                       r"escrow|settlement|ledger|commission|refund|billing|dispute|chargeback|oracle[-_]?keys?|embed[-_]?keys?|"
                       r"(?:^|[/_.-])(?:sso|acl|cors|middlewares?|fees?)(?:$|[/_.-])|\.env|\.test\.|\.spec\.", re.I)
MAX_SOURCE = 48000


def eligible_path(path):
    return (valid_source_path(path) and path.startswith(PREFIXES)
            and path.endswith((".ts", ".js", ".tsx", ".jsx"))
            and not SENSITIVE.search(path) and not path.endswith(".d.ts"))


def ranked_paths(rows, requirement):
    expanded=re.sub(r"([a-z0-9])([A-Z])",r"\1 \2",requirement)
    words = set(re.findall(r"[a-z0-9]{3,}", expanded.lower())) - {
        "the","and","with","from","for","this","that","user","should","issue","plan",
        "review","source","file","implement","existing","feature","support","need"}
    # Include singular/plural and compound file-name variants; explicit source
    # paths take priority. Prefer source over generic directory-name matches.
    words |= {w[:-1] for w in words if len(w)>4 and w.endswith("s")}
    def rank(row):
        p = row["path"].lower()
        name=p.rsplit("/",1)[-1]
        return (sum((7 if w in name else 3) for w in words if w in p)
                + (100 if row["path"] in requirement else 0)
                + (2 if re.search(r"/(utils?|helpers?|lib)/", p) else 0))
    rows = [r for r in rows if r.get("mode") == "100644" and r.get("type") == "blob"
            and eligible_path(r.get("path")) and type(r.get("size")) is int
            and 0 < r["size"] <= MAX_SOURCE]
    return [r for r in sorted(rows, key=lambda r: (-rank(r), r["path"])) if rank(r) > 0][:100]


def object_response(raw):
    value = strict_json(raw)
    require(type(value) is dict and type(value.get("choices")) is list
            and len(value["choices"]) == 1, "one response required")
    c = value["choices"][0]
    require(c["finish_reason"] == "stop" and not c["message"].get("tool_calls"), "incomplete response")
    content = c["message"]["content"]
    require(type(content) is str and len(content) <= 32000, "response limit")
    content = content.strip()
    fence = re.fullmatch(r"```(?:json)?[ \t]*\n(.*?)\n```", content, re.S)
    result = strict_json(fence.group(1) if fence else content)
    require(type(result) is dict, "JSON object required")
    encode(result)  # reject nonfinite
    return result


def select_path(reply, inventory):
    require(set(reply) == {"path", "reason"} and type(reply["reason"]) is str
            and 0 < len(reply["reason"]) <= 1000, "selection schema")
    if reply["path"] is None:
        return None
    require(type(reply["path"]) is str and reply["path"] in inventory, "path not in inventory")
    return reply["path"]


def fixture_name(name):
    return (type(name) is str and re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,100}",name)
            and name not in ("constructor","prototype","__proto__"))


def literal_descriptor(value):
    return (type(value) is dict and set(value) in ({"value"},{"return"},{"throws"})
            and ("throws" not in value or value["throws"] in ("Error","TypeError","RangeError")))


def response_descriptor(value):
    """Bounded literal result alternatives; never executable mock code."""
    if literal_descriptor(value):return True
    if type(value) is not dict:return False
    if set(value)=={"sequence"}:
        rows=value["sequence"]
        return (type(rows) is list and 1<=len(rows)<=8 and
                all(literal_descriptor(row) and "value" not in row for row in rows))
    if set(value)=={"by_args"}:
        rows=value["by_args"]
        if type(rows) is not list or not 1<=len(rows)<=8:return False
        seen=set()
        for row in rows:
            if (type(row) is not dict or set(row) not in ({"args","return"},{"args","throws"})
                    or type(row["args"]) is not list or len(row["args"])>8
                    or not literal_descriptor({k:v for k,v in row.items() if k!="args"})):
                return False
            key=encode(row["args"])
            if key in seen:return False
            seen.add(key)
        return True
    return False


def fixture_descriptor(value):
    if response_descriptor(value):return True
    # A factory may return one bounded object of literal member descriptors.
    # Nested factories and executable descriptors are not allowed.
    return (type(value) is dict and set(value)=={"return_object"}
            and type(value["return_object"]) is dict and 1<=len(value["return_object"])<=16
            and all(fixture_name(k) and response_descriptor(v) for k,v in value["return_object"].items()))


def callable_fixture(mocks,module,member):
    members=mocks.get(module,{})
    if member in members:return "value" not in members[member]
    parts=member.split(".")
    if len(parts)!=2:return False
    factory=members.get(parts[0],{}).get("return_object",{})
    return parts[1] in factory and "value" not in factory[parts[1]]


def fetch_fixtures(rows):
    if type(rows) is not list or not 1<=len(rows)<=8:return False
    seen=set()
    for row in rows:
        if type(row) is not dict or set(row) not in ({"url","status","body"},{"url","status","text"},{"url","throws"}):
            return False
        url=row["url"]
        # Exact synthetic host, printable URL, no fragments or credentials.
        if (type(url) is not str or len(url)>512 or not re.fullmatch(r"https://fixture\.invalid/[!-~]*",url)
                or "#" in url or "\\" in url or url in seen):return False
        seen.add(url)
        if "throws" in row:
            if row["throws"] not in ("Error","TypeError","RangeError"):return False
        else:
            if type(row["status"]) is not int or not 200<=row["status"]<=599:return False
            if "text" in row and (type(row["text"]) is not str or len(row["text"])>4096):return False
            if "body" in row and len(encode(row["body"]))>4096:return False
    return True


def validate_tests(spec, *, verification_only=False):
    require(type(spec) is dict and set(spec) == {"requirement", "cases"}
            and type(spec["requirement"]) is str and 1 <= len(spec["requirement"]) <= 1200,
            "test plan schema")
    cases = spec["cases"]
    require(type(cases) is list, "test plan size: cases must be an array of 3 to 12 cases")
    require(3 <= len(cases) <= 12,
            f"test plan size: actual {len(cases)} cases; require 3 to 12" +
            (", all preserve" if verification_only else ", including 1 red and 2 preservation checks"))
    size=len(encode(spec))
    require(size <= 16000,
            f"test plan size: actual {size} serialized characters; maximum 16000. Use fewer meaningful cases and minimal fixtures")
    seen, distinct, red, preserve = set(), {}, 0, 0
    for row in cases:
        required={"id","kind","export","args","expected"}
        require(type(row) is dict and required<=set(row) and set(row)<=required|{"mocks","globals","new_export"},
                "test case schema")
        require(not verification_only or "new_export" not in row,"verification existing exports only")
        require(type(row.get("new_export",False)) is bool and
                (not row.get("new_export") or row["kind"]=="red"),"new export only for red feature case")
        case_id = row["id"]
        require(type(case_id) is str and re.fullmatch(r"[a-zA-Z0-9_-]{1,60}", case_id)
                and case_id not in seen, "unique test name")
        seen.add(case_id)
        require(row["kind"] in ("red", "preserve") and type(row["export"]) is str
                and re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,100}", row["export"])
                and row["export"] not in ("constructor", "prototype", "__proto__")
                and type(row["args"]) is list and len(row["args"]) <= 8, "test case identity")
        mocks = row.get("mocks", {})
        require(type(mocks) is dict and len(mocks) <= 12, "bounded module fixtures")
        for module_index, (module, members) in enumerate(sorted(mocks.items(), key=lambda item: str(item[0]))):
            require(type(module) is str and re.fullmatch(r"[@a-zA-Z0-9_./-]{1,160}", module)
                    and type(members) is dict and len(members) <= 24, "literal module fixture")
            for member_index, (name, descriptor) in enumerate(sorted(members.items(), key=lambda item: str(item[0]))):
                require(fixture_name(name) and fixture_descriptor(descriptor),
                        f"literal fixture member: case {case_id}, mock module #{module_index+1}, "
                        f"member #{member_index+1} (sorted keys); expected named member with exactly one "
                        "value, return or throws descriptor (throws: Error/TypeError/RangeError), "
                        "or return_object with one level of literal members; sequence/by_args allow 1-8 literal outcomes")
        globals_=row.get("globals",{})
        require(type(globals_) is dict and set(globals_)<={"browser","storage","fetch","clock"} and
                type(globals_.get("browser",False)) is bool,"literal browser fixture")
        if "storage" in globals_:
            st=globals_["storage"]
            require(globals_.get("browser") is True and type(st) is dict and set(st)=={"initial","deny"}
                    and type(st["initial"]) is dict and len(st["initial"])<=24
                    and all(type(k) is str and type(v) is str for k,v in st["initial"].items())
                    and type(st["deny"]) is list and len(st["deny"])<=3
                    and all(x in ("get","set","remove") for x in st["deny"]),"bounded storage fixture")
        if "fetch" in globals_:require(fetch_fixtures(globals_["fetch"]),"bounded synthetic fetch fixture")
        if "clock" in globals_:
            clock=globals_["clock"]
            require(type(clock) is dict and set(clock)=={"now_ms"} and
                    type(clock["now_ms"]) is int and abs(clock["now_ms"])<=8640000000000000,
                    "bounded fixed clock fixture: now_ms must be an integer epoch millisecond within the Date range")
        key = encode([row["export"], row["args"], mocks,globals_])
        if key in distinct:
            raise ValueError(f"duplicate test invocation: case {case_id} matches {distinct[key]}; "
                             "change actual export, args, mocks or globals, not id/kind/expected")
        distinct[key] = case_id
        expected = row["expected"]
        require(type(expected) is dict, "test expectation")
        keys=set(expected)
        require(keys in ({"return"},{"throws"},{"undefined"},{"at","equals"},{"textIncludes"},{"textExcludes"},{"call"},{"call_sequence"}),
                "bounded exact assertion")
        if keys=={"throws"}:
            require(expected["throws"] in ("Error","TypeError","RangeError"),"exception name")
        elif keys=={"undefined"}:
            require(expected["undefined"] is True,"undefined result")
        elif keys=={"at","equals"}:
            path=expected["at"]
            require(type(path) is list and 1<=len(path)<=12 and all(
                (type(n) is str and 0<len(n)<=100 and n not in ("__proto__","constructor","prototype")) or
                (type(n) is int and 0<=n<=1000) for n in path),
                f"bounded result projection: case {case_id}; at must be an array of 1-12 safe property names or integer indices 0-1000, not a dotted string or empty path")
        elif keys in ({"textIncludes"},{"textExcludes"}):
            val=next(iter(expected.values()))
            require(type(val) is str and 0<len(val)<=500,"rendered text assertion")
        elif keys in ({"call"},{"call_sequence"}):
            ordered=keys=={"call_sequence"}
            call=expected["call_sequence" if ordered else "call"]
            require(type(call) is dict and set(call)==({"module","member","args"} if ordered else {"module","member","args","count"})
                    and type(call["module"]) is str and type(call["member"]) is str
                    and type(call["args"]) is list and
                    (len(call["args"])<=20 and all(type(args) is list and len(args)<=8 for args in call["args"]) if ordered
                     else len(call["args"])<=8 and type(call["count"]) is int and 0<=call["count"]<=20),
                    f"bound call assertion: case {case_id}; module/member strings, call args array (0-8) and count integer (0-20), "
                    "or call_sequence args array of 0-20 argument arrays (0-8 each) without count")
            require(callable_fixture(mocks,call["module"],call["member"]) or
                    (call["module"]=="window.localStorage" and "storage" in globals_
                     and call["member"] in ("getItem","setItem","removeItem")) or
                    (call["module"]=="global.fetch" and "fetch" in globals_
                     and call["member"]=="request"),
                    f"bound call assertion: case {case_id}; target must bind an exact callable in this case's mocks or supported globals. "
                    "For a factory use return_object, with member factory.method (e.g. default.read). "
                    "A nested object inside return is literal data, not callable methods. Defer if the actual source needs unsupported runtime objects")
        red += row["kind"] == "red"
        preserve += row["kind"] == "preserve"
    if verification_only:
        require(red==0 and preserve==len(cases), "verification requires only existing-behavior preservation checks")
    else:
        require(red >= 1 and preserve >= 2, "red plus two preservation controls required")
    return spec


def apply_edits(original, submission):
    require(type(submission) is dict and set(submission) == {"edits"}, "edits object required")
    edits = submission["edits"]
    require(type(edits) is list and 1 <= len(edits) <= 4, "bounded edit count")
    src = original.decode("utf-8")
    intervals = []
    for edit in edits:
        require(type(edit) is dict and set(edit) == {"old", "new"}, "exact edit schema")
        old, new = edit["old"], edit["new"]
        require(type(old) is str and type(new) is str and 0 < len(old) <= 7000
                and len(new) <= 9000 and old != new and src.count(old) == 1, "unique exact anchor")
        require("\x00" not in new and "\r" not in new, "invalid text")
        start = src.index(old)
        intervals.append((start, start+len(old), new))
    intervals.sort()
    require(all(a[1] <= b[0] for a,b in zip(intervals, intervals[1:])), "overlapping edit anchors")
    out = src
    for start, end, new in reversed(intervals):
        out = out[:start] + new + out[end:]
    diff = list(difflib.unified_diff(src.splitlines(True), out.splitlines(True)))
    require(out != src and len(out.encode()) <= MAX_SOURCE + 8000
            and sum(line.startswith(("+","-")) for line in diff) <= 120,
            "bounded nonempty patch required")
    return out.encode()


def test_receipt(result, raw, spec_bytes, spec):
    require(type(result) is dict and set(result) in ({"hashes", "surface", "checks"},
            {"hashes", "surface", "checks", "diagnostics"})
            and result["hashes"] == {"A":digest(raw), "B":digest(spec_bytes)}
            and type(result["surface"]) is list and len(result["surface"]) <= 200
            and all(type(n) is str for n in result["surface"])
            and type(result["checks"]) is dict
            and set(result["checks"]) == {r["id"] for r in spec["cases"]}
            and all(type(v) is bool for v in result["checks"].values()), "bound test receipt required")
    # Legacy sealed receipts remain verifiable. New diagnostic receipts have
    # exactly one bounded observation per case, independent of grading.
    if "diagnostics" in result:
        diagnostics=result["diagnostics"]
        require(type(diagnostics) is dict and set(diagnostics)==set(result["checks"]),
                "diagnostic case binding")
        for entry in diagnostics.values():
            require(type(entry) is dict and set(entry)=={"outcome","preview_json","preview_omitted",
                    "call_count","matching_call_count"}, "bounded diagnostic shape")
            outcome,preview,omitted=entry["outcome"],entry["preview_json"],entry["preview_omitted"]
            require(outcome in ("return","throws","undefined","projection","projection_missing","text","missing_export")
                    and type(omitted) is bool, "diagnostic outcome")
            if outcome in ("undefined","projection_missing","missing_export"):
                require(preview is None and not omitted,"diagnostic no-value outcome")
            elif omitted:
                require(preview is None,"oversized diagnostic omitted")
            else:
                require(type(preview) is str and 0<len(preview)<=384,"bounded diagnostic preview")
                encode(strict_json(preview))
            count,matching=entry["call_count"],entry["matching_call_count"]
            require((count is None and matching is None) or
                    (type(count) is int and type(matching) is int and 0<=matching<=count<=200),
                    "bounded diagnostic call counts")
    return result


def red_green_baseline(result, spec):
    require(sum(t["kind"]=="red" for t in spec["cases"])>=1
            and sum(t["kind"]=="preserve" for t in spec["cases"])>=2,
            "red plus two preservation controls required")
    require(all(t["export"] not in result["surface"] for t in spec["cases"] if t.get("new_export")),
            "new feature must be absent from baseline")
    require(all(result["checks"][t["id"]] == (t["kind"] == "preserve") for t in spec["cases"]),
            "baseline must reproduce every red and pass every preservation check")


def candidate_green(baseline, result, spec=None):
    additions={t["export"] for t in (spec or {}).get("cases",[]) if t.get("new_export")}
    return (set(result["surface"])==set(baseline["surface"])|additions
            and len(result["surface"])==len(set(result["surface"])) and all(result["checks"].values()))


def review_ok(value):
    require(set(value) == {"approve", "reason"} and type(value["approve"]) is bool
            and type(value["reason"]) is str and 0 < len(value["reason"]) <= 2000, "review schema")
    return value["approve"]
