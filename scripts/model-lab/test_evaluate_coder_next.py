import copy
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import evaluate_coder_next as lab


def host_report(passed=True):
    return {"passed": passed, "runtime_exit": 0, "assertions": 1,
            "groups": [{"name": name, "passed": passed} for name in lab.checks.GROUPS]}


def audit_report(passed=True):
    return {"runtime_exit": 0, "historical_fixed_cases": {"passed": True},
            "expanded": {"passed": passed, "assertions": 1, "operations": 1,
                         "groups": [{"name": name, "passed": passed} for name in lab.IDENTITY_GROUPS]}}


class WorkflowTests(unittest.TestCase):
    def run_workflow(self, fail=None, source=None):
        events, report = [], {}
        def verify(label, files, seed):
            events.append(label)
            return host_report(label != "baseline" and label != fail)
        def audit(label, files):
            events.append(label)
            return audit_report(label != "alias-mutation" and label != fail)
        def author():
            events.append("author")
            return copy.deepcopy(lab.REFERENCE if source is None else source), {"receipt": {}}
        lab.one_attempt(verify, audit, author, (11, 22), report)
        return events, report

    def test_one_author_after_controls_passes_only_to_awaiting_review(self):
        events, result = self.run_workflow()
        self.assertEqual(events, ["baseline", "reference", "reference-held", "reference-expanded",
                                  "alias-mutation", "author", "candidate", "candidate-held", "candidate-expanded"])
        self.assertTrue(result["task_checks_passed"])
        self.assertEqual(result["status"], "awaiting_review")
        self.assertTrue(result["known_disclosed_development_task"])
        self.assertFalse(result["unseen_task_qualified"])
        self.assertEqual(result["author_generations_started"], 1)
        self.assertEqual(result["max_feedback_repairs"], 0)
        self.assertEqual(result["max_review_generations"], 0)

    def test_development_or_held_failure_stops_without_retry_or_later_checks(self):
        for stage, absent in (("candidate", "candidate-held"), ("candidate-held", "candidate-expanded")):
            events, result = self.run_workflow(fail=stage)
            self.assertFalse(result["task_checks_passed"])
            self.assertEqual(result["status"], "blocked")
            self.assertEqual(events.count("author"), 1)
            self.assertNotIn(absent, events)

    def test_expanded_identity_failure_cannot_hide_behind_ten_group_pass(self):
        events, result = self.run_workflow(fail="candidate-expanded")
        self.assertTrue(result["development"]["passed"])
        self.assertTrue(result["held_sequence"]["passed"])
        self.assertFalse(result["task_checks_passed"])
        self.assertEqual(events.count("author"), 1)

    def test_reference_failure_or_surviving_mutation_prevents_generation(self):
        for stage in ("reference", "reference-held", "reference-expanded"):
            with self.assertRaises(ValueError):
                self.run_workflow(fail=stage)
        calls = []
        def author():
            calls.append("unexpected")
        with self.assertRaises(ValueError):
            lab.one_attempt(lambda label, *args: host_report(label != "baseline"),
                            lambda *args: audit_report(True), author, (1, 2), {})
        self.assertEqual(calls, [])

    def test_unchanged_patch_and_invalid_seed_pair_never_get_a_retry(self):
        with self.assertRaisesRegex(ValueError, "Unchanged"):
            self.run_workflow(source=lab.BASELINE)
        for seeds in ((1, 1), (True, 2), [1, 2], (1, -1)):
            with self.assertRaises(ValueError):
                lab.one_attempt(None, None, None, seeds, {})

    def test_audit_requires_complete_consistent_host_evidence(self):
        self.assertTrue(lab.audit_passed(audit_report()))
        self.assertFalse(lab.audit_passed(audit_report(False)))
        for change in ({"runtime_exit": True}, {"runtime_exit": 1}, {"runtime_error": "failed"},
                       {"expanded": {"passed": True}}, {"historical_fixed_cases": {"passed": False}}):
            with self.assertRaises(ValueError):
                lab.audit_passed({**audit_report(), **change})

    def test_prompt_contract_and_frozen_oracle_remain_the_historical_ones(self):
        scripts = Path(lab.benchmark.__file__).parent
        lab.reuse.verify_oracle(scripts)
        self.assertIn("Inventory.take atomically claims", lab.CONTRACT)
        self.assertIn("Different tuples must not", lab.CONTRACT)
        self.assertIn("same frozen receipt object", lab.CONTRACT)


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()

    def test_compatibility_binding_rejects_changed_bytes_and_hash_consistent_wrong_claims(self):
        p = self.base / lab.COMPAT_PATH
        p.parent.mkdir(parents=True)
        fields = {"stage": "coder-next-compatibility-68", "passed": True,
            "compatibility_smoke_passed": True, "engine_ready": True, "models_evaluated": True,
            "model_qualified": False, "chat_smoke_requests": 1, "owned_containers_cleaned": True,
            "automatic_coding_enabled": False, "production_services_changed": False,
            "acquisition_sha256": lab.compatibility.ACQUISITION_SHA}
        p.write_text(json.dumps(fields))
        sha = hashlib.sha256(p.read_bytes()).hexdigest()
        with patch.object(lab, "COMPAT_SHA", sha):
            lab.bind_compatibility(self.base)
            p.write_text(json.dumps({**fields, "passed": False}))
            with self.assertRaises(ValueError):
                lab.bind_compatibility(self.base)
        for change in ({"passed": 1}, {"model_qualified": True}, {"chat_smoke_requests": 2},
                       {"owned_containers_cleaned": False}, {"guard_error_type": "ValueError"}):
            p.write_text(json.dumps({**fields, **change}))
            with patch.object(lab, "COMPAT_SHA", hashlib.sha256(p.read_bytes()).hexdigest()):
                with self.assertRaises(ValueError):
                    lab.bind_compatibility(self.base)

    def test_new_engine_uses_only_split_model_readonly_and_same_adapter_alias(self):
        calls = []
        class Session:
            def guard(self):
                pass
            def create(self, suffix, image, options, command, **kwargs):
                calls.append((suffix, image, options, command, kwargs))
                return suffix + "-id"
        controller = SimpleNamespace(session=Session())
        with patch.object(lab.compatibility, "read_acquisition"), \
             patch.object(lab.compatibility, "verify_images"), \
             patch.object(lab.compatibility, "verify_model", return_value=self.base), \
             patch.object(lab.compatibility, "memory_available", return_value=200 * 1024**3), \
             patch.object(lab.compatibility, "request", return_value={"status": 200, "body": {"status": "ok"}}), \
             patch.object(lab.isolation, "docker", return_value=json.dumps([{"State": {"Running": True}}])):
            self.assertEqual(lab.ready_engine(controller, self.base, {}), ("engine-id", "http-id"))
        self.assertEqual(calls[0][4]["mounts"], {"/models": (str(self.base), False)})
        self.assertEqual(calls[0][4]["memory"], 96 * 1024**3)
        self.assertIsNone(calls[0][4]["cpus"])
        self.assertIn("8192", calls[0][3])
        self.assertIn("Qwen-Coder-Tools", calls[0][3])
        self.assertEqual(calls[1][4]["network"], "container:engine-id")

    def test_durable_attempt_marker_blocks_second_trial_without_touching_first(self):
        for name in ("models", "coder-tools", "fbm-coder-19"):
            (self.base / name).mkdir()
        with patch("sys.argv", ["evaluate", "--base", str(self.base)]), \
             patch.object(lab.acquisition, "guard"), patch.object(lab, "bind_compatibility", return_value={}), \
             patch.object(lab.compatibility, "read_acquisition"), patch.object(lab.compatibility, "verify_images"), \
             patch.object(lab.reuse, "verify_oracle"), patch.object(lab.reuse, "verified_prior", return_value={}), \
             patch.object(lab.application, "qualified_application", return_value={}), \
             patch.object(lab.reuse, "verify_image"), patch.object(lab.isolation, "docker", return_value='[{}]'), \
             patch.object(lab, "evaluate", return_value={"passed": True}) as evaluate:
            lab.main()
            marker = (self.base / "coder-tools/coder-69-once").read_bytes()
            with self.assertRaises(FileExistsError):
                lab.main()
            self.assertEqual(evaluate.call_count, 1)
            self.assertEqual((self.base / "coder-tools/coder-69-once").read_bytes(), marker)

    def test_cleanup_and_final_guard_failure_invalidate_task_success(self):
        for failure in ("cleanup", "guard", "malformed-response", None):
            work = self.base / (failure or "success")
            work.mkdir()
            def fake_workflow(verify, audit, author, seeds, report):
                report.update(task_checks_passed=True, status="awaiting_review")
                p = work / "author/state/response.json"
                p.parent.mkdir(parents=True)
                p.write_text('[]' if failure == "malformed-response" else '{"usage":{"completion_tokens":10}}')
            closed = []
            class Controller:
                def __init__(self, *args):
                    self.session = SimpleNamespace(source_guard=lambda: None)
                def close(self):
                    closed.append(True)
                    if failure == "cleanup":
                        raise ValueError("owned cleanup failed")
            with patch.object(lab, "NextBenchmark", Controller), patch.object(lab, "one_attempt", side_effect=fake_workflow), \
                 patch.object(lab.acquisition, "guard", side_effect=ValueError("guard failed") if failure == "guard" else None), \
                 patch.object(lab, "bind_compatibility"), patch.object(lab.compatibility, "read_acquisition"), \
                 patch.object(lab.reuse, "verify_oracle"), patch.object(lab.application, "qualified_application", return_value={}), \
                 patch.object(lab.reuse, "verified_prior", return_value={"sequences": (1, 2)}):
                result = lab.evaluate(self.base, work, {"sequences": (1, 2)}, {}, {})
            self.assertEqual(closed, [True])
            self.assertEqual(result["passed"], failure is None)
            self.assertFalse(result["model_qualified"])
            self.assertFalse(result["automatic_coding_enabled"])
            self.assertFalse(result["production_services_changed"])


class NativeControls(unittest.TestCase):
    def audit_local(self, files):
        # Trusted reference and deliberately wrong control only; model output runs in Docker.
        from reservation_verifier import Protocol, Verifier
        from identity_diagnostic import IdentityAudit
        with tempfile.TemporaryDirectory() as root:
            for name, source in files.items():
                Path(root, name).write_text(source)
            process = subprocess.Popen(["node", "--experimental-vm-modules",
                str(Path(lab.benchmark.__file__).parent / "reservation-benchmark/worker.mjs"), root],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
            try:
                protocol = Protocol(process)
                Verifier(protocol, 0).keys()
                expanded = IdentityAudit(protocol).run()
                return {"runtime_exit": 0, "historical_fixed_cases": {"passed": True}, "expanded": expanded}
            finally:
                process.kill()
                process.communicate(timeout=5)

    def test_real_node_reference_passes_expanded_identity_while_old_false_fix_is_rejected(self):
        self.assertTrue(lab.audit_passed(self.audit_local(lab.REFERENCE)))
        mutant = {**lab.REFERENCE, "keys.mjs": lab.REFERENCE["keys.mjs"].replace(
            "return JSON.stringify([owner, requestId]);",
            "return owner.replace(/:/g, '%3A') + ':' + requestId.replace(/:/g, '%3A');")}
        self.assertFalse(lab.audit_passed(self.audit_local(mutant)))


if __name__ == "__main__":
    unittest.main()
