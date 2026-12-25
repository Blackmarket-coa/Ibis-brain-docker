"""Discovery tests with actual owner intake and fixture-only network/log sources."""
import copy
import hashlib
import json
import sqlite3
import unittest
import base64
import tempfile
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from followups import create_followup
sys.path.pop(0)
from development_agent.discovery import intake, scan, parse_config, discover_parent
from development_agent.scheduler import digest, encode

REPO = "Blackmarket-coa/free-black-market"
HEAD = "a" * 40
SECRET = "hidden-secret-must-not-leave-source"
DOC = (f"# Roadmap\n- [ ] Repair {SECRET}\n- [x] Finished\n").encode()
BLOB = hashlib.sha1(b"blob " + str(len(DOC)).encode() + b"\0" + DOC).hexdigest()


class FixtureAPI:
    def __init__(self):
        self.calls = []
        self.bad_issue = False
        self.failed_docs = False

    def get(self, repo, endpoint):
        self.calls.append((repo, endpoint))
        if endpoint.startswith("/issues?"):
            return [{"number": 17, "state": "open", "body": SECRET},
                    {"number": 18, "state": "open", "pull_request": {}},
                    {"number": 19, "state": "closed"},
                    *([{"number": "oops", "state": "open"}] if self.bad_issue else [])]
        if endpoint.startswith("/actions/runs?"):
            row = {"head_branch":"main","status":"completed","conclusion":"failure",
                   "head_sha":HEAD,"workflow_id":3,"id":4}
            return {"workflow_runs":[row, {**row,"id":5}, {**row,"head_branch":"dev"}]}
        if endpoint == "/git/trees/main?recursive=1":
            return {"truncated":self.failed_docs,"tree":[
                {"type":"blob","mode":"100644","path":"docs/ROADMAP.md","sha":BLOB,"size":len(DOC)},
                {"type":"blob","mode":"100644","path":"private/secret-plan.md","sha":BLOB,"size":len(DOC)}
            ]}
        if endpoint == "/git/blobs/" + BLOB:
            return {"sha":BLOB,"encoding":"base64","content":base64.b64encode(DOC).decode()}
        raise AssertionError("unexpected query")


class DevelopmentDiscoveryTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)
        self.db = self.root / "owner.sqlite"
        self.policy = self.root / "sources.json"
        parent = {"id":"approved", "request":"approved-discovery", "source":"scope:fbm", "digest":"a"*64}
        with sqlite3.connect(self.db) as db:
            db.execute("CREATE TABLE tasks(id TEXT PRIMARY KEY,request TEXT UNIQUE,instruction TEXT,acceptance TEXT,source TEXT,digest TEXT,status TEXT)")
            db.execute("INSERT INTO tasks VALUES(?,?,?,?,?,?,?)",
                       (parent["id"], parent["request"], "discovery", "review only", parent["source"], parent["digest"], "completed"))
        self.policy.write_text(json.dumps({"approved":{"source":parent["source"],"digest":parent["digest"]}}))
        self.config = {"max_new":12,"sources":[{"repository":REPO,"parent_request":parent["request"],
                           "parent_scope_sha256":digest(encode(parent).encode()),
                           "containers":["fbm-backend"],"units":[]}]}
        self.api = FixtureAPI()

    def log(self, command):
        self.assertEqual(command, ["docker","logs","--since","15m","--tail","200","fbm-backend"])
        return ("level=error " + SECRET + "\nlevel=error retry\n").encode()

    def go(self, write=False, permitted=None):
        return intake(self.config, self.api, self.db, self.policy, create_followup,
                      write=write, permitted=permitted, read_logs=self.log)

    def task_rows(self):
        with sqlite3.connect(self.db) as db:
            return db.execute("SELECT request,status,instruction FROM tasks WHERE id!='approved'").fetchall()

    def test_preview_sources_redact_untrusted_text_and_do_not_mutate(self):
        r = self.go()
        self.assertEqual({x["kind"] for x in r["findings"]}, {"issue","ci","plan","server"})
        self.assertEqual(len(r["findings"]),4)
        self.assertNotIn(SECRET,json.dumps(r))
        self.assertEqual(self.task_rows(),[])
        self.assertEqual(r["created"],[])
        self.assertTrue(r["preview_only"])

    def test_actual_intake_is_paused_and_idempotent(self):
        r = self.go(True,lambda:True)
        self.assertEqual(len(r["created"]),4)
        self.assertTrue(all(row[1]=="paused" for row in self.task_rows()))
        self.assertEqual(self.go(True,lambda:True)["created"],[])
        self.assertEqual(len(self.task_rows()),4)
        self.assertNotIn(SECRET,str(self.task_rows()))

    def test_budget_prioritizes_and_does_not_reopen(self):
        self.config["max_new"]=1
        r=self.go(True,lambda:True)
        self.assertEqual(len(r["created"]),1)
        selected=next(f for f in r["findings"] if f["request"]==r["created"][0])
        self.assertEqual(selected["priority"],"high")
        with sqlite3.connect(self.db) as db:
            db.execute("UPDATE tasks SET status='cancelled' WHERE request=?",(selected["request"],))
        self.assertEqual(len(self.go(True,lambda:True)["created"]),1)
        self.assertIn((selected["request"],"cancelled"),[(x[0],x[1]) for x in self.task_rows()])

    def test_parent_pin_and_scope_rejected_before_network(self):
        self.config["sources"][0]["parent_scope_sha256"]="0"*64
        with self.assertRaises(ValueError):
            self.go(True,lambda:True)
        self.assertEqual(self.api.calls,[])
        self.assertEqual(self.task_rows(),[])

    def test_atomic_parent_pin_check_at_intake(self):
        scope=self.config["sources"][0]
        parent=discover_parent(self.db,self.policy,scope)
        with sqlite3.connect(self.db) as db:
            db.execute("UPDATE tasks SET digest=? WHERE id=? ",("b"*64,parent["id"]))
        self.policy.write_text(json.dumps({"approved":{"source":"scope:fbm","digest":"b"*64}}))
        with self.assertRaises(ValueError):
            create_followup(self.db,self.policy,request="test",parent_request=parent["request"],
                            instruction="test",acceptance="test",start_paused=True,
                            expected_parent_scope_sha256=scope["parent_scope_sha256"])
        self.assertEqual(self.task_rows(),[])

    def test_revocation_between_tasks_stops_intake(self):
        calls=iter([True,True,False])
        with self.assertRaises(ValueError):
            self.go(True,lambda:next(calls))
        self.assertEqual(len(self.task_rows()),1)

    def test_no_write_without_explicit_permission(self):
        with self.assertRaises(ValueError):
            self.go(True)
        self.assertEqual(self.api.calls,[])

    def test_source_failures_are_not_counted_as_findings(self):
        self.api.bad_issue=True
        self.api.failed_docs=True
        rows, missing=scan(self.config,self.api,self.log)
        self.assertEqual({r["kind"] for r in rows},{"ci","server"})
        self.assertEqual(set(missing),{REPO+":issues",REPO+":plans"})

    def test_unsafe_source_config_rejected(self):
        for field,value in (("repository","OtherOrg/other"),("containers",["--help"]),
                            ("units",["unscoped.timer"])):
            config=copy.deepcopy(self.config)
            config["sources"][0][field]=value
            with self.assertRaises(ValueError):
                parse_config(config)


if __name__ == "__main__":
    unittest.main()
