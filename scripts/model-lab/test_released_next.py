import hashlib
import inspect
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import evaluate_released_next as lab
from source_gate import SourceGate, file_bytes, sha


class GateController:
    def __init__(self, root, scan=None):
        self.root, self.gates, self.scanned = root, [], []
        self.scan = scan or self.clean_scan
        self.session = SimpleNamespace(guard=self.guard)

    def clean_scan(self, root):
        self.scanned.append({p.name: file_bytes(root, p.name) for p in root.iterdir()})
        return {"exit_code": 0, "findings": []}

    def guard(self):
        for gate in self.gates:
            gate.current()
            gate.verify_copy()

    def gate(self, label, files):
        work = self.root / label
        source = work / "source"
        source.mkdir(parents=True)
        for name, text in files.items():
            (source / name).write_text(text)
        policy = work / "scope.json"
        policy.write_text(json.dumps({"scope_id": "context-test", "active": True,
            "encrypted": False, "kind": "source_code", "revision": "test-r1",
            "files": {name: sha(text.encode()) for name, text in files.items()}}))
        gate = SourceGate(source, policy, work, {"fixture": "offline"}, self.scan, None)
        self.gates.append(gate)
        return gate


class ContextReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def test_actual_source_gate_reproduces_old_rejection_before_scanning(self):
        controller = GateController(self.root)
        wire = json.dumps(lab.packet())
        self.assertEqual(len(wire), 4802)
        with self.assertRaisesRegex(ValueError, "not bounded text"):
            controller.gate("old-packet", {"request.json": wire})
        self.assertEqual(controller.scanned, [])
        self.assertEqual(controller.gates, [])

    def test_complete_messages_pass_actual_gate_and_reconstruct_identical_wire_packet(self):
        controller, report = GateController(self.root), {}
        wire = lab.release_packet(controller, report)
        self.assertEqual(wire, json.dumps(lab.historical.packet()).encode())
        self.assertEqual(len(controller.scanned), 1)
        scanned = controller.scanned[0]
        self.assertEqual(set(scanned), {"message-0.txt", "message-1.txt",
            *{"original-" + n for n in lab.previous.BASELINE}})
        for i, message in enumerate(lab.packet()["messages"]):
            self.assertEqual(scanned[f"message-{i}.txt"], message["content"].encode())
        for name, text in lab.previous.BASELINE.items():
            self.assertEqual(scanned["original-" + name], text.encode())
        self.assertEqual(report["prompt_release"]["wire_sha256"], sha(wire))
        self.assertEqual(report["prompt_release"]["source_binding_sha256"],
                         controller.gates[0].receipt["binding_sha256"])
        controller.guard()

    def test_secret_findings_and_changed_cache_never_release_context(self):
        controller = GateController(self.root, lambda _: {"exit_code": 1, "findings": [{}]})
        with self.assertRaisesRegex(ValueError, "blocked source release"):
            lab.release_packet(controller, {})
        other = self.root / "other"
        other.mkdir()
        def changed(root):
            (root / "message-0.txt").write_text("changed after scan")
            return {"exit_code": 0, "findings": []}
        with self.assertRaises(ValueError):
            lab.release_packet(GateController(other, changed), {})

    def test_withdrawal_is_checked_before_a_packet_can_be_returned(self):
        controller = GateController(self.root)
        def withdraw():
            p = self.root / "author-prompt/scope.json"
            value = json.loads(p.read_text())
            value["active"] = False
            p.write_text(json.dumps(value))
            controller.guard()
        controller.session.guard = withdraw
        with self.assertRaises(ValueError):
            lab.release_packet(controller, {})

    def test_existing_line_limit_still_rejects_oversized_message_and_candidate_source(self):
        bad = lab.packet()
        bad["messages"][0]["content"] = "x" * 2001
        with patch.object(lab, "packet", return_value=bad):
            with self.assertRaises(ValueError):
                lab.release_packet(GateController(self.root), {})
        p = self.root / "candidate.mjs"
        p.write_text("x" * 2001)
        with self.assertRaises(ValueError):
            file_bytes(self.root, p.name)

    def fixture_failure(self):
        root = self.root / Path(lab.CONTEXT_PATH).parent
        source = root / "author-prompt/source"
        source.mkdir(parents=True)
        data = json.dumps(lab.packet()).encode()
        (source / "request.json").write_bytes(data)
        value = {"stage": "coder-next-structured-70", "passed": False, "active_phase": "author",
            "models_evaluated": False, "author_generations_started": 1,
            "owned_containers_cleaned": True, "error_type": "ValueError",
            "files": {"author-prompt/source/request.json": sha(data)}}
        p = root / "manifest.json"
        p.write_text(json.dumps(value))
        return p, value

    def test_exact_failed_receipt_packet_and_pre_generation_state_are_required(self):
        p, value = self.fixture_failure()
        with patch.object(lab, "CONTEXT_SHA", sha(p.read_bytes())):
            binding = lab.bind_context_failure(self.root)
            self.assertFalse(binding["models_evaluated"])
            self.assertEqual(binding["packet_sha256"], sha(json.dumps(lab.packet()).encode()))
            response = p.parent / "author/response.json"
            response.parent.mkdir()
            response.write_text('{}')
            with self.assertRaises(ValueError):
                lab.bind_context_failure(self.root)

    def test_sampler_schema_generator_and_engine_transaction_are_not_changed(self):
        self.assertIs(lab.packet, lab.historical.packet)
        self.assertIs(lab.generate, lab.historical.generate)
        self.assertIs(lab.sampling, lab.historical.sampling)
        self.assertEqual(inspect.getsource(lab.ready_engine),
                         inspect.getsource(lab.historical.ready_engine).replace("CODER-70", "CODER-71"))
        self.assertEqual(lab.packet(), lab.historical.packet())

    def test_corrected_trial_uses_new_marker_and_preserves_spent_attempt(self):
        for name in ("models", "fbm-coder-19", "coder-tools"):
            (self.root / name).mkdir()
        old = self.root / "coder-tools/coder-70-once"
        old.write_text("retained pre-generation failure")
        with patch("sys.argv", ["evaluate", "--base", str(self.root)]), \
             patch.object(lab.acquisition, "guard"), patch.object(lab, "bind_context_failure", return_value={}), \
             patch.object(lab, "bind_failed_attempt", return_value={}), \
             patch.object(lab.previous, "bind_compatibility", return_value={}), \
             patch.object(lab.compatibility, "read_acquisition"), patch.object(lab.compatibility, "verify_images"), \
             patch.object(lab.reuse, "verify_oracle"), patch.object(lab.reuse, "verified_prior", return_value={}), \
             patch.object(lab, "evaluate", return_value={"passed": True}) as evaluate:
            lab.main()
            with self.assertRaises(FileExistsError):
                lab.main()
            self.assertEqual(evaluate.call_count, 1)
        self.assertEqual(old.read_text(), "retained pre-generation failure")


if __name__ == "__main__":
    unittest.main()
