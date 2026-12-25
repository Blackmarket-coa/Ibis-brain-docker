"""Trusted, explicitly authorized admission of one independently prepared discovery item.

The owner plan, pack identity and paused -> queued transition commit together.
No discovery signal, remote prose, or model output can authorize an action.
"""
from .discovery import ACCEPTANCE, discover_parent
from .prepared import require
from .scheduler import digest, encode

def admission(work, source, signal, *, allow_new):
    """Check the exact prepared pack and parent; replay never resumes a paused task."""
    request = signal["request"]
    require(work.pack["request"] == request and signal["repository"] == source["repository"],
            "discovery request or repository mismatch")
    work._ready(request)
    owner = work.owner
    parent = discover_parent(owner.database, owner.policy, source)
    with owner._transaction() as db:
        row, identity, policy = owner._owner(db, request)
        require(identity["parent_id"] == parent["id"] and row["instruction"] == signal["instruction"]
                and row["acceptance"] == ACCEPTANCE, "exact discovery task required")
        # Recheck the parent inside the same write transaction.
        p = db.execute("SELECT id,request,source,digest FROM tasks WHERE id=?", (parent["id"],)).fetchone()
        require(dict(p) == parent and digest(encode(dict(p)).encode()) == source["parent_scope_sha256"],
                "discovery parent changed")
        execution = db.execute("SELECT profile,initial_paused FROM owner_execution WHERE task_id=?",
                               (row["id"],)).fetchone()
        require(execution is not None and execution["profile"] is None and execution["initial_paused"] == 1,
                "only initially paused ordinary discovery work")
        approval = owner.approval(identity, policy, work.plan["tasks"], work.plan["capacity"])
        plan, approved = encode(work.plan), encode(approval)
        binding = encode({"pack_sha256":work.pin, "approval":approval, "base_commit":work.pack["base_commit"],
                          "deployment_authorized":False, "repository":source["repository"]})
        db.execute("""CREATE TABLE IF NOT EXISTS owner_development_admissions
                    (request TEXT PRIMARY KEY, binding TEXT NOT NULL)""")
        old = db.execute("SELECT binding FROM owner_development_admissions WHERE request=?", (request,)).fetchone()
        registered = db.execute("SELECT approval,plan FROM owner_development_plans WHERE request=?", (request,)).fetchone()
        if old is not None:
            require(old["binding"] == binding and registered is not None
                    and (registered["approval"],registered["plan"]) == (approved,plan),
                    "admission replay identity changed")
            return {"created":False, "owner_status":row["status"]}
        require(allow_new is True and registered is None and row["status"] == "paused",
                "explicit approval and fresh paused task required")
        # Never replace an existing plan or auto-resume a previously admitted request.
        db.execute("INSERT INTO owner_development_plans VALUES(?,?,?)", (request,approved,plan))
        db.execute("INSERT INTO owner_development_admissions VALUES(?,?)", (request,binding))
        require(db.execute("UPDATE tasks SET status='queued' WHERE id=? AND status='paused'", (row["id"],)).rowcount == 1,
                "owner task changed")
        require(digest(owner.policy.read_bytes()) == policy, "owner policy changed")
        return {"created":True, "owner_status":"queued"}
