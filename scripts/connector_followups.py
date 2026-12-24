# IBIS_OWNER_FOLLOWUPS_V2
from pathlib import Path as FollowupPath
from typing import Literal as FollowupLiteral
from urllib.error import HTTPError as FollowupHTTPError, URLError as FollowupURLError
from urllib.request import (Request as FollowupRequest, build_opener as followup_opener,
                            ProxyHandler as FollowupProxy, HTTPRedirectHandler as FollowupRedirect)
from pydantic import BaseModel as FollowupModel, ConfigDict as FollowupConfig, Field as FollowupField


def _followup_table_exists():
    return bool(query("SELECT 1 FROM sqlite_master WHERE type='table' AND name='owner_followups'"))


def _followup_metadata(task_id):
    if not _followup_table_exists():
        return None
    rows = query("SELECT parent_id,priority,created_at FROM owner_followups WHERE task_id=?", (task_id,))
    return rows[0] if rows else None


def _followup_policy(task_id):
    metadata = _followup_metadata(task_id)
    if metadata is None or metadata["parent_id"] not in approved:
        return None
    parent = task_record(metadata["parent_id"])
    return {"source": parent["source"], "digest": parent["digest"]}


def _approved_task_ids():
    ids = list(approved)
    if _followup_table_exists():
        ids.extend(row["task_id"] for row in query("SELECT task_id,parent_id FROM owner_followups ORDER BY task_id")
                   if row["parent_id"] in approved and row["task_id"] not in approved)
    return ids


class OwnerFollowupInput(FollowupModel):
    model_config = FollowupConfig(extra="forbid")
    request: str = FollowupField(strict=True, min_length=1, max_length=120, pattern=r"^[a-z0-9][a-z0-9._-]*$")
    parent_request: str = FollowupField(strict=True, min_length=1, max_length=160)
    instruction: str = FollowupField(strict=True, min_length=1, max_length=8192, description="For execution_profile fbm_mobile_version use exactly: Check current FBM main's mobile version script with the trusted nine-test suite; repair a reproduced failure in an isolated workspace if needed.")
    acceptance: str = FollowupField(strict=True, min_length=1, max_length=4096, description="For execution_profile fbm_mobile_version use exactly: Cite the checked commit and test receipts. If tests pass, report no edit needed. Otherwise save a scoped patch that passes all nine tests awaiting review. Do not push, merge or deploy.")
    priority: FollowupLiteral["low", "normal", "high", "urgent"] = "normal"
    execution_profile: FollowupLiteral["fbm_mobile_version"] | None = FollowupField(default=None, description="Only fbm_mobile_version executes automatically. Requires parent_request fbm-storefront-region-routing-001 and the exact instruction/acceptance templates. Other follow-ups are saved without automatic execution.")
    start_paused: bool = FollowupField(strict=True, default=False)


class _FollowupNoRedirect(FollowupRedirect):
    def redirect_request(self, *args):
        return None


@app.post("/followups", operation_id="create_owner_followup")
def create_owner_followup(body: OwnerFollowupInput):
    """Save an approved follow-up. Set execution_profile=fbm_mobile_version ONLY to check/repair the FBM mobile version script with trusted tests. Other tasks are recorded but do not execute automatically. start_paused=true saves without starting. Reuse the same request identifier and fields on retries. Return the saved task ID and priority."""
    import json as followup_json
    payload = body.model_dump()
    try:
        key = FollowupPath("/service/followup-writer.key").read_text().strip()
        request = FollowupRequest("http://ibis-followup-writer:8091/followups",
                                 data=followup_json.dumps(payload).encode(),
                                 headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        client = followup_opener(FollowupProxy({}), _FollowupNoRedirect())
        with client.open(request, timeout=15) as response:
            result = followup_json.load(response)
    except FollowupHTTPError as error:
        if error.code in (409, 422):
            raise HTTPException(error.code, "Follow-up rejected; verify the parent, evidence and original request fields") from error
        raise HTTPException(503, "Task writer unavailable; retry using the same request identifier and fields") from error
    except (OSError, FollowupURLError, ValueError) as error:
        raise HTTPException(503, "Task writer unavailable; retry using the same request identifier and fields") from error
    task = task_record(result["task"]["id"])
    if task != result["task"] or task["request"] != body.request:
        raise HTTPException(502, "Saved task response could not be verified; inspect the request before retrying")
    return result


@app.get("/tasks/by-request", operation_id="read_owner_task_by_request")
def read_owner_task_by_request(request_name: str):
    """Read the current task ID, status, instructions, source and priority using its exact request name, including a queued follow-up."""
    rows = query("SELECT id FROM tasks WHERE request=? COLLATE BINARY", (request_name,))
    if not rows:
        raise HTTPException(404, "No approved task matches this exact request name")
    if len(rows) != 1:
        raise HTTPException(409, "Request name is ambiguous; review required")
    task = task_record(rows[0]["id"])
    metadata = _followup_metadata(task["id"]) or {}
    execution = query("SELECT profile FROM owner_execution WHERE task_id=?", (task["id"],))
    return {"task": task, "execution_profile": execution[0]["profile"] if execution else None, "parent_id": metadata.get("parent_id"),
            "priority": metadata.get("priority"), "created_at": metadata.get("created_at"),
            "retrieved_at": datetime.now(timezone.utc).isoformat()}


class OwnerControlInput(FollowupModel):
    model_config = FollowupConfig(extra="forbid")
    request_name: str = FollowupField(strict=True, min_length=1, max_length=120)
    control_id: str = FollowupField(strict=True, min_length=1, max_length=120, pattern=r"^[a-z0-9][a-z0-9._-]*$")
    action: FollowupLiteral["pause", "resume", "cancel", "retry", "priority"]
    priority: FollowupLiteral["low", "normal", "high", "urgent"] | None = None


@app.post("/followups/control", operation_id="control_owner_followup")
def control_owner_followup(body: OwnerControlInput):
    """Control an approved follow-up by exact request_name. Pause/resume/cancel, retry only blocked work, or change pending priority. Use a new stable control_id for each new action and reuse it on network retries. A repeated action returns its original applied_result and may include current_task showing a later state. Cancellation prevents submission; it is not an undo of a completed operation."""
    task = read_owner_task_by_request(body.request_name)["task"]
    if _followup_metadata(task["id"]) is None:
        raise HTTPException(409, "Only owner follow-ups support these controls")
    import json as followup_json
    try:
        key = FollowupPath("/service/followup-writer.key").read_text().strip()
        request = FollowupRequest("http://ibis-followup-writer:8091/followups/control",
                    data=followup_json.dumps(body.model_dump()).encode(),
                    headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        with followup_opener(FollowupProxy({}), _FollowupNoRedirect()).open(request, timeout=15) as response:
            result = followup_json.load(response)
    except FollowupHTTPError as error:
        if error.code in (409, 422):
            raise HTTPException(error.code, "Control rejected; check task state, scope and control_id") from error
        raise HTTPException(503, "Control service unavailable; retry the same control_id") from error
    except (OSError, FollowupURLError, ValueError) as error:
        raise HTTPException(503, "Control service unavailable; retry the same control_id") from error
    if result.get("applied_result", {}).get("task_id") != task["id"]:
        raise HTTPException(502, "Control response differs from the selected task")
    result["current"] = read_owner_task_by_request(body.request_name)
    return result


# Optional owner-authenticated read-only projection. No new execution or release
# authority is exposed. Disabled in the existing installation by default.
import os as _development_os

if _development_os.environ.get("IBIS_DEVELOPMENT_REVIEW_ENABLED") == "1":
    from development_agent.review_http import attach_connector
    attach_connector(app,
                     lambda: followup_opener(FollowupProxy({}), _FollowupNoRedirect()),
                     lambda: FollowupPath("/service/followup-writer.key"))
