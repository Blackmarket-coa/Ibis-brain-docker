from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sqlite3
import unittest
from unittest.mock import patch

import followups
import owner_review_worker as common
import owner_task_dispatch as dispatch
import test_owner_review_worker as fixtures


class DispatchTests(unittest.TestCase):
    def setUp(self):
        fixtures.LedgerTests.setUp(self)
        with self.ledger.db:
            self.ledger.db.execute("UPDATE tasks SET request=? WHERE id=?", (followups.FBM_PARENT, self.parent))
        self.params = dict(request="owner-mobile-fixture", parent_request=followups.FBM_PARENT,
                           instruction=followups.MOBILE_INSTRUCTION, acceptance=followups.MOBILE_ACCEPTANCE,
                           priority="normal", execution_profile=dispatch.PROFILE, start_paused=True)

    def create(self, **changes):
        return followups.create_followup(self.root / "owner.sqlite", self.policy, **{**self.params, **changes})

    def control(self, action, control_id=None, **changes):
        return followups.control_followup(self.root / "owner.sqlite", self.policy,
            request_name=self.params["request"], control_id=control_id or (action + "-fixture"), action=action, **changes)

    def job(self):
        job = dispatch.JobLedger(self.base, self.params["request"], policy_file=self.policy, clock=lambda: self.now)
        self.addCleanup(job.db.close)
        return job

    def test_concurrent_create_retry_profile_and_scope(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.create(), range(2)))
        self.assertEqual({r["outcome"] for r in results}, {"created", "existing"})
        self.assertEqual(len({r["task"]["id"] for r in results}), 1)
        self.assertEqual(results[0]["task"]["status"], "paused")
        for changes in ({"execution_profile": None}, {"start_paused": False}, {"instruction": "Deploy production"},
                        {"execution_profile": "shell"}, {"parent_request": "missing"}, {"priority": "high"}):
            with self.assertRaises(ValueError):
                self.create(**changes)

    def test_pause_priority_and_retry_creation_remain_idempotent(self):
        task = self.create()["task"]
        self.assertIsNone(dispatch.select_request(self.base, self.now))
        self.control("priority", priority="urgent")
        self.assertEqual(self.create()["priority"], "urgent")
        self.control("resume")
        self.assertEqual(dispatch.select_request(self.base, self.now), task["request"])
        repeated = self.control("priority", priority="urgent")
        self.assertEqual(repeated["outcome"], "existing")
        self.assertEqual(repeated["current_task"]["status"], "queued")
        with self.assertRaises(ValueError):
            self.control("cancel", control_id="priority-fixture")

    def test_pause_revokes_active_lease_and_old_control_does_not_repause(self):
        self.create()
        self.control("resume")
        job = self.job()
        claim = job.claim(self.base / "attempt")
        self.control("pause")
        receipt = self.base / "receipt"
        receipt.write_text("fixture")
        with self.assertRaises(ValueError):
            job.finish(claim[0], claim[1], "stale", receipt)
        self.assertIsNone(dispatch.select_request(self.base, self.now))
        self.control("resume", control_id="resume-2")
        self.assertEqual(self.control("pause")["current_task"]["status"], "queued")
        replacement = job.claim(self.base / "replacement")
        self.assertNotEqual(claim[1], replacement[1])
        self.control("cancel")
        with self.assertRaises(ValueError):
            job.renew(replacement[0], replacement[1])
        self.assertIsNone(dispatch.select_request(self.base, self.now))

    def test_blocked_requires_owner_retry_and_review_receipt_is_not_requeued(self):
        self.create(start_paused=False)
        job = self.job()
        claim = job.claim(self.base / "attempt")
        receipt = self.base / "receipt"
        receipt.write_text("fixture")
        job.finish(claim[0], claim[1], "Blocked", receipt, completed=False)
        self.assertIsNone(dispatch.select_request(self.base, self.now))
        self.control("retry")
        replacement = job.claim(self.base / "replacement")
        job.finish(replacement[0], replacement[1], "Patch", receipt, status="awaiting_review")
        self.assertIsNone(dispatch.select_request(self.base, self.now))
        self.assertIsNone(job.claim(self.base / "repeat"))

    def test_priority_selection_and_lease_recovery(self):
        self.create(start_paused=False)
        self.create(request="urgent-job", start_paused=False, priority="urgent")
        self.assertEqual(dispatch.select_request(self.base, self.now), "urgent-job")
        job = dispatch.JobLedger(self.base, "urgent-job", policy_file=self.policy, clock=lambda: self.now)
        self.addCleanup(job.db.close)
        first = job.claim(self.base / "attempt", ttl=10)
        self.assertEqual(dispatch.select_request(self.base, self.now), self.params["request"])
        self.now += 11
        self.assertEqual(dispatch.select_request(self.base, self.now), "urgent-job")
        second = job.claim(self.base / "replacement")
        with self.assertRaises(ValueError):
            job.renew(first[0], first[1])
        self.assertNotEqual(first[1], second[1])

    def test_profile_withdrawal_prevents_result_submission(self):
        task = self.create(start_paused=False)["task"]
        job = self.job()
        claim = job.claim(self.base / "attempt")
        with job.db:
            job.db.execute("UPDATE owner_execution SET profile=NULL WHERE task_id=?", (task["id"],))
        with self.assertRaisesRegex(ValueError, "No qualified"):
            job.renew(claim[0], claim[1])

    def pipeline(self, *, fails=False, advances=False, cancel=False):
        self.create(start_paused=False)
        (self.base / "fbm-coder-19").mkdir()
        calls = 0
        source = b"before();\n"
        def github(url):
            nonlocal calls
            calls += 1
            return {"sha": "b"*40 if advances and calls > 1 else "a"*40}
        def suite(work, label):
            (work / (label + ".tap")).write_text("trusted fixture test result")
            if cancel and label == "baseline":
                self.control("cancel")
            return not (fails and label == "baseline")
        response = {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps({"edits": [{"old": "before();", "new": "after();"}]})}}]}
        engine = compile("(work / 'response.json').write_text(" + repr(json.dumps(response)) + ")", "fixture", "exec")
        tests = {p.name: common.sha(p.read_bytes()) for p in (Path(dispatch.__file__).parent / "mobile-tests").iterdir()}
        config = dict(base=str(self.base), policy_file=str(self.policy), trusted_tests=tests)
        with patch.object(common, "github", side_effect=github), patch.object(dispatch, "read_file", return_value=source), \
                patch.object(dispatch, "suite", side_effect=suite), patch.object(common, "health"), \
                patch.object(dispatch, "cleanup"), patch.object(common, "engine_code", return_value=engine) as launch, \
                patch.object(common.shutil, "disk_usage", return_value=type("Disk", (), {"free": 100*1024**3})()), \
                redirect_stdout(io.StringIO()):
            dispatch.execute(config)
        row = self.ledger.db.execute("SELECT t.status,r.report,r.evidence_path FROM tasks t JOIN owner_reports r ON t.id=r.task_id WHERE t.request=?", (self.params["request"],)).fetchone()
        return row, launch.call_count

    def test_already_passing_main_skips_model_and_saves_report(self):
        row, calls = self.pipeline()
        self.assertEqual(calls, 0)
        self.assertEqual(row["status"], "completed")
        self.assertIn("No edit or model generation was needed", row["report"])
        self.assertEqual(json.loads(Path(row["evidence_path"]).read_text())["checked_main"], "a"*40)

    def test_reproduced_bug_creates_patch_and_awaits_review(self):
        row, calls = self.pipeline(fails=True)
        self.assertEqual(calls, 1)
        self.assertEqual(row["status"], "awaiting_review")
        receipt = json.loads(Path(row["evidence_path"]).read_text())
        patch_path = Path(row["evidence_path"]).parent / "candidate.patch"
        self.assertIn("+after();", patch_path.read_text())
        self.assertEqual(receipt["artifacts"]["candidate.patch"], common.sha(patch_path.read_bytes()))

    def test_main_drift_blocks_instead_of_submitting_stale_patch(self):
        with self.assertRaisesRegex(ValueError, "Main advanced"):
            self.pipeline(fails=True, advances=True)
        self.assertEqual(self.ledger.db.execute("SELECT status FROM tasks WHERE request=?", (self.params["request"],)).fetchone()[0], "blocked")

    def test_cancel_during_check_preserves_owner_status(self):
        with self.assertRaises(ValueError):
            self.pipeline(cancel=True)
        row = self.ledger.db.execute("SELECT id,status FROM tasks WHERE request=?", (self.params["request"],)).fetchone()
        self.assertEqual(row["status"], "cancelled")
        self.assertIsNone(self.ledger.db.execute("SELECT * FROM owner_reports WHERE task_id=?", (row["id"],)).fetchone())


class EditTests(unittest.TestCase):
    def test_rejects_incomplete_ambiguous_and_oversized_edits(self):
        def response(edits, reason="stop"):
            return {"choices": [{"finish_reason": reason, "message": {"content": json.dumps({"edits": edits})}}]}
        for edits, reason in (([{"old":"x", "new":"y"}], "length"),
                              ([{"old":"missing", "new":"y"}], "stop"),
                              ([{"old":"x", "new":"y"}], "stop"),
                              ([{"old":"xx", "new":"a"*3001}], "stop")):
            with self.assertRaises(ValueError):
                dispatch.apply_edits("xx", response(edits, reason))
        self.assertEqual(dispatch.apply_edits("old", response([{"old":"old", "new":"new"}])), "new")


if __name__ == "__main__":
    unittest.main()
