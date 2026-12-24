"""Opt-in FastAPI regression using actual writer/connector source and private DBs.

This test is separate from package-free host CI: it requires FastAPI and httpx.
Run in the existing approved dependency image or a local development environment.
"""
from contextlib import ExitStack
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import sqlite3
import sys
from types import ModuleType
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "coder-tools"))
import test_development_agent as fixtures


class DevelopmentReviewApiTests(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.DevelopmentAgentTests()
        self.addCleanup(self.f.doCleanups)
        self.f.setUp()
        self.f.register()
        self.f.tick()
        w = self.f.active()
        self.f.runner.results[(self.f.request,w["id"])] = self.f.result(w, {"A","B"})
        self.f.tick()
        self.key = self.f.root / "writer.key"
        self.key.write_text("private-fixture-key")
        self.stack = self.enterContext(ExitStack())
        self.owner_header = {"Authorization":"Bearer owner-fixture"}
        self.writer_header = {"Authorization":"Bearer private-fixture-key"}
        self.mutate = None

    def apps(self, enabled):
        env = {"IBIS_DEVELOPMENT_REVIEW_ENABLED":"1" if enabled else "",
               "IBIS_DEVELOPMENT_READ_DIR":str(self.f.plans) if enabled else ""}
        with patch.dict(os.environ, env):
            writer = ModuleType("development_test_writer")
            self.stack.enter_context(patch.dict(sys.modules, {writer.__name__:writer}))
            exec(compile((ROOT/"writer_api.py").read_bytes(),"writer_api.py","exec"), writer.__dict__)
            writer.DATABASE, writer.POLICY, writer.KEY = self.f.db,self.f.policy,self.key
            self.writer = self.stack.enter_context(TestClient(writer.app))
            namespace = ModuleType("development_test_connector")
            self.stack.enter_context(patch.dict(sys.modules,{namespace.__name__:namespace}))
            def auth(authorization: str = Header(default="")):
                if authorization != "Bearer owner-fixture":
                    raise HTTPException(401,"Unauthorized")
            namespace.__dict__.update(app=FastAPI(dependencies=[Depends(auth)]),
                                      HTTPException=HTTPException, sqlite3=sqlite3,
                                      datetime=datetime, timezone=timezone)
            exec(compile((ROOT/"connector_followups.py").read_bytes(),"connector_followups.py","exec"), namespace.__dict__)
            namespace.FollowupPath = lambda _: self.key
            test = self
            class Bridge:
                def open(self, request, timeout):
                    url = urlsplit(request.full_url)
                    assert url.netloc == "ibis-followup-writer:8091" and request.get_method() == "GET"
                    result = test.writer.get(url.path+"?"+url.query,headers=dict(request.header_items()))
                    if result.status_code >= 400:
                        raise HTTPError(request.full_url,result.status_code,"Rejected",{},io.BytesIO(result.content))
                    value = result.json()
                    if test.mutate:
                        value = test.mutate(value)
                    return io.BytesIO(json.dumps(value).encode())
            namespace.followup_opener = lambda *args: Bridge()
            self.owner = self.stack.enter_context(TestClient(namespace.app))

    def test_default_disabled_and_existing_routes(self):
        self.apps(False)
        for client in (self.owner,self.writer):
            paths = client.get("/openapi.json").json()["paths"]
            self.assertNotIn("/development/status",paths)
            self.assertNotIn("/development/artifact",paths)
            self.assertIn("/followups",paths)
            self.assertIn("/followups/control",paths)

    def test_authenticated_status_and_exact_review(self):
        self.apps(True)
        for path,params in (("/development/status",{"request_name":self.f.request}),
                            ("/development/artifact",{"request_name":self.f.request,"path":"src/A.py"})):
            for client in (self.owner,self.writer):
                self.assertEqual(client.get(path,params=params).status_code,401)
                self.assertEqual(client.get(path,params=params,headers={"Authorization":"Bearer wrong"}).status_code,401)
            a = self.owner.get(path,params=params,headers=self.owner_header)
            b = self.writer.get(path,params=params,headers=self.writer_header)
            self.assertEqual(a.status_code,200,a.text)
            self.assertEqual(a.json(),b.json())
            self.assertFalse(a.json()["deployment_authorized"])
        for client,headers in ((self.owner,self.owner_header),(self.writer,self.writer_header)):
            paths = client.get("/openapi.json").json()["paths"]
            self.assertEqual(set(paths["/development/status"]),{"get"})
            self.assertEqual(set(paths["/development/artifact"]),{"get"})
            self.assertEqual(client.get("/development/artifact",params={"request_name":self.f.request,"path":"../secret"},headers=headers).status_code,409)

    def test_corrupt_response_policy_change_and_empty_key(self):
        self.apps(True)
        params = {"request_name":self.f.request,"path":"src/A.py"}
        self.mutate = lambda v: {**v,"sha256":"0"*64}
        self.assertEqual(self.owner.get("/development/artifact",params=params,headers=self.owner_header).status_code,502)
        self.mutate = None
        self.f.policy.write_text(self.f.policy.read_text()+"\n")
        self.assertEqual(self.owner.get("/development/artifact",params=params,headers=self.owner_header).status_code,409)
        self.key.write_text("")
        self.assertEqual(self.writer.get("/development/artifact",params=params,headers={"Authorization":"Bearer "}).status_code,401)


if __name__ == "__main__":
    unittest.main()
