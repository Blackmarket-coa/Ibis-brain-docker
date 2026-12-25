"""Regression tests for the reusable non-recipe flow. No server or model required."""
import json
from pathlib import Path
import tempfile
import unittest

from development_agent.autonomous import (eligible_path, ranked_paths, select_path, validate_tests,
    apply_edits, test_receipt, red_green_baseline, candidate_green, object_response, review_ok)
from development_agent.scheduler import digest, encode
from development_agent.discovery import finding
from run_autonomous_development import signal_data
from development_agent.draft_publisher import REPO, blob_sha


class AutonomousTests(unittest.TestCase):
    def spec(self):
        return {"requirement":"return the correct absolute amount",
                "cases":[{"id":"negative","kind":"red","export":"amount","args":[-3],"expected":{"return":3}},
                         {"id":"zero","kind":"preserve","export":"amount","args":[0],"expected":{"return":0}},
                         {"id":"positive","kind":"preserve","export":"amount","args":[5],"expected":{"return":5}}]}
    def test_scope(self):
        self.assertTrue(eligible_path("vendor-panel/src/utils/amount.ts"))
        for p in ("../backend/src/a.ts","backend/src/payments/a.ts","backend/src/auth.ts",
                  "vendor-panel/src/.env.ts",".github/workflows/x.js","backend/src/x.test.ts"):
            self.assertFalse(eligible_path(p),p)
    def test_rank_and_select(self):
        rows=[{"path":p,"size":100,"type":"blob","mode":"100644"} for p in
              ("backend/src/utils/amount.ts","backend/src/security/amount.ts","backend/src/other.ts")]
        result=ranked_paths(rows,"Correct negative amount")
        self.assertEqual([r["path"] for r in result],["backend/src/utils/amount.ts"])
        with self.assertRaises((ValueError,RuntimeError)):
            select_path({"path":"backend/src/other.ts","reason":"bad"},[result[0]["path"]])
    def test_actual_new_edit(self):
        original=b"export function amount(x: number) { return x; }\n"
        # No trusted repair alternatives; apply a novel authored replacement.
        p={"edits":[{"old":"return x;","new":"return Math.abs(x);"}]}
        self.assertEqual(apply_edits(original,p),b"export function amount(x: number) { return Math.abs(x); }\n")
    def test_invalid_edits(self):
        for e in ([{"old":"x","new":"z"}],[{"old":"missing","new":"z"}],
                  [{"old":"return x","new":"return y"},{"old":"return x;","new":"return z;"}]):
            with self.assertRaises((ValueError,RuntimeError)):
                apply_edits(b"function f(x) { return x; }",{"edits":e})
    def test_test_plan_and_receipt(self):
        spec=validate_tests(self.spec());raw=b"original";tests=encode(spec).encode()
        base={"hashes":{"A":digest(raw),"B":digest(tests)},"surface":["amount"],
              "checks":{"negative":False,"zero":True,"positive":True}}
        red_green_baseline(test_receipt(base,raw,tests,spec),spec)
        self.assertTrue(candidate_green(base,{**base,"checks":dict.fromkeys(base["checks"],True)}))
        self.assertFalse(candidate_green(base,{**base,"surface":["fake"],"checks":dict.fromkeys(base["checks"],True)}))
        with self.assertRaises((ValueError,RuntimeError)):
            test_receipt(base,b"changed",tests,spec)
        with self.assertRaises((ValueError,RuntimeError)):
            red_green_baseline({**base,"checks":dict.fromkeys(base["checks"],True)},spec)
    def test_duplicate_test_rejected(self):
        spec=self.spec();spec["cases"][1]["args"]=[-3]
        with self.assertRaises((ValueError,RuntimeError)):validate_tests(spec)
    def test_response_and_review(self):
        def response(x,finish="stop"):
            return encode({"choices":[{"finish_reason":finish,"message":{"content":x}}]}).encode()
        self.assertTrue(review_ok(object_response(response('{"approve":true,"reason":"sound"}'))))
        self.assertFalse(review_ok(object_response(response('{"approve":false,"reason":"scope"}'))))
        for raw in (response('{"approve":true}',"length"),response('{"x":1,"x":2}'),response('prose {"x":1}')):
            with self.assertRaises((ValueError,RuntimeError)):object_response(raw)
    def test_plan_identity(self):
        item="Correct amount";raw=("- [ ] "+item+"\n").encode();h=digest(item.encode())
        path="FEATURE_BUILD_PLAN.md"
        s=finding(REPO,"plan",[path,h],f"Review an unchecked planning item in {REPO}/{path} (item SHA256 {h}).","low",{})
        class Source:
            def blob(self,sha):return raw
        signal,req=signal_data(s,None,Source(),{path:{"sha":blob_sha(raw)}})
        self.assertEqual(signal["request"],s["request"]);self.assertEqual(req,item)
        with self.assertRaises((ValueError,RuntimeError)):
            signal_data({**s,"request":"changed"},None,Source(),{path:{"sha":blob_sha(raw)}})


class FlowTests(unittest.TestCase):
    def test_two_new_work_items_and_durable_owner_handoff(self):
        import sqlite3
        from types import SimpleNamespace
        from development_agent.owner import OwnerDevelopment
        from development_agent.discovery import ACCEPTANCE
        from development_agent.fedora import seal
        from followups import create_followup
        from run_autonomous_development import prepare, handoff
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);db=root/"owner.sqlite";policy=root/"policy.json";plans=root/"plans";plans.mkdir()
            parent={"id":"p","request":"approved-parent","source":"repo","digest":"a"*64}
            with sqlite3.connect(db) as conn:
                conn.execute("CREATE TABLE tasks(id TEXT PRIMARY KEY,request TEXT UNIQUE,instruction TEXT,acceptance TEXT,source TEXT,digest TEXT,status TEXT)")
                conn.execute("INSERT INTO tasks VALUES(?,?,?,?,?,?,?)",(parent["id"],parent["request"],"parent","parent",parent["source"],parent["digest"],"completed"))
            policy.write_text(encode({"p":{"source":"repo","digest":"a"*64}}))
            scope={"repository":REPO,"parent_request":"approved-parent","parent_scope_sha256":digest(encode(parent).encode()),
                   "containers":[],"units":[]}
            owner=OwnerDevelopment(db,policy,plans)
            for i,fn in enumerate(("amount","quantity"),1):
                signal=finding(REPO,"issue",i,f"Investigate open GitHub issue {REPO}#{i}.","normal",{"number":i})
                create_followup(db,policy,request=signal["request"],parent_request="approved-parent",
                                 instruction=signal["instruction"],acceptance=ACCEPTANCE,start_paused=True)
                job=root/f"job{i}";job.mkdir()
                path=f"backend/src/utils/{fn}.ts"
                raw=f"export function {fn}(x: number) {{ return x; }}\n".encode()
                expected=raw.replace(b"return x;",b"return Math.abs(x);")
                spec=AutonomousTests().spec()
                for case in spec["cases"]:case["export"]=fn
                inv={path:{"path":path,"size":len(raw),"sha":blob_sha(raw),"type":"blob","mode":"100644"}}
                class Source:
                    def ref(self,branch):return "b"*40
                    def blob(self,sha):return raw
                class Model:
                    def ask(self,d,role,prompt):
                        values={"select":{"path":path,"reason":"fixture"},
                                "test-plan":spec,"test-review":{"approve":True,"reason":"fixture"},
                                "author":{"edits":[{"old":"return x;","new":"return Math.abs(x);"}]},
                                "review":{"approve":True,"reason":"fixture"}}
                        v=values[role]
                        if i==2 and role=="author" and d.name=="attempt-1":
                            v={"edits":[{"old":"return x;","new":"return -x;"}]}
                        seal(d/(role+".response.json"),{"choices":[{"finish_reason":"stop","message":{"content":encode(v)}}]})
                        return v
                def check(d,candidate,tests,sp):
                    return {"hashes":{"A":digest(candidate),"B":digest(tests)},"surface":[fn],
                            "checks":{"negative":candidate!=raw,"zero":True,"positive":candidate in (expected,raw)}}
                ctx=SimpleNamespace(owner=owner,scope=scope,source=Source(),head="b"*40,inventory=inv,
                    guard=SimpleNamespace(check=lambda:None),model=Model(),harness=b"fixture harness",test=check)
                plan=prepare(ctx,job,signal,"Correct "+fn+" for negative input",inv)
                self.assertEqual(handoff(ctx,job,signal,plan),"awaiting_review")
                self.assertEqual(owner.review_artifact(signal["request"],path),expected)
                self.assertEqual(owner.view(signal["request"])["tasks"]["A"]["attempts"],i)
                self.assertEqual(handoff(ctx,job,signal,plan),"awaiting_review")
