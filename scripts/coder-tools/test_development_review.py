"""Package-free read-only review and response verification regression tests."""
import io
import contextlib
import json
from pathlib import Path
import sqlite3
import unittest
from urllib.parse import parse_qs, urlsplit

import test_development_agent as fixtures
from development_agent.review import (Conflict, DevelopmentReviewReader, MAX_REPLY,
    ResponseError, fetch_review, read_snapshot, validate_reply)
from development_agent.scheduler import encode


class DevelopmentReviewTests(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.DevelopmentAgentTests()
        self.addCleanup(self.f.doCleanups)
        self.f.setUp()
        self.reader = DevelopmentReviewReader(self.f.db, self.f.policy, self.f.plans)

    def approve(self):
        f = self.f
        f.register()
        self.assertEqual(f.tick()['state'], 'launched')
        w = f.active()
        f.runner.results[(f.request,w['id'])] = f.result(w, {'A','B'})
        self.assertEqual(f.tick()['state'], 'awaiting_review')

    def dump(self):
        paths = [self.f.db, *self.f.plans.glob("*.sqlite")]
        values = {}
        for p in paths:
            with contextlib.closing(sqlite3.connect(p)) as db:
                values[p.name] = list(db.iterdump())
        return values

    def test_unregistered_and_uninitialized_are_read_only(self):
        before = self.dump()
        with self.assertRaises(Conflict):
            self.reader.status(self.f.request)
        self.assertEqual(self.dump(), before)
        self.f.register()
        before = self.dump()
        value = self.reader.status(self.f.request)
        self.assertFalse(value["scheduler_initialized"])
        self.assertEqual(value["tasks"]["A"], {"state":"pending","attempts":0})
        self.assertEqual(self.dump(), before)
        self.assertEqual(list(self.f.plans.iterdir()), [])
        with read_snapshot(self.f.db) as db:
            with self.assertRaises(sqlite3.OperationalError):
                db.execute("DELETE FROM tasks")

    def test_live_progress_and_unapproved_artifact(self):
        f = self.f
        f.register(); f.tick()
        w = f.active()
        f.runner.results[(f.request,w['id'])] = f.result(w, {'A'})
        f.tick()
        before = self.dump()
        v = self.reader.status(f.request)
        self.assertTrue(v["scheduler_initialized"])
        self.assertEqual(v["tasks"]["A"]["state"], "verified")
        self.assertEqual(v["tasks"]["B"]["state"], "retry")
        self.assertEqual(v["publication_index"], {})
        with self.assertRaises(Conflict):
            self.reader.artifact(f.request, "src/A.py")
        f.control("pause","pause-test")
        self.assertEqual(self.reader.status(f.request)["owner_status"], "paused")
        f.control("cancel","cancel-test")
        self.assertEqual(self.reader.status(f.request)["owner_status"], "cancelled")
        self.assertEqual(self.reader.status(f.request)["publication_index"], {})
        self.assertEqual(self.dump()[next(k for k in before if k != f.db.name)], before[next(k for k in before if k != f.db.name)])

    def test_exact_review_bytes_and_no_logical_mutation(self):
        self.approve()
        before = self.dump()
        v = self.reader.status(self.f.request)
        self.assertEqual(set(v["publication_index"]), {"src/A.py","src/B.py"})
        for path in v["publication_index"]:
            a = self.reader.artifact(self.f.request, path)
            self.assertEqual(a["sha256"], v["publication_index"][path])
            self.assertFalse(a["deployment_authorized"])
            self.assertEqual(validate_reply("artifact", {"request_name":self.f.request,"path":path}, encode(a).encode()), a)
        with self.assertRaises(Conflict):
            self.reader.artifact(self.f.request, "src/C.py")
        self.assertEqual(self.dump(), before)

    def test_policy_change_and_tampered_review_block(self):
        self.approve()
        f = self.f
        with sqlite3.connect(f.db) as db:
            raw = db.execute("SELECT review FROM owner_development_reviews").fetchone()[0]
            changed = json.loads(raw)
            changed["deployment_authorized"] = True
            db.execute("UPDATE owner_development_reviews SET review=?", (encode(changed),))
        with self.assertRaises(Conflict):
            self.reader.status(f.request)
        with sqlite3.connect(f.db) as db:
            db.execute("UPDATE owner_development_reviews SET review=?", (raw,))
        f.policy.write_text(f.policy.read_text() + "\n")
        with self.assertRaises(Conflict):
            self.reader.artifact(f.request, "src/A.py")

    def test_tampered_outbox_and_missing_scheduler_block(self):
        self.approve()
        p = next(self.f.plans.glob("*.sqlite"))
        with sqlite3.connect(p) as db:
            db.execute("UPDATE outbox SET artifact=? WHERE task='A'", (b"forged",))
        with self.assertRaises(Conflict):
            self.reader.artifact(self.f.request, "src/A.py")
        p.rename(p.with_suffix(".missing"))
        with self.assertRaises(Conflict):
            self.reader.status(self.f.request)
        self.assertFalse(p.exists())

    def test_response_shape_and_identity_rejection(self):
        self.approve()
        params = {"request_name":self.f.request}
        v = self.reader.status(self.f.request)
        self.assertEqual(validate_reply("status",params,encode(v).encode()), v)
        for changed in ({**v,"request":"wrong"}, {**v,"deployment_authorized":True},
                        {**v,"publication_index":{"../secret":"0"*64}}, {**v,"publications":[]},
                        {**v,"owner_status":"queued"},
                        {**v,"scheduler_initialized":False},
                        {**v,"tasks":{"A":{"state":"verified","attempts":1,"lease":"secret"}}}):
            with self.subTest(changed=changed), self.assertRaises(ResponseError):
                validate_reply("status",params,encode(changed).encode())
        with self.assertRaises(ResponseError):
            validate_reply("status",params,b" "* (MAX_REPLY+1))
        with self.assertRaises(ResponseError):
            validate_reply("status",params,b'{"request":"x","request":"y"}')

    def test_artifact_digest_and_scope_rejection(self):
        self.approve()
        params = {"request_name":self.f.request,"path":"src/A.py"}
        v = self.reader.artifact(self.f.request, params["path"])
        for changed in ({**v,"path":"src/B.py"}, {**v,"sha256":"0"*64},
                        {**v,"content_base64":"not base64!"},{**v,"origin":"internal"}):
            with self.subTest(changed=changed), self.assertRaises(ResponseError):
                validate_reply("artifact",params,encode(changed).encode())

    def test_fixed_writer_transport_and_bounded_fetch(self):
        self.approve()
        f = self.f
        key = Path(f.root)/"key"
        key.write_text("fixture-key")
        params = {"request_name":f.request,"path":"src/A.py"}
        reply = self.reader.artifact(f.request, params["path"])
        calls = []
        class Bridge:
            def open(self, request, timeout):
                calls.append(request)
                assert timeout == 15
                class Body(io.BytesIO):
                    def read(self, size=-1):
                        assert size == MAX_REPLY+1
                        return super().read(size)
                return Body(encode(reply).encode())
        self.assertEqual(fetch_review("artifact",params,Bridge(),key), reply)
        url = urlsplit(calls[0].full_url)
        self.assertEqual((url.scheme,url.netloc,url.path), ("http","ibis-followup-writer:8091","/development/artifact"))
        self.assertEqual(parse_qs(url.query), {k:[v] for k,v in params.items()})
        self.assertEqual(calls[0].get_header("Authorization"), "Bearer fixture-key")
        for bad in ({"request_name":"x&path=private","path":"src/A.py"},
                    {"request_name":f.request,"path":"../secret"}):
            with self.assertRaises(Conflict):
                fetch_review("artifact",bad,Bridge(),key)
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
