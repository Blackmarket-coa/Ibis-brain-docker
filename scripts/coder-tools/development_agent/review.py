"""Read-only projection of approved development records and exact review bytes."""
import base64
import contextlib
import hashlib
import json
import pathlib
import re
import sqlite3
from urllib.parse import urlencode
from urllib.request import Request

from .contracts import development_status, publication_index, receipt_matches
from .owner import OwnerDevelopment
from .scheduler import digest, encode

MAX_ARTIFACT = 2**20  # Same limit as Scheduler.settle.
MAX_REPLY = 1500000
STATES = {"queued", "paused", "cancelled", "awaiting_review"}


class Conflict(ValueError):
    """A request is absent, no longer in scope, or not in a retrievable state."""


class ResponseError(ValueError):
    """The upstream response does not match the exact requested projection."""


@contextlib.contextmanager
def read_snapshot(path):
    # No CREATE, schema upgrades, write locks or immutable/stale WAL reads.
    # SQLite may use shared-memory sidecars; never open the owner DB read-write.
    path = pathlib.Path(path)
    if path.is_symlink() or not path.is_file():
        raise Conflict("missing or unsafe database")
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=15)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        yield db
    finally:
        db.close()


def _table(db, name):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


class DevelopmentReviewReader:
    """Trust the same owner identity/policy and immutable plan as the controller.

    The directory is an operator-configured private path, never a query input.
    Owner snapshot is held while taking the scheduler snapshot. A review must
    be complete and match the saved handoff before exposing any artifact.
    """
    def __init__(self, database, policy, directory):
        self.owner = OwnerDevelopment(database, policy, directory)

    def _read(self, request, requested_path=None):
        with read_snapshot(self.owner.database) as db:
            if not _table(db, "owner_development_plans") or not _table(db, "owner_development_reviews"):
                raise Conflict("development not registered")
            row, identity, policy_sha = self.owner._owner(db, request)
            if row["status"] not in STATES:
                raise Conflict("owner state")
            rec = db.execute("SELECT approval,plan FROM owner_development_plans WHERE request=?", (request,)).fetchone()
            if rec is None:
                raise Conflict("development not registered")
            plan, approval = json.loads(rec["plan"]), json.loads(rec["approval"])
            if set(plan) != {"tasks", "capacity"} or approval != self.owner.approval(identity, policy_sha, plan["tasks"], plan["capacity"]):
                raise Conflict("changed plan or approval")
            tasks = plan["tasks"]
            ids = [t["id"] for t in tasks]
            saved = db.execute("SELECT review FROM owner_development_reviews WHERE request=?", (request,)).fetchone()
            filename = digest(encode({"identity": identity, "approval": approval}).encode()) + ".sqlite"
            path = self.owner.directory / filename
            if path.is_symlink():
                raise Conflict("scheduler path")
            status = {"request": request, "owner_status": row["status"], "deployment_authorized": False,
                      "publication_index": {}, "scheduler_initialized": path.is_file()}
            if not path.exists():
                if saved or row["status"] == "awaiting_review" or requested_path is not None:
                    raise Conflict("review is not available")
                status["tasks"] = development_status(ids, [], [], [], {})
                return status, None
            with read_snapshot(path) as scheduler:
                frozen = scheduler.execute("SELECT config,value FROM state WHERE id=1").fetchone()
                if frozen is None or frozen["config"] != encode({**plan, "after_failed": {}}):
                    raise Conflict("changed scheduler configuration")
                state = json.loads(frozen["value"])
                status["tasks"] = development_status(ids, state["verified"], state["failed"],
                    (state["active"] or {}).get("tasks", []), state["attempts"])
                if row["status"] != "awaiting_review":
                    if requested_path is not None:
                        raise Conflict("review is not available")
                    # No partially verified paths, response content or leases.
                    return status, None
                if not saved or any(v["state"] != "verified" for v in status["tasks"].values()):
                    raise Conflict("incomplete handoff")
                by = {t["id"]:t for t in tasks}
                publications, entries, selected = [], [], None
                for result in scheduler.execute("SELECT task,wave,response,artifact,identity FROM outbox ORDER BY wave,task"):
                    n, wave, response, artifact, binding_raw = result
                    binding = json.loads(binding_raw)
                    if n not in by or type(response) is not bytes or type(artifact) is not bytes or not 0 < len(artifact) <= MAX_ARTIFACT or not 0 < len(response) <= MAX_ARTIFACT:
                        raise Conflict("invalid publication")
                    receipt = binding["receipt"]
                    artifact_sha, response_sha = digest(artifact), digest(response)
                    if (binding["response_sha"] != response_sha or receipt["artifact_sha"] != artifact_sha
                            or receipt["changed_paths"] != by[n]["writes"] or receipt["attempt"] != state["attempts"][n]
                            or not receipt_matches(by[n], receipt, {k:receipt[k] for k in ("attempt", "lease", "artifact_sha")})):
                        raise Conflict("changed publication")
                    file_path = by[n]["writes"][0]
                    entries.append({"task":n, "path":file_path, "sha256":artifact_sha})
                    publications.append({"task":n, "wave":wave, "response_sha":response_sha,
                                         "artifact_sha":artifact_sha, "identity":binding})
                    if requested_path == file_path:
                        selected = artifact
                index = publication_index(entries)
                expected = {"request": request, "owner_task_id":row["id"], "approval":approval,
                            "publication_index":index, "publications":publications,
                            "disposition":"awaiting_owner_review", "deployment_authorized":False}
                if {e["task"] for e in entries} != set(ids) or saved["review"] != encode(expected):
                    raise Conflict("review receipt conflict")
                status["publication_index"] = index
                if requested_path is not None and selected is None:
                    raise Conflict("unapproved artifact")
                return status, selected

    def status(self, request):
        return self._read(request)[0]

    def artifact(self, request, path):
        if not valid_path(path):
            raise Conflict("unapproved artifact")
        _, raw = self._read(request, path)
        return {"request":request, "path":path, "sha256":digest(raw),
                "content_base64":base64.b64encode(raw).decode("ascii"), "deployment_authorized":False}


def valid_path(path):
    return (type(path) is str and 1 <= len(path) <= 240 and re.fullmatch(r"[a-zA-Z0-9_./-]+", path)
            and all(part not in ("", ".", "..") for part in path.split("/")))


def sha256(value):
    return type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ResponseError("duplicate field")
        result[key] = value
    return result


def validate_reply(route, params, raw):
    """Reject excess, nested private fields and identity/digest mismatches."""
    if type(raw) is not bytes or len(raw) > MAX_REPLY:
        raise ResponseError("reply size")
    try:
        value = json.loads(raw, object_pairs_hook=_unique)
        if type(value) is not dict or value.get("request") != params["request_name"] or value.get("deployment_authorized") is not False:
            raise ResponseError("reply identity")
        if route == "artifact":
            if set(value) != {"request","path","sha256","content_base64","deployment_authorized"} or value["path"] != params["path"] or not valid_path(value["path"]) or not sha256(value["sha256"]):
                raise ResponseError("artifact binding")
            data = base64.b64decode(value["content_base64"], validate=True)
            if not 0 < len(data) <= MAX_ARTIFACT or hashlib.sha256(data).hexdigest() != value["sha256"]:
                raise ResponseError("artifact digest")
        elif route == "status":
            if set(value) != {"request","owner_status","tasks","publication_index","scheduler_initialized","deployment_authorized"} or value["owner_status"] not in STATES or type(value["scheduler_initialized"]) is not bool:
                raise ResponseError("status shape")
            tasks, index = value["tasks"], value["publication_index"]
            if type(tasks) is not dict or not 1 <= len(tasks) <= 32 or type(index) is not dict or len(index) > len(tasks):
                raise ResponseError("status bounds")
            for n, t in tasks.items():
                if not re.fullmatch(r"[a-zA-Z0-9_-]{1,32}", n) or type(t) is not dict or set(t) != {"state","attempts"} or type(t["attempts"]) is not int or not 0 <= t["attempts"] <= 2 or t["state"] not in {"pending","running","verified","failed","retry"}:
                    raise ResponseError("task shape")
                if (t["state"] == "pending") != (t["attempts"] == 0):
                    raise ResponseError("task attempts")
            if not all(valid_path(p) and sha256(d) for p,d in index.items()):
                raise ResponseError("index binding")
            if value["owner_status"] == "awaiting_review":
                if not value["scheduler_initialized"] or len(index) != len(tasks) or any(t["state"] != "verified" for t in tasks.values()):
                    raise ResponseError("incomplete review")
            elif index:
                raise ResponseError("premature publication index")
            if not value["scheduler_initialized"] and any(t["state"] != "pending" for t in tasks.values()):
                raise ResponseError("uninitialized scheduler")
        else:
            raise ResponseError("unknown route")
        return value
    except (ValueError, TypeError, KeyError) as exc:
        raise ResponseError("invalid reply") from exc


def fetch_review(route, params, opener, key_file):
    """Only contact the fixed trusted writer. Caller supplies no-proxy/no-redirect opener."""
    if route not in {"status", "artifact"} or set(params) != ({"request_name"} if route == "status" else {"request_name", "path"}):
        raise ResponseError("unknown route")
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,119}", params["request_name"]) or (route == "artifact" and not valid_path(params["path"])):
        raise Conflict("invalid request")
    key = key_file.read_text().strip()
    if not key:
        raise OSError("writer key empty")
    request = Request("http://ibis-followup-writer:8091/development/" + route + "?" + urlencode(params),
                      headers={"Authorization": "Bearer " + key})
    with opener.open(request, timeout=15) as response:
        raw = response.read(MAX_REPLY + 1)
    return validate_reply(route, params, raw)
