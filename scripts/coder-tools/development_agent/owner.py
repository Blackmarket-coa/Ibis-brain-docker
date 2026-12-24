"""Staged owner-to-development bridge. Only a trusted authenticated host may call it.
No HTTP endpoint, model invocation, repository write, merge or deployment.
The owner database and the per-plan scheduler directory must be private trusted paths.
The approval policy is a version-pinned static file; updates require quiescing the supervisor.
"""
import contextlib
import json
import pathlib
import re
import sqlite3

from .contracts import validate_graph, publication_index, development_status
from .scheduler import Scheduler, encode, digest


def payload_hash(payload):
    # Same canonical serialization as scripts/followups.py. Fields in the
    # owner identity are strings; reject nonfinite values when encoding.
    return digest(encode(payload).encode())


class OwnerDevelopment:
    def __init__(self, database, policy_file, scheduler_dir):
        self.database = pathlib.Path(database).resolve(strict=True)
        self.policy = pathlib.Path(policy_file).resolve(strict=True)
        self.directory = pathlib.Path(scheduler_dir).resolve(strict=True)
        if not self.database.is_file() or not self.policy.is_file() or not self.directory.is_dir():
            raise ValueError("private staging paths required")

    @contextlib.contextmanager
    def _transaction(self):
        db = sqlite3.connect(self.database.as_uri() + "?mode=rw", uri=True, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS owner_development_plans
                       (request TEXT PRIMARY KEY, approval TEXT NOT NULL, plan TEXT NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS owner_development_reviews
                       (request TEXT PRIMARY KEY, review TEXT NOT NULL)""")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def _owner(self, db, request):
        if type(request) is not str or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,119}", request):
            raise ValueError("request")
        raw = self.policy.read_bytes()
        policy = json.loads(raw)
        found = db.execute("SELECT * FROM tasks WHERE request=? COLLATE BINARY", (request,)).fetchall()
        if len(found) != 1:
            raise ValueError("exact owner request required")
        row = dict(found[0])
        meta = db.execute("SELECT * FROM owner_followups WHERE task_id=?", (row["id"],)).fetchone()
        execution = db.execute("SELECT * FROM owner_execution WHERE task_id=?", (row["id"],)).fetchone()
        if not meta or not execution or execution["profile"] is not None:
            raise ValueError("only ordinary owner followups; existing execution profiles remain separate")
        parent = db.execute("SELECT * FROM tasks WHERE id=?", (meta["parent_id"],)).fetchone()
        allowed = policy.get(meta["parent_id"])
        if not parent or type(allowed) is not dict:
            raise ValueError("parent scope")
        if (row["source"], row["digest"]) != (parent["source"], parent["digest"]) or (parent["source"], parent["digest"]) != (allowed.get("source"), allowed.get("digest")):
            raise ValueError("source changed")
        payload = {k: row[k] for k in ("request", "instruction", "acceptance", "source", "digest")}
        payload.update(parent_id=meta["parent_id"], priority=meta["priority"])
        if payload_hash(payload) != meta["payload_digest"]:
            raise ValueError("changed owner task")
        # Priority is mutable through the legitimate owner control path, and is
        # intentionally not a plan identity field. Instruction/acceptance are.
        identity = {k: row[k] for k in ("id", "request", "instruction", "acceptance", "source", "digest")}
        identity["parent_id"] = meta["parent_id"]
        return row, identity, digest(raw)

    @staticmethod
    def approval(identity, policy_sha, tasks, capacity):
        """Trusted host constructs/signs off this complete binding, never a model."""
        if (not validate_graph(tasks) or type(capacity) is not int or capacity not in (1, 2)
                or any(len(t["writes"]) != 1 for t in tasks)
                or len({t["writes"][0] for t in tasks}) != len(tasks)):
            raise ValueError("invalid or overlapping approved write scope")
        return {"owner_identity_sha256": digest(encode(identity).encode()),
                "policy_sha256": policy_sha,
                "plan_sha256": digest(encode({"tasks": tasks, "capacity": capacity}).encode())}

    def register(self, request, tasks, capacity, approval):
        with self._transaction() as db:
            row, identity, policy_sha = self._owner(db, request)
            if row["status"] != "queued" or type(approval) is not dict or approval != self.approval(identity, policy_sha, tasks, capacity):
                raise ValueError("queued owner and exact trusted approval required")
            plan = encode({"tasks": tasks, "capacity": capacity})
            frozen = encode(approval)
            old = db.execute("SELECT * FROM owner_development_plans WHERE request=?", (request,)).fetchone()
            if old:
                if (old["approval"], old["plan"]) != (frozen, plan):
                    raise ValueError("frozen owner plan mismatch")
                return False
            db.execute("INSERT INTO owner_development_plans VALUES(?,?,?)", (request, frozen, plan))
            return True

    def _open(self, db, request, allowed):
        row, identity, policy_sha = self._owner(db, request)
        if row["status"] not in allowed:
            raise ValueError("owner state does not permit action")
        rec = db.execute("SELECT * FROM owner_development_plans WHERE request=?", (request,)).fetchone()
        if rec is None:
            raise ValueError("no approved development plan")
        plan = json.loads(rec["plan"])
        if json.loads(rec["approval"]) != self.approval(identity, policy_sha, plan["tasks"], plan["capacity"]):
            raise ValueError("owner identity or approval policy changed")
        filename = digest(encode({"identity": identity, "approval": json.loads(rec["approval"])}).encode()) + ".sqlite"
        path = self.directory / filename
        if path.is_symlink():
            raise ValueError("scheduler path")
        return row, plan, Scheduler(path, plan["tasks"], plan["capacity"]), json.loads(rec["approval"])

    def claim_next(self, request):
        # Keep the owner write lock through reservation/claim, so owner controls
        # cannot race this decision. A claimed wave is resumed, never relaunched.
        with self._transaction() as db:
            row, plan, scheduler, approval = self._open(db, request, {"queued"})
            wave = scheduler.reserve()
            if wave is None:
                return {"wave": None, "new_claim": False}
            fresh = scheduler.claim(wave["id"])
            return {"wave": scheduler.snapshot()["active"], "new_claim": fresh}

    def launch_claim(self, request, wave, launch):
        """Recheck owner authority immediately before a trusted nonblocking launch.

        The callback must not re-enter the owner ledger, or wait for inference.
        Only the controller that received new_claim may call this method. The
        claim persists even if delivery is uncertain; never relaunch it blindly.
        """
        with self._transaction() as db:
            _, _, scheduler, _ = self._open(db, request, {"queued"})
            if not scheduler.mark_launch(wave):
                raise ValueError("launch permission already consumed")
            return launch()

    def settle(self, request, wave, records):
        with self._transaction() as db:
            _, _, scheduler, _ = self._open(db, request, {"queued"})
            return scheduler.settle(wave, records)

    def _view(self, row, plan, scheduler):
        state = scheduler.snapshot()
        publications = scheduler.publications()
        entries = [{"task": p["task"], "path": p["identity"]["receipt"]["changed_paths"][0],
                    "sha256": p["artifact_sha"]} for p in publications]
        return {"owner_status": row["status"], "tasks": development_status(
            [t["id"] for t in plan["tasks"]], state["verified"], state["failed"],
            (state["active"] or {}).get("tasks", []), state["attempts"]),
                "publication_index": publication_index(entries), "publications": publications}

    def view(self, request):
        with self._transaction() as db:
            row, plan, scheduler, _ = self._open(db, request, {"queued", "paused", "cancelled", "awaiting_review"})
            return self._view(row, plan, scheduler)

    def active_wave(self, request):
        """Read the exact claimed wave for trusted pause/cancellation handling."""
        with self._transaction() as db:
            _, _, scheduler, _ = self._open(db, request, {"queued", "paused", "cancelled", "awaiting_review"})
            return scheduler.snapshot()["active"]

    def reconcile_review(self, request):
        """Idempotently hand off verified artifacts to owner review, not deployment.
        A crash after scheduler commit leaves a queued task; retry reconciliation.
        Owner pause/cancel or changed approval blocks the handoff.
        """
        with self._transaction() as db:
            row, plan, scheduler, approval = self._open(db, request, {"queued", "awaiting_review"})
            view = self._view(row, plan, scheduler)
            if not all(v["state"] == "verified" for v in view["tasks"].values()):
                raise ValueError("incomplete verified plan")
            if len(view["publication_index"]) != len(plan["tasks"]):
                raise ValueError("incomplete publication index")
            receipt = {"request": request, "owner_task_id": row["id"], "approval": approval,
                       "publication_index": view["publication_index"], "publications": view["publications"],
                       "disposition": "awaiting_owner_review", "deployment_authorized": False}
            serialized = encode(receipt)
            old = db.execute("SELECT review FROM owner_development_reviews WHERE request=?", (request,)).fetchone()
            if old:
                if row["status"] != "awaiting_review" or old["review"] != serialized:
                    raise ValueError("review receipt conflict")
                return receipt
            if row["status"] != "queued":
                raise ValueError("missing prior review receipt")
            db.execute("INSERT INTO owner_development_reviews VALUES(?,?)", (request, serialized))
            changed = db.execute("UPDATE tasks SET status='awaiting_review' WHERE id=? AND status='queued'", (row["id"],))
            if changed.rowcount != 1:
                raise ValueError("owner state changed")
            return receipt

    def review_artifact(self, request, path):
        """Read exact review-bound bytes; never writes them or authorizes release."""
        with self._transaction() as db:
            _, plan, scheduler, approval = self._open(db, request, {"awaiting_review"})
            saved = db.execute("SELECT review FROM owner_development_reviews WHERE request=?", (request,)).fetchone()
            if not saved or type(path) is not str:
                raise ValueError("no review artifact")
            review = json.loads(saved["review"])
            if review["approval"] != approval or path not in review["publication_index"]:
                raise ValueError("unapproved review artifact")
            matches = [t["id"] for t in plan["tasks"] if t["writes"] == [path]]
            if len(matches) != 1:
                raise ValueError("ambiguous artifact")
            with scheduler.transaction() as state:
                row = state.execute("SELECT artifact FROM outbox WHERE task=?", (matches[0],)).fetchone()
            if not row or digest(row[0]) != review["publication_index"][path]:
                raise ValueError("artifact digest changed")
            return row[0]
