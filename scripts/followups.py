import hashlib
import json
from pathlib import Path
import re
import sqlite3
from uuid import uuid4

PROFILES = {"fbm_mobile_version"}
FBM_PARENT = "fbm-storefront-region-routing-001"
MOBILE_INSTRUCTION = "Check current FBM main's mobile version script with the trusted nine-test suite; repair a reproduced failure in an isolated workspace if needed."
MOBILE_ACCEPTANCE = "Cite the checked commit and test receipts. If tests pass, report no edit needed. Otherwise save a scoped patch that passes all nine tests awaiting review. Do not push, merge or deploy."


def schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS owner_execution (
        task_id TEXT PRIMARY KEY, profile TEXT, initial_paused INTEGER NOT NULL,
        initial_priority TEXT NOT NULL)""")
    db.execute("""INSERT OR IGNORE INTO owner_execution
        SELECT task_id,NULL,0,priority FROM owner_followups""")
    db.execute("""CREATE TABLE IF NOT EXISTS owner_controls (
        control_id TEXT PRIMARY KEY, task_id TEXT NOT NULL, payload TEXT NOT NULL,
        result TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")


def payload_hash(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def create_followup(database, policy_file, *, request, parent_request,
                    instruction, acceptance, priority="normal", execution_profile=None,
                    start_paused=False, expected_parent_scope_sha256=None):
    """Persist an owner follow-up with inherited, approved source evidence."""
    if not isinstance(request, str) or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,119}", request):
        raise ValueError("Request must be a lowercase identifier of 1 to 120 characters")
    if not isinstance(parent_request, str) or not 1 <= len(parent_request) <= 160:
        raise ValueError("Parent request is required")
    if priority not in ("low", "normal", "high", "urgent"):
        raise ValueError("Unsupported priority")
    if (execution_profile is not None and (execution_profile not in PROFILES or parent_request != FBM_PARENT)):
        raise ValueError("Execution profile is outside approved FBM scope")
    if type(start_paused) is not bool:
        raise ValueError("start_paused must be boolean")
    for name, text, maximum in (("instruction", instruction, 8192),
                                ("acceptance", acceptance, 4096)):
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= maximum or "\x00" in text:
            raise ValueError(f"Invalid {name}")
    instruction, acceptance = instruction.strip(), acceptance.strip()
    if execution_profile and (instruction, acceptance) != (MOBILE_INSTRUCTION, MOBILE_ACCEPTANCE):
        raise ValueError("Use the qualified profile's exact instruction and acceptance criteria")
    policy_bytes = Path(policy_file).read_bytes()
    policy = json.loads(policy_bytes)
    db = sqlite3.connect(Path(database).resolve().as_uri() + "?mode=rw", uri=True, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            parents = db.execute("SELECT * FROM tasks WHERE request=? COLLATE BINARY",
                                 (parent_request,)).fetchall()
            if len(parents) != 1 or parents[0]["id"] not in policy:
                raise ValueError("Parent request is outside the approved scope")
            parent = parents[0]
            if expected_parent_scope_sha256 is not None:
                identity = {k: parent[k] for k in ("id", "request", "source", "digest")}
                if expected_parent_scope_sha256 != payload_hash(identity):
                    raise ValueError("Pinned owner parent scope changed")
            allowed = policy[parent["id"]]
            if (parent["source"], parent["digest"]) != (allowed["source"], allowed["digest"]):
                raise ValueError("Parent evidence changed; review required")
            payload = {"request": request, "parent_id": parent["id"],
                       "instruction": instruction, "acceptance": acceptance,
                       "priority": priority, "source": parent["source"], "digest": parent["digest"]}
            payload_digest = hashlib.sha256(json.dumps(
                payload, sort_keys=True, separators=(",", ":")
            ).encode()).hexdigest()
            db.execute("""CREATE TABLE IF NOT EXISTS owner_followups (
                task_id TEXT PRIMARY KEY,
                parent_id TEXT NOT NULL,
                priority TEXT NOT NULL CHECK(priority IN ('low','normal','high','urgent')),
                payload_digest TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")
            schema(db)
            existing = db.execute("SELECT * FROM tasks WHERE request=?", (request,)).fetchone()
            if existing:
                metadata = db.execute("SELECT * FROM owner_followups WHERE task_id=?",
                                      (existing["id"],)).fetchone()
                execution = db.execute("SELECT * FROM owner_execution WHERE task_id=?", (existing["id"],)).fetchone()
                payload["priority"] = metadata["priority"] if metadata else priority
                if (not metadata or not execution or metadata["payload_digest"] != payload_hash(payload)
                        or metadata["parent_id"] != parent["id"]
                        or execution["profile"] != execution_profile
                        or execution["initial_paused"] != int(start_paused)
                        or execution["initial_priority"] != priority
                        or any(existing[name] != payload[name] for name in
                               ("instruction", "acceptance", "source", "digest"))):
                    raise ValueError("Request ID already belongs to a different task")
                outcome = "existing"
                task_id = existing["id"]
            else:
                task_id = str(uuid4())
                db.execute("""INSERT INTO tasks
                    (id,request,instruction,acceptance,source,digest,status)
                    VALUES(?,?,?,?,?,?,?)""",
                    (task_id, request, instruction, acceptance,
                     parent["source"], parent["digest"], "paused" if start_paused else "queued"))
                db.execute("INSERT INTO owner_followups(task_id,parent_id,priority,payload_digest) VALUES(?,?,?,?)",
                           (task_id, parent["id"], priority, payload_digest))
                db.execute("INSERT INTO owner_execution VALUES(?,?,?,?)",
                           (task_id, execution_profile, int(start_paused), priority))
                outcome = "created"
            row = dict(db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone())
            metadata = dict(db.execute("SELECT * FROM owner_followups WHERE task_id=?", (task_id,)).fetchone())
            if Path(policy_file).read_bytes() != policy_bytes:
                raise ValueError("Approval policy changed; retry with current scope")
        return {"outcome": outcome, "task": row, "parent_id": metadata["parent_id"],
                "priority": metadata["priority"], "created_at": metadata["created_at"],
                "execution_profile": execution_profile}
    finally:
        db.close()


def control_followup(database, policy_file, *, request_name, control_id, action, priority=None):
    if not isinstance(control_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,119}", control_id):
        raise ValueError("A stable lowercase control_id is required")
    if action not in ("pause", "resume", "cancel", "retry", "priority"):
        raise ValueError("Unsupported control action")
    if (action == "priority" and priority not in ("low", "normal", "high", "urgent")) or (action != "priority" and priority is not None):
        raise ValueError("priority is required only for the priority action")
    policy_bytes = Path(policy_file).read_bytes()
    policy = json.loads(policy_bytes)
    db = sqlite3.connect(Path(database).resolve().as_uri() + "?mode=rw", uri=True, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            schema(db)
            row = db.execute("SELECT * FROM tasks WHERE request=? COLLATE BINARY", (request_name,)).fetchone()
            metadata = db.execute("SELECT * FROM owner_followups WHERE task_id=?", (row["id"],)).fetchone() if row else None
            if not metadata or metadata["parent_id"] not in policy:
                raise ValueError("Task is outside approved follow-up scope")
            parent = db.execute("SELECT * FROM tasks WHERE id=?", (metadata["parent_id"],)).fetchone()
            allowed = policy[metadata["parent_id"]]
            if not parent or (parent["source"], parent["digest"]) != (allowed["source"], allowed["digest"]) or (row["source"], row["digest"]) != (parent["source"], parent["digest"]):
                raise ValueError("Task or parent evidence changed")
            payload = {k: row[k] for k in ("request", "instruction", "acceptance", "source", "digest")}
            payload.update(parent_id=metadata["parent_id"], priority=metadata["priority"])
            if payload_hash(payload) != metadata["payload_digest"]:
                raise ValueError("Task contents changed")
            encoded = json.dumps(dict(request_name=request_name, action=action, priority=priority), sort_keys=True)
            old = db.execute("SELECT * FROM owner_controls WHERE control_id=?", (control_id,)).fetchone()
            if old:
                if old["payload"] != encoded:
                    raise ValueError("Control ID belongs to a different action")
                return {"outcome": "existing", "applied_result": json.loads(old["result"]), "current_task": dict(row)}
            allowed_states = {"pause": ("queued", "running", "paused"), "resume": ("paused",),
                              "cancel": ("queued", "running", "paused", "blocked", "awaiting_review", "cancelled"),
                              "retry": ("blocked",), "priority": ("queued", "paused", "blocked")}
            if row["status"] not in allowed_states[action]:
                raise ValueError("Action is not permitted in the current task state")
            status = {"pause": "paused", "resume": "queued", "cancel": "cancelled", "retry": "queued"}.get(action, row["status"])
            if action == "priority":
                payload["priority"] = priority
                db.execute("UPDATE owner_followups SET priority=?,payload_digest=? WHERE task_id=?",
                           (priority, payload_hash(payload), row["id"]))
            db.execute("UPDATE tasks SET status=? WHERE id=?", (status, row["id"]))
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='owner_review_attempts'").fetchone():
                db.execute("UPDATE owner_review_attempts SET state=?,lease_until=0 WHERE task_id=? AND state='running'", (status, row["id"]))
            result = {"task_id": row["id"], "request": request_name, "status": status,
                      "priority": priority if action == "priority" else metadata["priority"]}
            db.execute("INSERT INTO owner_controls(control_id,task_id,payload,result) VALUES(?,?,?,?)",
                       (control_id, row["id"], encoded, json.dumps(result, sort_keys=True)))
            if Path(policy_file).read_bytes() != policy_bytes:
                raise ValueError("Approval policy changed")
        return {"outcome": "applied", "applied_result": result}
    finally:
        db.close()
