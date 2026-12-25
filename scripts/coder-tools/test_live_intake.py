"""Tests of the actual admission transaction; no model or network."""
import copy
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

from run_discovered_fbm import BLOB, COMMIT, GOOD, RECOVER, REFUSE, REQUEST, SIGNAL, PATH, pack_for, check_preflight
from development_agent.discovery import ACCEPTANCE
from development_agent.draft_publisher import REPO, blob_sha
from development_agent.live_intake import admission
from development_agent.owner import OwnerDevelopment
from development_agent.prepared import PreparedWork
from development_agent.scheduler import digest, encode
from followups import create_followup, control_followup

SOURCE = "import type { Metadata } from \"next\"\nimport { AccountLoadingState, LoginForm, UserNavigation } from \"@/components/molecules\"\nimport { ReviewsWritten } from \"@/components/organisms\"\nimport { retrieveCustomerContext } from \"@/lib/data/customer\"\nimport { listOrders } from \"@/lib/data/orders\"\nimport { getReviews } from \"@/lib/data/reviews\"\n\n\nexport const metadata: Metadata = {\n  title: \"Written Reviews\",\n  description: \"See reviews you have submitted for purchased products.\",\n}\n\nexport default async function Page() {\n  const { customer, isAuthenticated } = await retrieveCustomerContext()\n  if (!customer) {\n    if (!isAuthenticated) return <LoginForm />\n    return <AccountLoadingState title=\"Reviews\" />\n  }\n\n  const reviewsRes = await getReviews()\n  const orders = await listOrders()\n\n  return (\n    <main className=\"container\">\n      <div className=\"grid grid-cols-1 md:grid-cols-4 mt-6 gap-5 md:gap-8\">\n        <UserNavigation />\n        <ReviewsWritten\n          orders={orders.filter((order) => order.reviews.length)}\n          reviews={reviewsRes.data?.reviews.filter(Boolean) ?? []}\n          isError={!reviewsRes.ok}\n        />\n      </div>\n    </main>\n  )\n}\n".encode()

class Checker:
    def __init__(self, pack):
        self.identity={"image":pack["image"],"harness_sha256":pack["harness_sha256"]}
        self.good=__import__("base64").b64decode(pack["tasks"][0]["choices"]["p2"])
    def __call__(self, snapshot):
        return {"artifacts":{"A":digest(snapshot["A"])},
                "checks":{"A":{n:snapshot["A"]==self.good or n not in RECOVER for n in GOOD+RECOVER+REFUSE},
                          "integration":{"preserved":True}}}

class LiveIntakeTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.db=self.root/"owner.sqlite";self.policy=self.root/"policy.json"
        self.plans=self.root/"plans";self.plans.mkdir()
        self.packdir=self.root/"prepared";self.packdir.mkdir(mode=0o700)
        parent={"id":"parent","request":"approved-parent","source":"fixture-approved-repo","digest":"f"*64}
        with sqlite3.connect(self.db) as db:
            db.execute("CREATE TABLE tasks(id TEXT PRIMARY KEY,request TEXT UNIQUE,instruction TEXT,acceptance TEXT,source TEXT,digest TEXT,status TEXT)")
            db.execute("INSERT INTO tasks VALUES(?,?,?,?,?,?,?)",(parent["id"],parent["request"],"parent","parent",parent["source"],parent["digest"],"completed"))
        self.policy.write_text(json.dumps({"parent":{"source":parent["source"],"digest":parent["digest"]}}))
        self.scope={"repository":REPO,"parent_request":parent["request"],
                    "parent_scope_sha256":digest(encode(parent).encode()),"containers":[],"units":[]}
        create_followup(self.db,self.policy,request=REQUEST,parent_request=parent["request"],
                        instruction=SIGNAL["instruction"],acceptance=ACCEPTANCE,start_paused=True)
        self.owner=OwnerDevelopment(self.db,self.policy,self.plans)
        self.pack=pack_for(SOURCE,b"fixture harness")
        raw=encode(self.pack).encode();(self.packdir/"pack.json").write_bytes(raw)
        self.work=PreparedWork(self.packdir,digest(raw),self.owner,Checker(self.pack))

    def status(self):
        with sqlite3.connect(self.db) as db:
            return db.execute("SELECT status FROM tasks WHERE request=?",(REQUEST,)).fetchone()[0]

    def test_exact_pack_and_expected_red_green(self):
        self.assertEqual(blob_sha(SOURCE),BLOB)
        self.assertEqual(self.pack["base_commit"],COMMIT)
        self.assertEqual(self.pack["tasks"][0]["path"],PATH)
        self.assertEqual(self.pack["capacity"],1)
        check_preflight(self.work.prepare())
        with self.assertRaisesRegex(ValueError,"exact approved source"):
            pack_for(SOURCE+b"\n",b"fixture harness")

    def test_activation_requires_preflight_and_explicit_approval(self):
        with self.assertRaises(RuntimeError):
            admission(self.work,self.scope,SIGNAL,allow_new=True)
        self.work.prepare()
        with self.assertRaisesRegex(ValueError,"explicit approval"):
            admission(self.work,self.scope,SIGNAL,allow_new=False)
        self.assertEqual(self.status(),"paused")
        with self.owner._transaction() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM owner_development_plans").fetchone()[0],0)
        self.assertEqual(admission(self.work,self.scope,SIGNAL,allow_new=True),{"created":True,"owner_status":"queued"})
        self.assertEqual(self.status(),"queued")
        with self.owner._transaction() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM owner_development_admissions").fetchone()[0],1)
        self.assertEqual(self.owner.view(REQUEST)["tasks"]["A"]["state"],"pending")

    def test_replay_never_reactivates_owner_pause(self):
        self.work.prepare()
        admission(self.work,self.scope,SIGNAL,allow_new=True)
        self.assertEqual(admission(self.work,self.scope,SIGNAL,allow_new=False)["created"],False)
        control_followup(self.db,self.policy,request_name=REQUEST,control_id="pause-case",action="pause")
        self.assertEqual(admission(self.work,self.scope,SIGNAL,allow_new=True),{"created":False,"owner_status":"paused"})
        self.assertEqual(self.status(),"paused")

    def test_wrong_parent_and_existing_unbound_plan_rejected(self):
        self.work.prepare()
        wrong=dict(self.scope,parent_scope_sha256="0"*64)
        with self.assertRaisesRegex(ValueError,"parent changed"):
            admission(self.work,wrong,SIGNAL,allow_new=True)
        control_followup(self.db,self.policy,request_name=REQUEST,control_id="resume-case",action="resume")
        with self.owner._transaction() as db:
            _,identity,policy=self.owner._owner(db,REQUEST)
        approved=self.owner.approval(identity,policy,self.work.plan["tasks"],1)
        self.work.register(approved)
        with self.assertRaisesRegex(ValueError,"fresh paused"):
            admission(self.work,self.scope,SIGNAL,allow_new=True)

    def test_replay_refuses_changed_pack_or_policy(self):
        self.work.prepare()
        admission(self.work,self.scope,SIGNAL,allow_new=True)
        self.policy.write_text(self.policy.read_text()+" ")
        with self.assertRaisesRegex(ValueError,"replay identity"):
            admission(self.work,self.scope,SIGNAL,allow_new=False)
        self.assertEqual(self.status(),"queued")

    def test_baseline_must_fail_only_named_defect_controls(self):
        evidence=self.work.prepare()
        evidence["baseline"]["checks"]["A"]["auth_error"]=False
        with self.assertRaisesRegex(ValueError,"unexpected baseline"):
            check_preflight(evidence)

if __name__=="__main__":
    unittest.main()
