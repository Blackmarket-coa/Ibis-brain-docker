"""Bounded, read-only discovery and review-gated owner intake.

No model, shell, patch, deployment, write credential or dispatch authority.
Remote issue/document text and server log lines are never copied into queue
instructions. Each new task requires an explicitly pinned owner parent scope.
"""
import base64
import collections
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import selectors
import sqlite3
import subprocess
import time

from .scheduler import digest, encode

ORG = "Blackmarket-coa"
MAX_REPLY = 4 * 2**20
MAX_DOCUMENT = 256 * 1024
MAX_LOG = 256 * 1024
MAX_TRIAGE = 500
NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,99}")
REQUEST = re.compile(r"[a-z0-9][a-z0-9._-]{0,159}")
SHA = re.compile(r"[a-f0-9]{40}")
HASH = re.compile(r"[a-f0-9]{64}")
PATH = re.compile(r"[a-zA-Z0-9_. /-]{1,220}")
ACCEPTANCE = (" independently reproduce or verify the requirement; identify exact current source, "
              "bounded write scope and trusted red-green checks. Do not execute a repair, "
              "publish, merge or deploy until a separate approved development plan exists.").strip()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def repo_name(repo):
    return type(repo) is str and repo.startswith(ORG + "/") and NAME.fullmatch(repo.split("/", 1)[1])


def valid_path(path):
    return (type(path) is str and PATH.fullmatch(path) and
            all(part not in ("", ".", "..") and not part.startswith(".") for part in path.split("/")))


def positive(value):
    return type(value) is int and 0 < value < 2**63


def parse_config(value):
    require(type(value) is dict and set(value) == {"sources", "max_new"}
            and type(value["max_new"]) is int and 1 <= value["max_new"] <= 12
            and type(value["sources"]) is list and 1 <= len(value["sources"]) <= 8,
            "bounded discovery config")
    seen = set()
    for source in value["sources"]:
        require(type(source) is dict and set(source) == {
            "repository", "parent_request", "parent_scope_sha256", "containers", "units"
        }, "discovery scope schema")
        repo = source["repository"]
        require(repo_name(repo) and repo not in seen, "unique approved organization repo")
        seen.add(repo)
        require(type(source["parent_request"]) is str and REQUEST.fullmatch(source["parent_request"])
                and type(source["parent_scope_sha256"]) is str and HASH.fullmatch(source["parent_scope_sha256"]),
                "pinned owner parent required")
        for k in ("containers", "units"):
            names = source[k]
            require(type(names) is list and len(names) <= 12
                    and all(type(n) is str and NAME.fullmatch(n) for n in names)
                    and len(names) == len(set(names)), "exact local service allowlist")
        require(all(n.endswith(".service") for n in source["units"]), "exact systemd service required")
    return value


class PublicGitHub:
    """Fixed-host, no redirect, read-only public repository transport."""
    def __init__(self,cooldown=None):
        self.cooldown=cooldown

    def get(self, repo, endpoint):
        if self.cooldown is not None:return self.cooldown.call(self._get,repo,endpoint)
        return self._get(repo,endpoint)

    def _get(self, repo, endpoint):
        from .source_reads import ReadThrottled, github_read_error
        require(repo_name(repo) and endpoint.startswith("/") and not endpoint.startswith("//"),
                "approved repository path")
        conn = http.client.HTTPSConnection("api.github.com", timeout=20)
        try:
            conn.request("GET", "/repos/" + repo + endpoint, headers={
                "User-Agent": "ibis-development-discovery", "Accept": "application/vnd.github+json"
            })
            response = conn.getresponse()
            if response.status != 200:
                err=github_read_error(response,"GitHub read unavailable")
                if self.cooldown is not None and isinstance(err,ReadThrottled):raise err
                raise ValueError(str(err))
            raw = response.read(MAX_REPLY + 1)
            require(len(raw) <= MAX_REPLY, "GitHub response too large")
            return json.loads(raw)
        finally:
            conn.close()


def finding(repo, kind, identity, instruction, priority, evidence):
    # Fixed generator templates only. Identity excludes titles, issue bodies,
    # log messages, changing timestamps and the mutable queue priority.
    key = digest(encode([repo, kind, identity]).encode())
    return {"request": "ibis-discovery-" + key, "repository": repo,
            "kind": kind, "instruction": instruction, "priority": priority,
            "evidence": evidence}


def issues(api, repo):
    rows = api.get(repo, "/issues?state=open&sort=updated&direction=desc&per_page=50")
    require(type(rows) is list and len(rows) <= 50, "issue page schema")
    for row in rows:
        require(type(row) is dict, "issue row")
        if "pull_request" in row or row.get("state") != "open":
            continue
        n = row.get("number")
        require(positive(n), "issue number")
        yield finding(repo, "issue", n, f"Investigate open GitHub issue {repo}#{n}.",
                      "normal", {"number": n})


def current_main(api, repo):
    ref = api.get(repo, "/git/ref/heads/main")
    require(ref.get("ref") == "refs/heads/main", "main ref identity")
    obj = ref["object"]
    head = obj["sha"]
    require(obj.get("type") == "commit" and type(head) is str and SHA.fullmatch(head),
            "main commit identity")
    return head


def current_ci_runs(api, repo):
    # Inspect newest run per workflow on the exact current main commit.
    # A historical failure or an earlier failed run superseded by success
    # must not monopolize a queue for unrelated current development.
    head = current_main(api, repo)
    response = api.get(repo, "/actions/runs?branch=main&head_sha=" + head + "&per_page=100")
    rows = response["workflow_runs"]
    require(type(rows) is list and type(response.get("total_count")) is int
            and 0 <= response["total_count"] == len(rows) <= 100, "complete current CI page required")
    latest = {}
    for row in rows:
        require(type(row) is dict and row.get("head_branch") == "main"
                and row.get("head_sha") == head, "current CI row identity")
        workflow, run, created = row.get("workflow_id"), row.get("id"), row.get("created_at")
        require(positive(workflow) and positive(run) and type(created) is str
                and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", created),
                "workflow identity")
        key = (created, run)
        if workflow not in latest or key > latest[workflow][0]:
            latest[workflow] = (key, row)
        elif key == latest[workflow][0]:
            require(row == latest[workflow][1], "conflicting workflow identity")
    require(current_main(api, repo) == head, "main moved during CI scan")
    return head, {workflow: row for workflow, (_, row) in sorted(latest.items())}


def failed_ci(api, repo, heads=None):
    head, latest = current_ci_runs(api, repo)
    if heads is not None:
        heads[repo] = head
    for workflow, row in latest.items():
        if (row.get("status"), row.get("conclusion")) != ("completed", "failure"):
            continue
        yield finding(repo, "ci", [workflow, head],
                      f"Investigate failed main CI workflow {workflow} at {repo} commit {head}.",
                      "high", {"run": row["id"], "workflow": workflow, "head": head})


def documents(api, repo):
    tree = api.get(repo, "/git/trees/main?recursive=1")
    require(tree.get("truncated") is False and type(tree.get("tree")) is list, "complete document inventory required")
    paths = []
    for row in tree["tree"]:
        p = row.get("path")
        if (row.get("type") != "blob" or row.get("mode") != "100644"
                or not valid_path(p) or not p.lower().endswith(".md")):
            continue
        name = p.rsplit("/", 1)[-1].lower()
        if "blackmask" in re.sub(r"[^a-z0-9]", "", p.lower()):
            continue  # owner-only encrypted surfaces
        if not re.search(r"(plan|roadmap|backlog|todo|checklist)", name):
            continue
        if "/" in p and not p.lower().startswith(("docs/", "documentation/", "plans/")):
            continue
        size, sha = row.get("size"), row.get("sha")
        if type(size) is int and 0 < size <= MAX_DOCUMENT and type(sha) is str and SHA.fullmatch(sha):
            paths.append((p, sha, size))
    for path, sha, size in sorted(paths)[:12]:
        blob = api.get(repo, "/git/blobs/" + sha)
        require(blob.get("sha") == sha and blob.get("encoding") == "base64", "plan blob identity")
        raw = base64.b64decode("".join(blob["content"].split()), validate=True)
        require(len(raw) == size and hashlib.sha1(
            b"blob " + str(size).encode() + b"\0" + raw).hexdigest() == sha, "plan bytes mismatch")
        count = 0
        for number, line in enumerate(raw.decode("utf-8").splitlines(), 1):
            m = re.match(r"^\s*[-*+]\s+\[ \]\s+(.{1,1000})$", line)
            if not m:
                continue
            count += 1
            if count > 30:
                break
            item = digest(m.group(1).strip().encode())
            yield finding(repo, "plan", [path, item],
                          f"Review an unchecked planning item in {repo}/{path} (item SHA256 {item}).",
                          "low", {"path": path, "line": number, "blob": sha, "item_sha256": item})


LOG_PATTERNS = {
    "fatal": re.compile(rb"\b(?:fatal|panic)\b", re.I),
    "exception": re.compile(rb"\b(?:uncaught exception|unhandled rejection|traceback)\b", re.I),
    "error": re.compile(rb"(?:\blevel[=: ]+[\"']?error\b|\berror[ :]+)", re.I),
    "http-5xx": re.compile(rb"\b(?:status(?:_code)?[=: ]+|HTTP/\d(?:\.\d)?\s+|HTTP\s+)5\d\d\b", re.I)
}


def capture_logs(command):
    """Bound read size and time; terminate only our own log reader."""
    data = bytearray()
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          stdin=subprocess.DEVNULL) as proc:
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(proc.stdout, selectors.EVENT_READ)
                deadline = time.monotonic() + 12
                while True:
                    remaining = deadline - time.monotonic()
                    require(remaining > 0 and selector.select(remaining), "log reader deadline")
                    chunk = os.read(proc.stdout.fileno(), min(16384, MAX_LOG + 1 - len(data)))
                    if not chunk:
                        break
                    data.extend(chunk)
                    require(len(data) <= MAX_LOG, "log reader byte limit")
            require(proc.wait(timeout=3) == 0, "log source unavailable")
            return bytes(data)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()


def service_errors(repo, source, read_logs=capture_logs):
    for kind, names in (("container", source["containers"]), ("service", source["units"])):
        for name in names:
            if kind == "container":
                command = ["docker", "logs", "--since", "45m", "--tail", "200", name]
            else:
                command = ["journalctl", "--unit", name, "--since", "45 minutes ago",
                           "--lines", "200", "--output", "cat", "--no-pager"]
            try:
                raw = read_logs(command)
                require(type(raw) is bytes and len(raw) <= MAX_LOG, "log bound")
            except (OSError, ValueError, subprocess.SubprocessError):
                yield {"unavailable": kind + ":" + name}
                continue
            counts = collections.Counter()
            for line in raw.splitlines():
                for label, pattern in LOG_PATTERNS.items():
                    if pattern.search(line):
                        counts[label] += 1
            for label, count in sorted(counts.items()):
                yield finding(repo, "server", [kind, name, label],
                              f"Investigate recurring {label} indicators in approved {kind} {name} for {repo}.",
                              "high", {"type": kind, "name": name, "category": label, "observations": count})


def scan(config, api, read_logs=capture_logs, *, heads=None):
    config = parse_config(config)
    output, unavailable = {}, []
    for source in config["sources"]:
        repo = source["repository"]
        for label, fn in (
            ("issues", lambda: issues(api, repo)),
            ("ci", lambda: failed_ci(api, repo, heads)),
            ("plans", lambda: documents(api, repo)),
            ("server", lambda: service_errors(repo, source, read_logs))
        ):
            try:
                # Do not accept a partially malformed remote source page.
                rows = list(fn())
                for row in rows:
                    if "unavailable" in row:
                        unavailable.append(repo + ":" + row["unavailable"])
                    else:
                        output.setdefault(row["request"], row)
            except (ValueError, TypeError, KeyError, AttributeError, OSError, http.client.HTTPException):
                unavailable.append(repo + ":" + label)
    return sorted(output.values(), key=lambda row: (
        {"high":0, "normal":1, "low":2}[row["priority"]], row["request"]
    )), unavailable


def discover_parent(database, policy_path, source):
    """Read-only parent binding; refuse unapproved or changed scope."""
    policy = json.loads(Path(policy_path).read_text())
    with sqlite3.connect(Path(database).resolve(strict=True).as_uri() + "?mode=ro", uri=True, timeout=10) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        rows = db.execute("SELECT id,request,source,digest FROM tasks WHERE request=? COLLATE BINARY",
                          (source["parent_request"],)).fetchall()
        require(len(rows) == 1, "exact discovery parent required")
        row = dict(rows[0])
        allowed = policy.get(row["id"])
        require(type(allowed) is dict and (row["source"], row["digest"]) ==
                (allowed.get("source"), allowed.get("digest")), "discovery parent outside approved policy")
        require(digest(encode(row).encode()) == source["parent_scope_sha256"], "discovery parent changed")
        return row


def triage_existing(database, bindings, rows, heads):
    """Report current-evidence eligibility; never approve, close or execute tasks."""
    observed = {row["request"]: row for row in rows}
    result = []
    by_parent = {p["id"]: repo for repo, (_, p) in bindings.items()}
    with sqlite3.connect(Path(database).resolve().as_uri() + "?mode=ro", uri=True, timeout=10) as db:
        db.execute("PRAGMA query_only=ON")
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='owner_followups'").fetchone():
            return result, False
        slots = ",".join("?" for _ in by_parent)
        pending = db.execute(
            "SELECT t.request,t.status,t.instruction,f.parent_id FROM tasks t "
            "JOIN owner_followups f ON f.task_id=t.id WHERE t.status='paused' "
            "AND t.request LIKE 'ibis-discovery-%' AND f.parent_id IN (" + slots + ") "
            "ORDER BY t.request LIMIT ?", (*by_parent, MAX_TRIAGE + 1)).fetchall()
        for task, status, instruction, parent in pending[:MAX_TRIAGE]:
            repo = by_parent.get(parent)
            if repo is None or type(task) is not str or not re.fullmatch(r"ibis-discovery-[a-f0-9]{64}", task):
                continue
            decision = "not_seen_in_bounded_scan"
            if task in observed and observed[task]["repository"] == repo:
                decision = "needs_independent_verification"
            elif type(instruction) is str:
                m = re.fullmatch(r"Investigate failed main CI workflow ([0-9]+) at "
                                 + re.escape(repo) + r" commit ([a-f0-9]{40})\.", instruction)
                if m and len(m.group(1)) <= 19 and repo in heads:
                    workflow, head = int(m.group(1)), m.group(2)
                    if positive(workflow) and task == finding(repo, "ci", [workflow, head],
                                                              "", "high", {})["request"]:
                        decision = ("historical_ci_head" if head != heads[repo]
                                    else "current_ci_failure_not_observed")
            result.append({"request": task, "repository": repo, "state": status,
                           "decision": decision, "execution_authorized": False})
    return result, len(pending) > MAX_TRIAGE


def intake(config, api, database, policy_path, create_followup, *, write=False, permitted=None, read_logs=capture_logs):
    """Only create paused ordinary owner followups through existing validation."""
    config = parse_config(config)
    require(not write or callable(permitted) and permitted(), "explicit intake permission required")
    bindings = {s["repository"]: (s, discover_parent(database, policy_path, s)) for s in config["sources"]}
    heads = {}
    rows, unavailable = scan(config, api, read_logs, heads=heads)
    triage, triage_truncated = triage_existing(database, bindings, rows, heads)
    created, existing = [], []
    with sqlite3.connect(Path(database).resolve().as_uri() + "?mode=ro", uri=True, timeout=10) as db:
        db.execute("PRAGMA query_only=ON")
        known = {r[0] for r in db.execute("SELECT request FROM tasks")}
    for row in rows:
        request = row["request"]
        if request in known:
            existing.append(request)
            continue
        if not write or len(created) >= config["max_new"]:
            continue
        require(permitted(), "intake paused or scope changed")
        source, parent = bindings[row["repository"]]
        require(discover_parent(database, policy_path, source) == parent, "discovery parent changed")
        result = create_followup(database, policy_path, request=request, parent_request=parent["request"],
                                 instruction=row["instruction"], acceptance=ACCEPTANCE,
                                 priority=row["priority"], start_paused=True,
                                 expected_parent_scope_sha256=source["parent_scope_sha256"])
        if result["outcome"] == "created":
            require(result["task"]["status"] == "paused", "intake must start paused")
            created.append(request)
        else:
            existing.append(request)
    return {"findings": rows, "unavailable_sources": unavailable, "created": created,
            "existing": existing, "triage": triage, "triage_truncated": triage_truncated,
            "current_ci_heads": heads,
            "preview_only": not write,
            "inference_requests": 0, "deployment_authorized": False}
