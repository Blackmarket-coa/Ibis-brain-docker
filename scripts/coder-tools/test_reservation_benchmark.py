import copy
import json
from pathlib import Path
import shutil
import subprocess as sp
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import reservation_contracts as contracts
import qualify_reservation_benchmark as runner
from reservation_benchmark import BASELINE, REFERENCE
from reservation_verifier import Protocol, Verifier


def response(value):
    return {"choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": json.dumps(value)}}]}


def run_local(files, seed=20261203):
    # Trusted fixture/mutant controls only. Generated model code runs in Docker.
    with tempfile.TemporaryDirectory() as directory:
        for name, text in files.items():
            Path(directory, name).write_text(text)
        process = sp.Popen(["node", "--experimental-vm-modules",
            str(Path(__file__).with_name("reservation-benchmark") / "worker.mjs"), directory],
            stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.PIPE, bufsize=0)
        try:
            return Verifier(Protocol(process), seed).run()
        finally:
            process.kill(); process.communicate(timeout=5)


class EditContractTests(unittest.TestCase):
    def test_extra_paths_duplicates_truncation_and_runtime_apis_cannot_be_applied(self):
        contracts.candidate(response({"files": REFERENCE}))
        for name in ("../keys.mjs", "test.mjs", "/tmp/keys.mjs"):
            files = dict(REFERENCE); files[name] = "export const x=1"
            with self.assertRaises(ValueError): contracts.candidate(response({"files": files}))
        for value in ("process.exit(0)", "await import('node:fs');\nglobalThis.foo=1", "\x00", "x"*2001):
            files = dict(REFERENCE); files["keys.mjs"] = value
            with self.assertRaises(ValueError): contracts.candidate(response({"files": files}))
        duplicate = response({"files": REFERENCE})
        duplicate["choices"][0]["message"]["content"] = '{"files":{},"files":{}}'
        with self.assertRaises(ValueError): contracts.candidate(duplicate)
        for reason in ("length", "tool_calls", None):
            broken = response({"files": REFERENCE}); broken["choices"][0]["finish_reason"] = reason
            with self.assertRaises(ValueError): contracts.candidate(broken)

    def grounded_review(self):
        return {"disposition": "approve", "limitations": "Cannot execute tests; same model, new messages.",
            "observations": [{"area": area, "path": path, "quote": REFERENCE[path].splitlines()[0],
                "comment": "Grounded observation for independent host verification."}
                for area, path in (("identity", "keys.mjs"), ("inventory", "inventory.mjs"),
                                   ("idempotency", "reservations.mjs"))]}

    def test_fresh_review_requires_all_areas_and_exact_candidate_quotes(self):
        good = self.grounded_review(); contracts.review(response(good), REFERENCE)
        for mutate in (lambda r: r["observations"][0].update(quote="fabricated source text"),
                       lambda r: r["observations"][0].update(path="../keys.mjs"),
                       lambda r: r["observations"].pop(),
                       lambda r: r["observations"][1].update(area="identity")):
            bad = copy.deepcopy(good); mutate(bad)
            with self.assertRaises(ValueError): contracts.review(response(bad), REFERENCE)
        good["disposition"] = "needs_changes"
        self.assertEqual(contracts.review(response(good), REFERENCE)["disposition"], "needs_changes")

    def test_reviewer_context_has_no_author_explanation_reference_or_test_results(self):
        messages = runner.review_messages(BASELINE)
        self.assertEqual([message["role"] for message in messages], ["system", "user"])
        content = json.dumps(messages)
        self.assertNotIn("verification_seed", content)
        self.assertNotIn("baseline_failed", content)
        self.assertNotIn("this.levels.set(sku, this.stock(sku) + quantity)", content)
        self.assertNotIn("host-verification.json", content)

    def test_forged_or_incomplete_prior_receipt_cannot_start_benchmark(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory); root = base / "coder-tools/prior"; root.mkdir(parents=True)
            path = root / "manifest.json"
            for value in ({}, {"stage": "adversarial-source-withdrawal-fixtures", "models_evaluated": True,
                    "worker_connected": False, "automatic_coding_enabled": False, "results": []}):
                path.write_text(json.dumps(value))
                with self.assertRaises(ValueError): contracts.prior_receipt(base, path)


@unittest.skipUnless(shutil.which("node"), "Trusted JavaScript fixture controls require Node")
class IndependentVerifierTests(unittest.TestCase):
    def test_real_node_reference_passes_all_groups_on_distinct_randomized_sequences(self):
        for seed in (11, 20261203, 99182):
            result = run_local(REFERENCE, seed)
            self.assertTrue(result["passed"], result)
            self.assertEqual(len(result["groups"]), 10)
            self.assertGreater(result["assertions"], 400)

    def test_original_defects_fail_independently_of_a_model_claim(self):
        result = run_local(BASELINE)
        self.assertFalse(result["passed"])
        failed = {group["name"] for group in result["groups"] if not group["passed"]}
        self.assertTrue({"keys", "invalid_quantities", "conservation", "duplicate_concurrency"} <= failed)

    def test_focused_mutants_cannot_hide_behind_a_working_receipt_freeze(self):
        mutations = [
            ("keys.mjs", "return JSON.stringify([owner, requestId]);", "return owner + ':' + requestId;", "keys"),
            ("inventory.mjs", "this.levels.set(sku, available - quantity);\n    try { await this.beforeCommit(sku, quantity); }",
             "try { await this.beforeCommit(sku, quantity); this.levels.set(sku, available - quantity); }", "conservation"),
            ("reservations.mjs", "if (prior.payload !== payload) throw new Error('request conflict');", "", "conflicting_payloads"),
            ("reservations.mjs", "if (this.entries.get(key) === entry) this.entries.delete(key);", "", "transient_retry"),
            ("inventory.mjs", "this.levels.set(sku, this.stock(sku) + quantity);", "this.levels.set(sku, available);", "rollback_interleaving"),
        ]
        for path, old, new, expected_group in mutations:
            with self.subTest(defect=expected_group):
                files = dict(REFERENCE); self.assertEqual(files[path].count(old), 1)
                files[path] = files[path].replace(old, new)
                result = run_local(files)
                self.assertFalse(result["passed"])
                self.assertFalse(next(group for group in result["groups"] if group["name"] == expected_group)["passed"])

    def test_module_loader_rejects_external_imports_before_running_fixture(self):
        files = dict(REFERENCE); files["keys.mjs"] = "import fs from 'node:fs';\n" + files["keys.mjs"]
        with self.assertRaisesRegex(ValueError, "exited"):
            run_local(files)


class AcceptanceTests(unittest.TestCase):
    def attempt(self, candidate_pass=True, disposition="approve", cleanup_fails=False):
        class FixtureController:
            def __init__(self, base, work):
                self.session = SimpleNamespace(); self.work = work
            def gate(self, label, files):
                return SimpleNamespace(receipt={}, current=lambda: {k:v.encode() for k,v in files.items()}, verify_copy=lambda: None)
            def verify(self, label, gate, seed):
                names = ("keys", "invalid_quantities", "conservation", "duplicate_concurrency")
                return {"passed": label != "baseline" and (label != "candidate" or candidate_pass),
                        "groups": [{"name": name, "passed": label != "baseline"} for name in names]}
            def close(self):
                if cleanup_fails: raise ValueError("owned container still running")
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory); (base / "coder-tools").mkdir(); (base / "fbm-coder-19").mkdir()
            review = EditContractTests().grounded_review(); review["disposition"] = disposition
            with patch("sys.argv", ["benchmark", "--base", str(base), "--prior-receipt", str(base)]), \
                    patch.object(runner.foundation, "guard"), \
                    patch.object(contracts, "prior_receipt", return_value={"unit_fixture": True}), \
                    patch.object(runner, "Benchmark", FixtureController), \
                    patch.object(runner, "ready_engine", return_value="unit-client"), \
                    patch.object(runner, "model_request", side_effect=[response({"files": REFERENCE}), response(review)]), \
                    patch("builtins.print"):
                try: runner.main()
                except SystemExit as error: self.assertNotEqual(error.code, 0)
            path = next((base / "coder-tools").glob("reservation-benchmark.*/manifest.json"))
            return json.loads(path.read_text())

    def test_model_approval_cannot_override_failed_host_checks_or_requested_changes(self):
        for candidate_pass, disposition in ((False, "approve"), (True, "needs_changes")):
            result = self.attempt(candidate_pass, disposition)
            self.assertIs(result["passed"], False)
            self.assertIs(result["automatic_coding_enabled"], False)

    def test_cleanup_failure_invalidates_a_successful_candidate_and_review(self):
        result = self.attempt(cleanup_fails=True)
        self.assertIs(result["passed"], False)
        self.assertIn("owned container", result["cleanup_error"])

    def test_success_still_records_synthetic_scope_and_disconnected_worker(self):
        result = self.attempt()
        self.assertIs(result["passed"], True)
        self.assertIs(result["worker_connected"], False)
        self.assertIn("synthetic", result["scope"])


if __name__ == "__main__":
    unittest.main()
