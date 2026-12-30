"""Owner-opt-in local FBM log indicators.

Unknown deployment provenance is deliberately not repaired or admitted. Read
only the approved app containers, hold raw log bytes in memory, retain fixed
indicator counts and exact local container/image identities, never raw logs.
"""
import collections
from datetime import datetime
import json
from pathlib import Path
import re
import subprocess
import time

from .discovery import NAME, LOG_PATTERNS, MAX_LOG, capture_logs
from .draft_publisher import REPO
from .fedora import read, seal
from .local_git_source import trusted
from .prepared import require
from .scheduler import digest, encode

APPROVAL = Path("/etc/ibis-fbm-live-observe.json")
DIRECTORY = "local-live-observe-v1"
ROLES = ("backend", "storefront", "vendor-panel", "admin-panel")
WINDOW = 900
TAIL = 200
DOCKER = ("/usr/bin/docker", "--host", "unix:///var/run/docker.sock")
HEX = re.compile(r"[0-9a-f]{64}")
IMAGE = re.compile(r"sha256:[0-9a-f]{64}")
START = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?Z")
FORMAT = "\t".join(("{{json .Id}}", "{{json .Image}}", "{{json .Name}}",
    "{{json .State.Running}}", "{{json .State.StartedAt}}", "{{json .RestartCount}}",
    '{{json (index .Config.Labels "com.docker.compose.project")}}',
    '{{json (index .Config.Labels "com.docker.compose.service")}}'))


def validate_approval(value):
    require(type(value) is dict and set(value) == {"schema", "repository", "project", "containers"}
            and type(value["schema"]) is int and value["schema"] == 1
            and value["repository"] == REPO and type(value["project"]) is str
            and NAME.fullmatch(value["project"]), "live observation approval schema")
    names = value["containers"]
    require(type(names) is dict and 1 <= len(names) <= len(ROLES)
            and set(names) <= set(ROLES)
            and all(type(n) is str and NAME.fullmatch(n) for n in names.values())
            and len(set(names.values())) == len(names), "exact approved application containers required")
    return value


def approved(path=APPROVAL, uid=0):
    path = Path(path)
    if not path.exists() and not path.is_symlink():
        return None
    trusted(path.parent, uid, True)
    trusted(path, uid)
    def pairs(items):
        data = {}
        for k, v in items:
            require(k not in data, "duplicate live observation approval key")
            data[k] = v
        return data
    return validate_approval(json.loads(read(path, 4096), object_pairs_hook=pairs))


def identity(project, role, name, reader):
    raw = reader([*DOCKER, "inspect", "--type", "container", "--format", FORMAT, name])
    require(type(raw) is bytes and len(raw) <= 4096, "container identity bound")
    fields = raw.rstrip(b"\n").split(b"\t")
    require(len(fields) == 8, "exact container identity")
    cid, image, actual, running, started, restarts, p, s = map(json.loads, fields)
    require(type(cid) is str and HEX.fullmatch(cid) and type(image) is str and IMAGE.fullmatch(image)
            and actual == "/" + name and running is True
            and type(started) is str and START.fullmatch(started)
            and type(restarts) is int and 0 <= restarts < 2**31
            and p == project and s == role, "approved running application identity")
    return {"container_id": cid, "image": image, "started_at": started, "restart_count": restarts}


def count(raw):
    require(type(raw) is bytes and len(raw) <= MAX_LOG, "log observation byte bound")
    lines = raw.splitlines()
    counts = collections.Counter()
    for line in lines:
        for key, pattern in LOG_PATTERNS.items():
            if pattern.search(line):
                counts[key] += 1
    return {"sample_lines": len(lines), "indicators": dict(sorted(counts.items()))}


def observe(record, end, current, reader):
    observations = []
    for role, name in sorted(record["containers"].items()):
        current()
        try:
            before = identity(record["project"], role, name, reader)
            require(datetime.fromisoformat(before["started_at"].replace("Z","+00:00")).timestamp()
                    <= end-WINDOW, "container did not span sample window")
            raw = reader([*DOCKER, "logs", "--since", str(end-WINDOW), "--until", str(end),
                          "--tail", str(TAIL), before["container_id"]])
            counts = count(raw)
            del raw
            after = identity(record["project"], role, name, reader)
            require(before == after, "container changed during observation")
        except (ValueError, TypeError, OSError, subprocess.SubprocessError):
            # No exception text, remote strings, raw log, command stderr or
            # partially collected evidence may escape a failed observation.
            observations.append({"role": role, "state": "deferred"})
        else:
            observations.append({"role": role, "state": "observed", **before, **counts})
        current()
    return observations


def public_summary(summary):
    """Only fixed labels and counters; no IDs, revisions or raw log content."""
    return {**summary, "observations": [
        {k: row[k] for k in ("role", "state", "sample_lines", "indicators") if k in row}
        for row in summary["observations"]]}


def poll(state, private_dir, current, *, approval_reader=approved, reader=capture_logs, now=None):
    """One intent per completed time bucket, no replay, no admission."""
    record = approval_reader()
    if record is None:
        return None
    validate_approval(record)
    end = int(time.time() if now is None else now) // WINDOW * WINDOW
    require(end >= WINDOW, "live observation time")
    root = state / DIRECTORY
    private_dir(root)
    directory = root / str(end)
    private_dir(directory)
    for name in ("intent.json", "summary.json"):
        path = directory / name
        if path.exists() or path.is_symlink():
            return None

    def unchanged():
        current()
        require(approval_reader() == record, "live observation approval changed")

    unchanged()
    seal(directory / "intent.json", {"window_end": end, "approval_sha256": digest(encode(record).encode())})
    observations = observe(record, end, unchanged, reader)
    unchanged()
    summary = {
        "stage": "BF", "state": "local_live_errors_observed", "window_end": end,
        "window_seconds": WINDOW, "tail_limit": TAIL, "sample_is_complete": False,
        "source_provenance": "unverified", "repair_authorized": False,
        "observations": observations, "verified_repairs": 0, "model_requests": 0,
        "github_writes": False, "production_modified": False, "queue_modified": False,
        "deployment_authorized": False,
    }
    seal(directory / "summary.json", summary)
    return public_summary(summary)
