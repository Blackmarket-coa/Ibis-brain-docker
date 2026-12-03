import base64
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

import owner_review_worker as worker
import install_owner_review_worker as installer


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "owner-console"
        self.root.mkdir()
        policy_dir = self.base / "policy"
        policy_dir.mkdir(parents=True)
        self.policy = policy_dir / "sources.json"
        self.parent, self.child = str(uuid4()), str(uuid4())
        self.request = "owner-review-fixture"
        source = self.root / "evidence.json"
        source.write_text('{"scope":"synthetic CI"}')
        self.digest = worker.sha(source.read_bytes())
        self.policy.write_text(json.dumps({self.parent: {"source": "evidence.json", "digest": self.digest}}))
        payload = dict(request=self.request, parent_id=self.parent, instruction="Review the workflow",
                       acceptance="Cite verified evidence", priority="normal", source="evidence.json", digest=self.digest)
        with sqlite3.connect(self.root / "owner.sqlite") as db:
            db.executescript("""
                CREATE TABLE tasks(id TEXT PRIMARY KEY, request TEXT UNIQUE NOT NULL, instruction TEXT NOT NULL,
                acceptance TEXT NOT NULL, source TEXT NOT NULL, digest TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'queued');
                CREATE TABLE owner_reports(task_id TEXT PRIMARY KEY, report TEXT NOT NULL, evidence_path TEXT NOT NULL);
                CREATE TABLE owner_followups(task_id TEXT PRIMARY KEY,parent_id TEXT,priority TEXT,payload_digest TEXT,created_at TEXT);
            """)
            db.execute("INSERT INTO tasks VALUES(?,?,?,?,?,?,?)", (self.parent, "parent", "Parent", "Checks", "evidence.json", self.digest, "completed"))
            db.execute("INSERT INTO tasks VALUES(?,?,?,?,?,?,?)", (self.child, self.request, payload["instruction"], payload["acceptance"], "evidence.json", self.digest, "queued"))
            db.execute("INSERT INTO owner_reports VALUES(?,?,?)", (self.parent, "Verified parent evidence", "parent.txt"))
            db.execute("INSERT INTO owner_followups VALUES(?,?,?,?,?)", (self.child, self.parent, "normal", worker.sha(worker.encode(payload)), "fixture"))
        self.now = 1000
        self.ledger = worker.Ledger(self.base, self.request, policy_file=self.policy, clock=lambda: self.now)
        self.addCleanup(self.ledger.db.close)

    def test_exclusive_claim_and_expired_lease_recovery(self):
        first = self.ledger.claim(self.base / "first", ttl=30)
        replacement = worker.Ledger(self.base, self.request, policy_file=self.policy, clock=lambda: self.now)
        self.addCleanup(replacement.db.close)
        with self.assertRaisesRegex(ValueError, "Another attempt"):
            replacement.claim(self.base / "second")
        self.now += 20
        self.ledger.renew(first[0], first[1], ttl=30)
        self.now += 20
        with self.assertRaises(ValueError):
            replacement.claim(self.base / "second")
        self.now += 31
        second = replacement.claim(self.base / "second")
        self.assertNotEqual(first[1], second[1])
        with self.assertRaisesRegex(ValueError, "lost its lease"):
            self.ledger.renew(first[0], first[1])
        receipt = self.base / "review.json"
        receipt.write_text("fixture receipt")
        with self.assertRaises(ValueError):
            self.ledger.finish(first[0], first[1], "stale report", receipt)
        replacement.finish(second[0], second[1], "Verified review", receipt)
        self.assertIsNone(replacement.claim(self.base / "retry"))
        self.assertEqual(replacement.db.execute("SELECT report FROM owner_reports WHERE task_id=?", (self.child,)).fetchone()[0], "Verified review")
        self.assertEqual(replacement.db.execute("SELECT COUNT(*) FROM owner_reports WHERE task_id=?", (self.child,)).fetchone()[0], 1)

    def test_blocked_attempt_requires_explicit_retry(self):
        claim = self.ledger.claim(self.base / "first")
        receipt = self.base / "blocked.txt"
        receipt.write_text("fixture failure")
        self.ledger.finish(claim[0], claim[1], "Blocked", receipt, completed=False)
        with self.assertRaisesRegex(ValueError, "blocked or cancelled"):
            self.ledger.claim(self.base / "retry")
        second = self.ledger.claim(self.base / "retry", retry=True)
        self.ledger.finish(second[0], second[1], "Verified review", receipt)
        self.assertIsNone(self.ledger.claim(self.base / "repeat"))

    def test_revocation_instruction_drift_and_cancel_reject_submission(self):
        claim = self.ledger.claim(self.base / "attempt")
        policy = self.policy.read_bytes()
        self.policy.write_text("{}")
        with self.assertRaisesRegex(ValueError, "outside approved"):
            self.ledger.renew(claim[0], claim[1])
        self.policy.write_bytes(policy)
        with self.ledger.db:
            self.ledger.db.execute("UPDATE tasks SET instruction='Changed' WHERE id=?", (self.child,))
        with self.assertRaisesRegex(ValueError, "instruction or priority changed"):
            self.ledger.renew(claim[0], claim[1])
        with self.ledger.db:
            self.ledger.db.execute("UPDATE tasks SET instruction='Review the workflow',status='cancelled' WHERE id=?", (self.child,))
        with self.assertRaises(ValueError):
            self.ledger.renew(claim[0], claim[1])

    def test_unowned_report_is_preserved(self):
        claim = self.ledger.claim(self.base / "attempt")
        with self.ledger.db:
            self.ledger.db.execute("INSERT INTO owner_reports VALUES(?,?,?)", (self.child, "Independent report", "independent.txt"))
        receipt = self.base / "receipt"
        receipt.write_text("fixture")
        with self.assertRaisesRegex(ValueError, "different report"):
            self.ledger.finish(claim[0], claim[1], "Overwrite", receipt)
        self.assertEqual(self.ledger.db.execute("SELECT report FROM owner_reports WHERE task_id=?", (self.child,)).fetchone()[0], "Independent report")

    def test_corrupt_receipt_prevents_completed_reuse(self):
        claim = self.ledger.claim(self.base / "attempt")
        receipt = self.base / "receipt"
        receipt.write_text("fixture")
        self.ledger.finish(claim[0], claim[1], "Verified report", receipt)
        receipt.write_text("changed")
        with self.assertRaisesRegex(ValueError, "unverified receipt"):
            self.ledger.claim(self.base / "retry")

    def pipeline(self, main_advances=False):
        (self.base / "fbm-coder-19").mkdir()
        current, candidate = "a" * 40, "b" * 40
        main_calls = 0
        def github(url):
            nonlocal main_calls
            if url.endswith("/commits/main"):
                main_calls += 1
                return {"sha": "c" * 40 if main_advances and main_calls > 1 else current}
            if "/contents/" in url:
                data = b"seeded key\n" if url.endswith(candidate) else b"placeholder\n"
                return {"content": base64.b64encode(data).decode(), "encoding": "base64",
                        "sha": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}
            if "/actions/runs/" in url:
                return {"head_sha": candidate, "status": "completed", "conclusion": "success",
                        "path": worker.WORKFLOW, "html_url": "https://github.com/fixture/run"}
            if "/actions/jobs/" in url:
                return {"run_id": 10, "head_sha": candidate, "conclusion": "success", "html_url": "https://github.com/fixture/job"}
            raise AssertionError(url)
        response = ReviewTests().response()
        fake_engine = compile("(work / 'response.json').write_text(" + repr(json.dumps(response)) + ")", "engine_fixture", "exec")
        config = dict(base=str(self.base), state=str(self.base / "state"), request=self.request,
                      repository="fixture/repo", candidate=candidate, ci_run=10, ci_job=11, policy_file=str(self.policy))
        with patch.object(worker, "engine_code", return_value=fake_engine), patch.object(worker, "health"), \
                patch.object(worker, "cleanup"), patch.object(worker, "github", side_effect=github), \
                patch.object(worker.shutil, "disk_usage", return_value=type("Disk", (), {"free": 100 * 1024**3})()):
            with redirect_stdout(io.StringIO()):
                worker.execute(config)
        return config

    def test_review_pipeline_saves_reopenable_report(self):
        self.pipeline()
        row = self.ledger.db.execute("SELECT t.status,r.report,r.evidence_path FROM tasks t JOIN owner_reports r ON r.task_id=t.id WHERE t.id=?", (self.child,)).fetchone()
        self.assertEqual(row["status"], "completed")
        self.assertIn("Current main checked: " + "a" * 40, row["report"])
        self.assertIn("Candidate reviewed: " + "b" * 40, row["report"])
        receipt = json.loads(Path(row["evidence_path"]).read_text())
        self.assertEqual(receipt["task_id"], self.child)
        self.assertIsNone(self.ledger.claim(self.base / "repeat"))

    def test_installer_preflight_keeps_live_ledger_unchanged(self):
        model = self.base / "models/Qwen3-Coder-30B-A3B-Instruct-Q8_0.gguf"
        model.parent.mkdir()
        model.write_bytes(b"synthetic model fixture")
        args = ["installer", "--base", str(self.base), "--request", self.request,
                "--repository", "fixture/repo", "--candidate", "b" * 40, "--ci-run", "10", "--ci-job", "11"]
        mounts = [{"Destination": "/service", "Type": "bind", "RW": False, "Source": str(self.policy.parent)}]
        with patch("sys.argv", args), patch.object(installer.worker, "engine_code"), \
                patch.object(installer.subprocess, "run") as commands, \
                patch.object(installer.subprocess, "check_output", return_value=json.dumps(mounts)), \
                patch.object(installer.Path, "home", return_value=self.base), redirect_stdout(io.StringIO()):
            installer.main()
        self.assertEqual(self.ledger.db.execute("SELECT status FROM tasks WHERE id=?", (self.child,)).fetchone()[0], "queued")
        self.assertEqual(self.ledger.db.execute("SELECT COUNT(*) FROM owner_reports WHERE task_id=?", (self.child,)).fetchone()[0], 0)
        config = json.loads((self.base / "owner-ci-review/config.json").read_text())
        self.assertEqual(config["policy_file"], str(self.policy))
        self.assertTrue((self.base / "owner-ci-review/owner-before-worker.sqlite").is_file())
        self.assertIn("--no-block", commands.call_args.args[0])

    def test_main_drift_saves_blocked_report(self):
        with self.assertRaisesRegex(ValueError, "Main advanced"):
            self.pipeline(main_advances=True)
        row = self.ledger.db.execute("SELECT t.status,r.report FROM tasks t JOIN owner_reports r ON r.task_id=t.id WHERE t.id=?", (self.child,)).fetchone()
        self.assertEqual(row["status"], "blocked")
        self.assertIn("Main advanced", row["report"])


class ReviewTests(unittest.TestCase):
    def response(self, **changes):
        payload = dict(base_commit="a"*40, candidate_commit="b"*40, historical_ci_passed=True,
                       current_base_ci_verified=False, observations=[dict(source="candidate_workflow", quote="seeded key", comment="Uses the seeded key")])
        payload.update(changes)
        return {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(payload)}}]}

    def test_only_grounded_current_claims_are_accepted(self):
        sources = {"candidate_workflow": "Use the seeded key"}
        worker.validate_review(self.response(), "a"*40, "b"*40, sources)
        for changes in (dict(current_base_ci_verified=True), dict(historical_ci_passed="true"),
                        dict(base_commit="c"*40), dict(observations=[dict(source="candidate_workflow", quote="invented quote", comment="Claim")] )):
            with self.assertRaises(ValueError):
                worker.validate_review(self.response(**changes), "a"*40, "b"*40, sources)

    def test_launcher_fails_closed_if_source_does_not_match(self):
        with TemporaryDirectory() as temp:
            file = Path(temp) / "worker.py"
            file.write_text("try:\n    prepare()\n    print('unverified')\n    choice = {}\nfinally:\n    pass\n")
            with self.assertRaisesRegex(ValueError, "differs from"):
                worker.engine_code(file)


if __name__ == "__main__":
    unittest.main()
