from contextlib import ExitStack
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import sqlite3
import sys
from types import ModuleType
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.testclient import TestClient
import followups
import test_owner_dispatch as fixtures
import writer_api


BASE = '''
def query(sql, values=()):
    with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(sql, values)]
def task_record(task_id):
    policy = approved.get(task_id)
    if policy is None:
        policy = _followup_policy(task_id)
    if policy is None:
        raise HTTPException(404, "Outside scope")
    rows = query("SELECT * FROM tasks WHERE id=?", (task_id,))
    if not rows or (rows[0]["source"],rows[0]["digest"]) != (policy["source"],policy["digest"]):
        raise HTTPException(409, "Changed evidence")
    return rows[0]
'''


class ApiTests(unittest.TestCase):
    def setUp(self):
        fixtures.DispatchTests.setUp(self)
        self.key = self.base / "key"
        self.key.write_text("synthetic-private-credential")
        self.stack = self.enterContext(ExitStack())
        self.stack.enter_context(patch.multiple(writer_api, DATABASE=self.root / "owner.sqlite", POLICY=self.policy, KEY=self.key))
        self.writer = self.stack.enter_context(TestClient(writer_api.app))
        self.namespace = ModuleType("owner_connector_test")
        self.stack.enter_context(patch.dict(sys.modules, {self.namespace.__name__: self.namespace}))
        def auth(authorization: str = Header(default="")):
            if authorization != "Bearer connector-fixture":
                raise HTTPException(401, "Unauthorized")
        namespace = self.namespace.__dict__
        namespace.update(app=FastAPI(dependencies=[Depends(auth)]), database=self.root / "owner.sqlite",
                         approved=json.loads(self.policy.read_text()), sqlite3=sqlite3, HTTPException=HTTPException,
                         datetime=datetime, timezone=timezone)
        exec(BASE + "\n" + (Path(__file__).parent / "connector_followups.py").read_text(), namespace)
        self.namespace.FollowupPath = lambda _: self.key
        self.lose_reply = False
        test = self
        class Bridge:
            def open(self, request, timeout):
                if not request.full_url.startswith("http://ibis-followup-writer:8091/"):
                    raise AssertionError("Unexpected upstream")
                result = test.writer.post(urlsplit(request.full_url).path, content=request.data,
                                          headers=dict(request.header_items()))
                if result.status_code >= 400:
                    raise HTTPError(request.full_url, result.status_code, "Rejected", {}, io.BytesIO(result.content))
                if test.lose_reply:
                    raise URLError("Reply lost after database commit")
                return io.BytesIO(result.content)
        self.namespace.followup_opener = lambda *args: Bridge()
        self.client = self.stack.enter_context(TestClient(self.namespace.app))
        self.headers = {"Authorization": "Bearer connector-fixture"}

    def post(self, path, body):
        return self.client.post(path, json=body, headers=self.headers)

    def test_auth_validation_scope_and_openapi(self):
        for path in ("/followups", "/followups/control"):
            self.assertEqual(self.client.post(path, json={}).status_code, 401)
            self.assertEqual(self.writer.post(path, json={}).status_code, 401)
            self.assertEqual(self.post(path, {}).status_code, 422)
        self.assertEqual(self.post("/followups", {**self.params, "parent_request": "missing"}).status_code, 409)
        self.assertEqual(self.post("/followups", {**self.params, "execution_profile": "production_shell"}).status_code, 422)
        self.assertEqual(self.post("/followups", {**self.params, "start_paused": "false"}).status_code, 422)
        schema = self.client.get("/openapi.json").json()
        operations = {v["operationId"] for p in schema["paths"].values() for k,v in p.items() if k in ("get","post")}
        self.assertIn("control_owner_followup", operations)
        self.assertIn("create_owner_followup", operations)

    def test_phone_create_control_lookup_and_network_retries(self):
        self.lose_reply = True
        self.assertEqual(self.post("/followups", self.params).status_code, 503)
        self.lose_reply = False
        saved = self.post("/followups", self.params)
        self.assertEqual(saved.status_code, 200, saved.text)
        result = saved.json()
        self.assertEqual(result["outcome"], "existing")
        self.assertEqual(result["task"]["status"], "paused")
        task_id = result["task"]["id"]
        control = dict(request_name=self.params["request"], control_id="phone-resume", action="resume")
        self.lose_reply = True
        self.assertEqual(self.post("/followups/control", control).status_code, 503)
        self.lose_reply = False
        resumed = self.post("/followups/control", control)
        self.assertEqual(resumed.status_code, 200, resumed.text)
        self.assertEqual(resumed.json()["outcome"], "existing")
        self.assertEqual(resumed.json()["current"]["task"]["status"], "queued")
        lookup = self.client.get("/tasks/by-request", params={"request_name":self.params["request"]}, headers=self.headers).json()
        self.assertEqual(lookup["task"]["id"], task_id)
        self.assertEqual(lookup["execution_profile"], "fbm_mobile_version")
        cancelled = self.post("/followups/control", {**control, "control_id":"phone-cancel", "action":"cancel"})
        self.assertEqual(cancelled.json()["current"]["task"]["status"], "cancelled")
        with sqlite3.connect(self.root / "owner.sqlite") as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM tasks WHERE request=?", (self.params["request"],)).fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
