"""Add repository-authored preservation checks to ordinary single-module repair.

The replay subset is never promoted to a red test or a full suite. Only check
baseline-passing assertions again; mismatches are evidence, not authorization.
No test code, real dependencies, clock, browser or mocks are executed.
"""
import posixpath
import re

from . import repository_replay, runtime_graph
from .autonomous import test_receipt
from .draft_publisher import blob_sha
from .fedora import read, load
from .prepared import require
from .scheduler import digest

DIRECTORY = "repository-controls-v1"
# Conservative exclusions for this initial no-fixture lane. The trusted
# compiler also reports runtime imports; lexical screening is not a sandbox.
AMBIENT = re.compile(rb"\b(?:Date|random|performance|process|window|document|navigator|localStorage|sessionStorage|fetch|crypto|setTimeout|setInterval|globalThis)\b")


def supported(path, raw, inventory):
    project = path.split("/", 1)[0]+"/src/"
    if not runtime_graph.allowed(path, inventory.get(path, {}), project) or AMBIENT.search(raw):
        return False
    stem = posixpath.splitext(path)[0]
    alternatives = {stem+e for e in (".ts", ".tsx", ".js", ".jsx")} | {stem+"/index"+e for e in (".ts", ".tsx", ".js", ".jsx")}
    if {p for p in alternatives if p in inventory} != {path}:
        return False
    try:
        return not runtime_graph.references(path, raw, inventory, project)
    except (ValueError, RuntimeError):
        return False


def extracted(root, plan):
    """Caller must first validate the exact contract-context manifest/blobs."""
    files = []
    if "contract_context_sha256" in plan:
        for f in load(root/"contract-context.json")["files"][:repository_replay.MAX_FILES]:
            raw=read(root/f["artifact"])
            require(blob_sha(raw)==f["blob"] and digest(raw)==f["sha256"],"repository control source blob")
            files.append({"path":f["path"],"blob":f["blob"],"source":raw.decode()})
    return repository_replay.plan(plan["path"], files)


def baseline_receipt(result, raw, tests, spec):
    observed = test_receipt(result, raw, tests, spec)
    require(not any(n.startswith("import:") for n in observed["surface"])
            and all(c["export"] in observed["surface"] for c in spec["cases"]),
            "repository controls require actual standalone exports")
    return observed


def verified(root, plan, raw, inventory, harness, image):
    """Re-derive from sealed pinned test sources before admission and grading."""
    if "repository_controls_sha256" not in plan:
        return None
    directory = root/DIRECTORY
    manifest = load(directory/"verification.json")
    require(digest(read(root/"contract-context.json"))==plan["contract_context_sha256"],
            "repository controls contract manifest binding")
    require(digest(read(directory/"verification.json")) == plan["repository_controls_sha256"],
            "repository controls receipt binding")
    spec, provenance = extracted(root, plan)
    tests = repository_replay.wire({**spec,"path":plan["path"]})
    require(spec["cases"] and supported(plan["path"],raw,inventory)
            and blob_sha(raw) == plan["blob"]
            and read(directory/"tests.json") == tests
            and manifest["provenance"] == provenance
            and manifest["source_sha256"] == digest(raw)
            and manifest["head"] == plan["base_commit"]
            and manifest["path"] == plan["path"]
            and manifest["contract_context_sha256"] == plan["contract_context_sha256"]
            and manifest["test_sha256"] == digest(tests)
            and manifest["harness_sha256"] == digest(harness)
            and manifest["image"] == image, "repository controls evidence changed")
    baseline = baseline_receipt(load(directory/"baseline-result.json"),raw,tests,spec)
    require(manifest["baseline"] == baseline, "repository controls baseline changed")
    return spec, tests, baseline, provenance


def evidence(controls):
    if controls is None:
        return None
    spec, _, baseline, provenance = controls
    cases = []
    # Prompt context is bounded independently of the complete frozen gate.
    for case, origin in zip(spec["cases"], provenance):
        item = {"case":case,"origin":origin,"baseline_passed":baseline["checks"][case["id"]]}
        if len(repository_replay.wire(cases+[item])) <= 3500:
            cases.append(item)
    return repository_replay.wire({"checks":len(spec["cases"]),
        "passed":sum(baseline["checks"].values()),"examples":cases}).decode()


def candidate_receipt(controls, result, candidate):
    spec, tests, baseline, _ = controls
    observed = baseline_receipt(result,candidate,tests,spec)
    return observed, all(not passed or observed["checks"][name]
                         for name,passed in baseline["checks"].items())
