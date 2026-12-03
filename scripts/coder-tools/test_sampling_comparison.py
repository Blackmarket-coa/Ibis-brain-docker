import contextlib
import copy
import hashlib
import importlib.metadata
import io
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

import aider_adapter as adapter
import compare_aider_reservations as compare
import qualify_sampling_comparison as qualifier
from reservation_benchmark import BASELINE


class SamplingTests(unittest.TestCase):
    def test_legacy_packet_settings_remain_unchanged_and_profiles_are_fixed(self):
        self.assertEqual(adapter.sampling_settings(), {"temperature": 0, "seed": 1})
        with self.assertRaises(ValueError): adapter.sampling_settings("arbitrary")
        actual = adapter.sampling_settings(qualifier.PROFILE)
        self.assertEqual((actual["temperature"], actual["top_p"], actual["top_k"], actual["repeat_penalty"]),
                         (0.7, 0.8, 20, 1.05))
        self.assertEqual(actual["seed"], 1)
        self.assertEqual(actual["min_p"], 0)
        self.assertEqual(actual["repeat_last_n"], 8192)
        actual["temperature"] = 9
        self.assertEqual(adapter.sampling_settings(qualifier.PROFILE)["temperature"], .7)

    def slots(self):
        return [{"id": 0, "is_processing": False, "params": {
            **adapter.sampling_settings(qualifier.PROFILE), "n_predict": 3072,
            "samplers": ["penalties", "dry", "top_n_sigma", "top_k", "typ_p", "top_p", "min_p", "xtc", "temperature"]}}]

    def test_effective_float_settings_accept_roundoff_but_not_ignored_or_changed_fields(self):
        expected = adapter.sampling_settings(qualifier.PROFILE)
        good = self.slots(); good[0]["params"]["temperature"] = .699999988079071
        self.assertEqual(compare.verify_sampling_slots(good, expected)["n_predict"], 3072)
        for key in expected:
            missing = self.slots(); missing[0]["params"].pop(key)
            changed = self.slots(); changed[0]["params"][key] += 0.1
            boolean = self.slots(); boolean[0]["params"][key] = True
            for bad in (missing, changed, boolean):
                with self.subTest(key=key, bad=bad):
                    with self.assertRaises(ValueError): compare.verify_sampling_slots(bad, expected)

    def test_busy_multiple_slots_wrong_budget_or_sampler_chain_cannot_pass(self):
        expected = adapter.sampling_settings(qualifier.PROFILE)
        busy = self.slots(); busy[0]["is_processing"] = True
        budget = self.slots(); budget[0]["params"]["n_predict"] = 1024
        chain = self.slots(); chain[0]["params"]["samplers"].remove("penalties")
        for bad in ([], self.slots()*2, {}, busy, budget, chain):
            with self.assertRaises(ValueError): compare.verify_sampling_slots(bad, expected)

    def test_oracle_is_frozen_and_image_identity_user_and_owner_must_all_match(self):
        qualifier.verify_oracle(Path(qualifier.__file__).resolve().parent)
        good = {"Id": qualifier.IMAGE, "Config": {"User": "1001:1001", "Labels": {"bmc.owner": "coder-aider-50"}}}
        qualifier.verify_image(good)
        for field in ("Id", "User", "owner"):
            bad = copy.deepcopy(good)
            if field == "Id": bad["Id"] = "different"
            elif field == "User": bad["Config"]["User"] = "0:0"
            else: bad["Config"]["Labels"]["bmc.owner"] = "other"
            with self.assertRaises(ValueError): qualifier.verify_image(bad)

    def fixture(self, root):
        work = root / "coder-tools/old"; work.mkdir(parents=True)
        tool = {"stage": "aider-offline-edit-fixtures", "passed": True, "tool_qualified": True,
                "models_evaluated": False, "image": qualifier.IMAGE, "worker_connected": False,
                "automatic_coding_enabled": False, "offline_fixtures": [
                    {"fixture": kind, "fixture_passed": True, "models_evaluated": False}
                    for kind in ("positive", "outside", "shell")]}
        path = work / "tool-receipt.json"; path.write_text(json.dumps(tool))
        digest = qualifier.sha(path.read_bytes())
        old = {"passed": False, "owned_containers_cleaned": True, "model_sha256": qualifier.isolation.MODEL_SHA,
               "engine": qualifier.isolation.ENGINE, "adapter_image": qualifier.IMAGE,
               "max_candidate_generations": 2, "max_feedback_repairs": 1,
               "development_seed": 1234, "unrevealed_seed": 5678,
               "attempts": [{"development": {"groups": [{"passed": True}, {"passed": False}]}}]*2}
        files = {"tool-receipt.json": digest}
        name = "comparison.old/manifest.json"
        target = work / name; target.parent.mkdir(); target.write_text(json.dumps(old)); files[name] = qualifier.sha(target.read_bytes())
        for i in (1, 2):
            name = f"comparison.old/aider-{i}/state/request.json"
            target = work / name; target.parent.mkdir(parents=True)
            target.write_text(json.dumps({"model": "Qwen-Coder-Tools", "temperature": 0, "seed": 1, "max_tokens": 3072}))
            files[name] = qualifier.sha(target.read_bytes())
        outer = {"passed": False, "tool_qualified": True, "models_evaluated": True,
                 "owned_containers_cleaned": True, "image": qualifier.IMAGE, "files": files}
        (work / "manifest.json").write_text(json.dumps(outer))
        return work, path, digest

    def test_attested_component_and_original_sequences_can_be_reused_without_loading_model_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); work, path, digest = self.fixture(root)
            with patch.object(qualifier, "TOOL_RECEIPT_SHA", digest):
                result = qualifier.verified_prior(root, path)
            self.assertEqual(result["sequences"], (1234, 5678))
            self.assertEqual(result["prior_groups_passed"], [1, 1])

    def test_changed_receipt_comparison_requests_and_symlink_are_rejected(self):
        for selected in ("tool-receipt.json", "comparison.old/manifest.json", "comparison.old/aider-1/state/request.json"):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp); work, path, digest = self.fixture(root)
                target = work / selected; target.write_bytes(target.read_bytes() + b" ")
                with patch.object(qualifier, "TOOL_RECEIPT_SHA", digest):
                    with self.assertRaises(ValueError): qualifier.verified_prior(root, path)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); work, path, digest = self.fixture(root)
            other = root / "outside.json"; other.write_bytes(path.read_bytes())
            path.unlink(); path.symlink_to(other)
            with self.assertRaises(ValueError): qualifier.read_artifact(work, "tool-receipt.json")

    def test_prior_identity_sequence_and_cleanup_changes_cannot_reuse_results(self):
        for key, value in (("owned_containers_cleaned", False), ("model_sha256", "changed"),
                           ("development_seed", True), ("unrevealed_seed", 1234)):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp); work, path, digest = self.fixture(root)
                prior = work / "comparison.old/manifest.json"
                old = json.loads(prior.read_text()); old[key] = value; prior.write_text(json.dumps(old))
                manifest = work / "manifest.json"; outer = json.loads(manifest.read_text())
                outer["files"]["comparison.old/manifest.json"] = qualifier.sha(prior.read_bytes())
                manifest.write_text(json.dumps(outer))
                with patch.object(qualifier, "TOOL_RECEIPT_SHA", digest):
                    with self.assertRaises(ValueError): qualifier.verified_prior(root, path)


try:
    HAVE_AIDER = importlib.metadata.version("aider-chat") == adapter.VERSION
except importlib.metadata.PackageNotFoundError:
    HAVE_AIDER = False


@unittest.skipUnless(HAVE_AIDER, "Pinned Aider package exercised separately")
class RealSamplerAdapterTests(unittest.TestCase):
    def test_actual_aider_uses_publisher_settings_without_network_for_synthetic_completion(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "source"; root.mkdir(); state = Path(tmp) / "state"; state.mkdir()
            for name, source in BASELINE.items(): (root / name).write_text(source)
            before = BASELINE["keys.mjs"]
            after = before.replace("return owner + ':' + requestId;", "return JSON.stringify([owner, requestId]);")
            reply = f"keys.mjs\n```javascript\n<<<<<<< SEARCH\n{before.rstrip()}\n=======\n{after.rstrip()}\n>>>>>>> REPLACE\n```"
            def deny(*a, **kw): raise AssertionError("Unexpected offline network")
            with patch.object(socket.socket, "connect", deny), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                result = adapter.edit(root, state, "Apply the known edit", reply, sampling_profile=qualifier.PROFILE)
            self.assertIs(result["completed"], True)
            self.assertIs(result["models_evaluated"], False)
            self.assertEqual((root / "keys.mjs").read_text(), after)
            packet = json.loads((state / "request.json").read_text())
            for key, value in adapter.sampling_settings(qualifier.PROFILE).items(): self.assertEqual(packet[key], value)


if __name__ == "__main__": unittest.main()
