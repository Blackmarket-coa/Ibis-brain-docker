import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import evaluate_structured_next as lab


class StructuredTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def response(self, *, reason="stop", tokens=100):
        return {"choices": [{"finish_reason": reason, "message": {"role": "assistant",
                "content": json.dumps({"files": lab.previous.REFERENCE})}}],
                "usage": {"completion_tokens": tokens, "prompt_tokens": 100}}

    def test_publisher_three_values_and_explicit_filter_choices_are_separate_and_fixed(self):
        settings = lab.sampling()
        self.assertEqual((settings["temperature"], settings["top_p"], settings["top_k"]), (1.0, .95, 40))
        self.assertEqual(settings["seed"], 1)
        self.assertEqual(settings["min_p"], 0)
        self.assertEqual(settings["repeat_penalty"], 1)
        settings["temperature"] = 9
        self.assertEqual(lab.sampling()["temperature"], 1)

    def test_packet_requires_three_complete_files_without_feedback_reference_or_prior_response(self):
        packet = lab.packet()
        schema = packet["response_format"]["json_schema"]["schema"]["properties"]["files"]
        self.assertEqual(set(schema["required"]), set(lab.previous.BASELINE))
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(packet["max_tokens"], 3072)
        self.assertFalse(packet["cache_prompt"])
        self.assertNotIn("tools", packet)
        content = json.dumps(packet["messages"])
        self.assertNotIn("return JSON.stringify([owner, requestId]);", content)
        self.assertNotIn("model_omission", content)
        self.assertNotIn("Development checks failed", content)
        self.assertNotIn(lab.FAILED_SHA, content)
        self.assertIn("Inventory.take atomically claims", content)
        self.assertIn("Different tuples must not", content)
        self.assertEqual(len(packet["messages"]), 2)
        self.assertLess(len(json.dumps(packet).encode()), 48000)

    def generate(self, value):
        seen = []
        class Process:
            def __init__(self, args, **kwargs):
                seen.append(json.load(kwargs["stdin"]))
                kwargs["stdout"].write(json.dumps(value).encode())
                self.returncode = 0
            def poll(self):
                return self.returncode
        class Session:
            def guard(self):
                pass
            def wait(self, process, timeout):
                self.timeout = timeout
        with patch.object(lab.sp, "Popen", Process), \
             patch.object(lab.previous.sampler, "effective_sampling", return_value={"verified": True}) as sampling:
            result = lab.generate(Session(), "owned-client", self.root / "author", json.dumps(lab.packet()).encode())
            self.assertEqual(sampling.call_args.args[-1], lab.sampling())
        self.assertEqual(seen, [lab.packet()])
        return result

    def test_one_direct_request_returns_validated_sources_and_usage_without_executing_them(self):
        files, metadata = self.generate(self.response())
        self.assertEqual(files, lab.previous.REFERENCE)
        self.assertEqual(metadata["usage"]["completion_tokens"], 100)
        self.assertFalse((self.root / "edits").exists())
        self.assertEqual(metadata["finish_reason"], "stop")

    def test_changed_or_unreleased_packet_stops_before_transport_or_state_creation(self):
        with patch.object(lab.sp, "Popen") as process:
            for value in (b"{}", "not bytes"):
                with self.assertRaises(ValueError):
                    lab.generate(None, None, self.root / "author", value)
            process.assert_not_called()
        self.assertFalse((self.root / "author").exists())

    def test_truncated_or_over_budget_response_is_not_a_candidate(self):
        for index, value in enumerate((self.response(reason="length"), self.response(tokens=3073),
                                       self.response(tokens=True))):
            directory = self.root / str(index)
            directory.mkdir()
            original = self.root
            self.root = directory
            try:
                with self.assertRaises(ValueError):
                    self.generate(value)
            finally:
                self.root = original

    def test_effective_profile_rejects_greedy_ignored_filter_and_wrong_output_budget(self):
        params = {**lab.sampling(), "n_predict": 3072,
            "samplers": ["penalties", "dry", "top_n_sigma", "top_k", "typ_p", "top_p", "min_p", "xtc", "temperature"]}
        good = [{"id": 0, "is_processing": False, "params": params}]
        lab.previous.sampler.verify_sampling_slots(good, lab.sampling())
        for key, value in (("temperature", 0), ("min_p", .05), ("top_k", 20), ("n_predict", 4096)):
            bad = copy.deepcopy(good)
            bad[0]["params"][key] = value
            with self.assertRaises(ValueError):
                lab.previous.sampler.verify_sampling_slots(bad, lab.sampling())

    def failed_fixture(self):
        root = self.root / Path(lab.FAILED_PATH).parent
        root.mkdir(parents=True)
        sources = {
            "author/state/request.json": json.dumps({"temperature": 0, "max_tokens": 3072}),
            "author/state/response.json": json.dumps(self.response(tokens=1169)),
            "edits/keys.mjs": lab.previous.BASELINE["keys.mjs"], "candidate.patch": "synthetic patch"}
        hashes = {}
        for name, text in sources.items():
            p = root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
            hashes[name] = hashlib.sha256(p.read_bytes()).hexdigest()
        failed = {"keys", "conservation", "owner_isolation", "sequential_properties"}
        report = {"stage": "coder-next-reservations-69", "passed": False, "models_evaluated": True,
            "owned_containers_cleaned": True, "task_checks_passed": False, "max_candidate_generations": 1,
            "author_generations_started": 1, "max_feedback_repairs": 0, "max_review_generations": 0,
            "status": "blocked", "development": {"groups": [{"name": name, "passed": name not in failed}
                for name in lab.checks.GROUPS]}, "files": hashes,
            "author": {"receipt": {"completed": True, "denied_edits": [],
                "application": {"declared_edit_paths": ["inventory.mjs", "reservations.mjs"]}}}}
        p = root / "manifest.json"
        p.write_text(json.dumps(report))
        return p, report

    def test_failed_trial_binding_confirms_completed_omission_and_detects_source_changes(self):
        p, report = self.failed_fixture()
        with patch.object(lab, "FAILED_SHA", hashlib.sha256(p.read_bytes()).hexdigest()):
            binding = lab.bind_failed_attempt(self.root)
            self.assertEqual(len(binding["files"]), 4)
            (p.parent / "edits/keys.mjs").write_text("changed")
            with self.assertRaises(ValueError):
                lab.bind_failed_attempt(self.root)

    def test_hash_consistent_wrong_prior_claim_cannot_qualify(self):
        p, report = self.failed_fixture()
        report["max_candidate_generations"] = True
        p.write_text(json.dumps(report))
        with patch.object(lab, "FAILED_SHA", hashlib.sha256(p.read_bytes()).hexdigest()):
            with self.assertRaises(ValueError):
                lab.bind_failed_attempt(self.root)

    def test_new_budget_marker_cannot_reset_or_reuse_spent_trial(self):
        for name in ("models", "fbm-coder-19", "coder-tools"):
            (self.root / name).mkdir()
        old = self.root / "coder-tools/coder-69-once"
        old.write_text("retained failed attempt")
        with patch("sys.argv", ["evaluate", "--base", str(self.root)]), \
             patch.object(lab.acquisition, "guard"), patch.object(lab, "bind_failed_attempt", return_value={}), \
             patch.object(lab.previous, "bind_compatibility", return_value={}), \
             patch.object(lab.compatibility, "read_acquisition"), patch.object(lab.compatibility, "verify_images"), \
             patch.object(lab.reuse, "verify_oracle"), patch.object(lab.reuse, "verified_prior", return_value={}), \
             patch.object(lab, "evaluate", return_value={"passed": True}) as evaluate:
            lab.main()
            with self.assertRaises(FileExistsError):
                lab.main()
            self.assertEqual(evaluate.call_count, 1)
        self.assertEqual(old.read_text(), "retained failed attempt")

    def test_cleanup_failure_cannot_publish_task_success(self):
        closed = []
        class Controller:
            def __init__(self, *args):
                from types import SimpleNamespace
                self.session = SimpleNamespace(source_guard=lambda: None)
            def close(self):
                closed.append(True)
                raise ValueError("cleanup failed")
        def workflow(verify, audit, author, seeds, report):
            report.update(task_checks_passed=True, status="awaiting_review")
            p = self.root / "author/response.json"
            p.parent.mkdir()
            p.write_text(json.dumps(self.response()))
        with patch.object(lab, "StructuredBenchmark", Controller), patch.object(lab.previous, "one_attempt", side_effect=workflow), \
             patch.object(lab.acquisition, "guard"), patch.object(lab, "bind_failed_attempt", return_value={}), \
             patch.object(lab.previous, "bind_compatibility", return_value={}), patch.object(lab.compatibility, "read_acquisition"), \
             patch.object(lab.reuse, "verify_oracle"), patch.object(lab.reuse, "verified_prior", return_value={"sequences": (1, 2)}):
            result = lab.evaluate(self.root, self.root, {"sequences": (1, 2)}, {}, {})
        self.assertEqual(closed, [True])
        self.assertTrue(result["task_checks_passed"])
        self.assertFalse(result["passed"])
        self.assertFalse(result["model_qualified"])
        self.assertEqual(result["status"], "blocked")


if __name__ == "__main__":
    unittest.main()
