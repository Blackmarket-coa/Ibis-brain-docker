"""Bounded, zero-inference CI metadata routing. A lead is not a reproduced defect.

Only exact current-head paused discovery identities may be inspected. No logs,
remote prose, artifact download, API writes, queue mutation or new authority.
"""
import re
import time

from .autonomous import eligible_path, MAX_SOURCE
from .discovery import current_ci_runs, finding, positive, SHA
from .draft_publisher import REPO
from .prepared import require
from .source_reads import ReadThrottled
from .fedora import seal
from .work_navigation import audit_signal

PREFIX = "Investigate failed main CI workflow "
WINDOW = 3600
MAX_WORKFLOWS = 3
MAX_ANNOTATION_JOBS = 2
# Explicit known test job names; ambiguous jobs never produce source leads.
TEST_JOBS = {"unit tests", "vendor panel checks", "storefront tests", "integration tests",
             "backend unit tests", "admin panel tests"}
GATE = re.compile(r"blackout|release|deploy|policy|permission|security|trivy|scan|vulnerab|audit|signing|publish", re.I)
TEST_STEP = re.compile(r"\b(?:tests?|vitest|jest|pytest)\b", re.I)


def requests(rows, head):
    require(type(head) is str and SHA.fullmatch(head), "CI head identity")
    found = {}
    for key, row in rows.items():
        if row.get("admitted") or row.get("status") != "paused":
            continue
        match = re.fullmatch(re.escape(PREFIX) + r"([1-9][0-9]{0,18}) at " +
                             re.escape(REPO) + r" commit " + head + r"\.",
                             row.get("instruction", ""))
        if match is None:
            continue
        workflow = int(match[1])
        if not positive(workflow):
            continue
        signal = finding(REPO, "ci", [workflow, head], row["instruction"], "high", {})
        if key == row.get("request") == signal["request"]:
            found[workflow] = key
    return found


def failed(run):
    return (run.get("status"), run.get("conclusion")) == ("completed", "failure")


def identity(run):
    rid, attempt = run.get("id"), run.get("run_attempt")
    require(positive(rid) and positive(attempt), "CI attempt identity")
    return rid, attempt


def category(job, workflow_name):
    name = job.get("name")
    steps = job.get("steps")
    require(type(name) is str and 0 < len(name) <= 256 and type(workflow_name) is str
            and 0 < len(workflow_name) <= 256 and type(steps) is list and len(steps) <= 100,
            "bounded CI job metadata")
    names = []
    for step in steps:
        require(type(step) is dict and type(step.get("name")) is str and 0 < len(step["name"]) <= 256,
                "bounded CI step metadata")
        if step.get("conclusion") == "failure":
            names.append(step["name"])
    if GATE.search(name) or GATE.search(workflow_name) or any(GATE.search(s) for s in names):
        return "security_or_release_gate"
    if name.lower() in TEST_JOBS and names and any(TEST_STEP.search(s) for s in names):
        return "application_test_failure"
    if re.search(r"\bbuild\b", name, re.I):
        return "build_failure"
    return "unclassified_failure"


def jobs(api, run, head):
    rid, attempt = identity(run)
    payload = api.get(REPO, f"/actions/runs/{rid}/attempts/{attempt}/jobs?per_page=100")
    rows = payload.get("jobs")
    require(type(rows) is list and type(payload.get("total_count")) is int
            and 0 <= len(rows) == payload["total_count"] <= 100, "complete CI job page required")
    seen = set()
    for row in rows:
        require(type(row) is dict and positive(row.get("id")) and row["id"] not in seen
                and row.get("run_id") == rid and row.get("run_attempt") == attempt
                and row.get("head_sha") == head, "CI job identity")
        seen.add(row["id"])
    return [r for r in sorted(rows, key=lambda r: r["id"]) if failed(r)]


def annotation_leads(api, job, inventory, eligible):
    url = job.get("check_run_url", "")
    match = re.fullmatch(r"https://api\.github\.com/repos/" + re.escape(REPO) +
                         r"/check-runs/([1-9][0-9]{0,18})", url) if type(url) is str else None
    require(match is not None and positive(int(match[1])), "CI check run identity")
    check_id = int(match[1])
    # Bind server-generated check run to the same commit and failed job.
    check = api.get(REPO, f"/check-runs/{check_id}")
    require(check.get("id") == check_id == job["id"] and check.get("head_sha") == job["head_sha"]
            and failed(check), "CI check run binding")
    total = check.get("output", {}).get("annotations_count")
    require(type(total) is int and 0 <= total < 50, "bounded complete CI annotations")
    if total == 0:
        return []
    annotations = api.get(REPO, f"/check-runs/{check_id}/annotations?per_page=50")
    require(type(annotations) is list and len(annotations) == total, "complete CI annotations required")
    result = {}
    for item in annotations:
        require(type(item) is dict, "CI annotation schema")
        path = item.get("path")
        if item.get("annotation_level") != "failure" or type(path) is not str or path not in eligible:
            continue
        row = inventory.get(path, {})
        if (not eligible_path(path) or row.get("type") != "blob" or row.get("mode") != "100644"
                or type(row.get("size")) is not int or not 0 < row["size"] <= MAX_SOURCE
                or type(row.get("sha")) is not str or not SHA.fullmatch(row["sha"])):
            continue
        signal = audit_signal(path, row["sha"])
        if signal["request"] != eligible[path]["request"]:
            continue
        # No annotation message, title, raw details or URL retained.
        result[path] = {"path": path, "blob": row["sha"], "request": signal["request"],
                        "job": job["id"], "check_run": check_id}
    return [result[p] for p in sorted(result)]


def inspect(api, rows, head, inventory, audits, bucket):
    wanted = requests(rows, head)
    require(wanted, "no CI discovery candidates")
    current_head, latest = current_ci_runs(api, REPO)
    require(current_head == head, "CI main changed")
    ids = sorted(wanted)
    offset = (bucket * MAX_WORKFLOWS) % len(ids)
    selected = (ids[offset:] + ids[:offset])[:MAX_WORKFLOWS]
    eligible = {a["evidence"]["path"]: a for a in audits}
    observations, leads, bindings = [], [], {}
    remaining = MAX_ANNOTATION_JOBS
    for wid in selected:
        receipt = {"workflow": wid, "discovery_request": wanted[wid], "jobs": []}
        run = latest.get(wid)
        if run is None or not failed(run):
            receipt["state"] = "not_current_failure"
        else:
            rid, attempt = identity(run)
            receipt.update(state="current_failure", run=rid, attempt=attempt)
            bindings[wid] = (rid, attempt)
            for job in jobs(api, run, head):
                route = category(job, run.get("name"))
                receipt["jobs"].append({"job": job["id"], "category": route})
                if route == "application_test_failure" and remaining:
                    remaining -= 1
                    for lead in annotation_leads(api, job, inventory, eligible):
                        leads.append({**lead, "workflow": wid, "run": rid, "attempt": attempt})
        observations.append(receipt)
    # Superseding runs or reruns on the same commit invalidate the scan.
    verified_head, final = current_ci_runs(api, REPO)
    require(verified_head == head and all(w in final and failed(final[w])
            and identity(final[w]) == pin for w, pin in bindings.items()), "CI run superseded")
    return observations, sorted(leads, key=lambda x: (x["workflow"], x["job"], x["path"]))


def poll(ctx, api, rows, state, audits, private_dir, *, now=None):
    """At most one fresh scan per pinned head/hour, only while otherwise idle.

    Cached or uncertain observations are never used to prioritize a later run.
    The normal audit must independently establish its own red and preserve gates.
    """
    if not requests(rows, ctx.head):
        return None, None
    bucket = int(time.time() if now is None else now) // WINDOW
    root = state / "ci-intake-v1"
    private_dir(root)
    directory = root / (ctx.head + "-" + str(bucket))
    private_dir(directory)
    if (directory / "intent.json").exists() or (directory / "summary.json").exists():
        return None, None
    ctx.guard.check()
    seal(directory / "intent.json", {"base_commit": ctx.head, "window": bucket})
    summary = {"stage": "BF", "base_commit": ctx.head, "window": bucket,
               "state": "ci_intake_observed", "observations": [], "leads": [],
               "verified_repairs": 0, "github_writes": False, "queue_modified": False,
               "production_modified": False, "deployment_authorized": False}
    try:
        observations, leads = inspect(api, rows, ctx.head, ctx.inventory, audits, bucket)
        summary.update(observations=observations, leads=leads)
    except ReadThrottled:
        raise
    except (RuntimeError, ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        summary.update(state="ci_intake_deferred", reason=type(exc).__name__)
    ctx.guard.check()
    seal(directory / "summary.json", summary)
    selected = summary["leads"][0]["request"] if summary["leads"] else None
    return next((a for a in audits if a["request"] == selected), None), summary
