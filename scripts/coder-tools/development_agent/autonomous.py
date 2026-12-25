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
                       r"wallet|permission|security|migration|blackmask|\.env|\.test\.|\.spec\.", re.I)
MAX_SOURCE = 24000


def eligible_path(path):
    return (valid_source_path(path) and path.startswith(PREFIXES)
            and path.endswith((".ts", ".js", ".tsx", ".jsx"))
            and not SENSITIVE.search(path) and not path.endswith(".d.ts"))


def ranked_paths(rows, requirement):
    words = set(re.findall(r"[a-z0-9]{3,}", requirement.lower())) - {
        "the", "and", "with", "from", "for", "this", "that", "user", "should", "issue"}
    def rank(row):
        p = row["path"].lower()
        return (sum(4 for w in words if w in p) +
                (2 if re.search(r"/(utils?|helpers?|lib)/", p) else 0))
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


def validate_tests(spec):
    require(type(spec) is dict and set(spec) == {"requirement", "cases"}
            and type(spec["requirement"]) is str and 1 <= len(spec["requirement"]) <= 1200,
            "test plan schema")
    cases = spec["cases"]
    require(type(cases) is list and 3 <= len(cases) <= 12 and len(encode(spec)) <= 16000,
            "test plan size")
    seen, distinct, red, preserve = set(), set(), 0, 0
    for row in cases:
        require(type(row) is dict and set(row) in ({"id", "kind", "export", "args", "expected"},
                             {"id", "kind", "export", "args", "expected", "mocks"}),
                "test case schema")
        name = row["id"]
        require(type(name) is str and re.fullmatch(r"[a-zA-Z0-9_-]{1,60}", name)
                and name not in seen, "unique test name")
        seen.add(name)
        require(row["kind"] in ("red", "preserve") and type(row["export"]) is str
                and re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,100}", row["export"])
                and row["export"] not in ("constructor", "prototype", "__proto__")
                and type(row["args"]) is list and len(row["args"]) <= 8, "test case identity")
        mocks = row.get("mocks", {})
        require(type(mocks) is dict and len(mocks) <= 12, "bounded module fixtures")
        for module, members in mocks.items():
            require(type(module) is str and re.fullmatch(r"[@a-zA-Z0-9_./-]{1,160}", module)
                    and type(members) is dict and len(members) <= 24, "literal module fixture")
            for name, descriptor in members.items():
                require(re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,100}", name)
                        and name not in ("constructor", "prototype", "__proto__")
                        and type(descriptor) is dict and set(descriptor) in ({"value"}, {"return"}, {"throws"})
                        and ("throws" not in descriptor or descriptor["throws"] in ("Error","TypeError","RangeError")),
                        "literal fixture member")
        key = encode([row["export"], row["args"], mocks])
        require(key not in distinct, "duplicate test invocation")
        distinct.add(key)
        expected = row["expected"]
        require(type(expected) is dict and set(expected) in ({"return"}, {"throws"})
                and ("throws" not in expected or expected["throws"] in ("Error", "TypeError", "RangeError")),
                "only exact JSON return or named synchronous exception")
        red += row["kind"] == "red"
        preserve += row["kind"] == "preserve"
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
    require(type(result) is dict and set(result) == {"hashes", "surface", "checks"}
            and result["hashes"] == {"A":digest(raw), "B":digest(spec_bytes)}
            and type(result["surface"]) is list and len(result["surface"]) <= 200
            and all(type(n) is str for n in result["surface"])
            and type(result["checks"]) is dict
            and set(result["checks"]) == {r["id"] for r in spec["cases"]}
            and all(type(v) is bool for v in result["checks"].values()), "bound test receipt required")
    return result


def red_green_baseline(result, spec):
    require(all(result["checks"][t["id"]] == (t["kind"] == "preserve") for t in spec["cases"]),
            "baseline must reproduce every red and pass every preservation check")


def candidate_green(baseline, result):
    return baseline["surface"] == result["surface"] and all(result["checks"].values())


def review_ok(value):
    require(set(value) == {"approve", "reason"} and type(value["approve"]) is bool
            and type(value["reason"]) is str and 0 < len(value["reason"]) <= 2000, "review schema")
    return value["approve"]
