import copy
import json
from pathlib import Path
import tempfile
import unittest

import reservation_contracts as contracts
import replay_reservation_candidate as replay
from reservation_benchmark import BASELINE, REFERENCE
from source_gate import sha


def response(content, reason="stop"):
    return {"choices": [{"finish_reason": reason, "message": {"role": "assistant", "content": content}}]}


class SavedResponseTests(unittest.TestCase):
    def wrapped(self):
        return response("```json\n" + json.dumps({"files": REFERENCE}) + "\n```")

    def test_outer_fence_diagnostic_preserves_source_and_original_strict_failure(self):
        raw = self.wrapped(); unchanged = copy.deepcopy(raw)
        with self.assertRaises(json.JSONDecodeError): contracts.candidate(raw)
        files, receipt = replay.decode_fenced_response(raw)
        self.assertEqual(files, REFERENCE)
        self.assertEqual(raw, unchanged)
        self.assertIs(receipt["source_text_modified"], False)
        with self.assertRaises(json.JSONDecodeError): contracts.candidate(raw)

    def test_prose_nested_multiple_unclosed_fences_and_duplicate_json_are_rejected(self):
        valid = self.wrapped()["choices"][0]["message"]["content"]
        for text in ("Explanation\n" + valid, valid + "\nDone", valid + "\n" + valid,
                     valid[:-3], valid.replace("```json", "```javascript", 1),
                     '```json\n{"files":{},"files":{}}\n```'):
            with self.subTest(text=text[:60]), self.assertRaises(ValueError):
                replay.decode_fenced_response(response(text))
        with self.assertRaises(ValueError): replay.decode_fenced_response(self.wrapped() | {"choices": []})
        with self.assertRaises(ValueError): replay.decode_fenced_response(response(valid, "length"))

    def make_attempt(self, base):
        attempt = base / "coder-tools/reservation-benchmark.fixture"; attempt.mkdir(parents=True)
        scripts = Path(replay.__file__).parent
        for name in ("reservation_benchmark.py", "reservation_verifier.py", "reservation_contracts.py",
                     "qualify_reservation_benchmark.py", "reservation-benchmark/worker.mjs"):
            target = attempt / "harness" / name; target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((scripts / name).read_bytes())
        source = attempt / "baseline/source"; source.mkdir(parents=True)
        for name, text in BASELINE.items(): (source / name).write_text(text)
        author = attempt / "author"; author.mkdir()
        (author / "response.json").write_text(json.dumps(self.wrapped()))
        manifest = {"stage": "synthetic-reservation-code-edit", "passed": False, "models_evaluated": True,
            "worker_connected": False, "automatic_coding_enabled": False, "owned_containers_cleaned": True,
            "error": "Expecting value: line 1 column 1 (char 0)", "verification_seed": 20261203,
            "files": {str(p.relative_to(attempt)): sha(p.read_bytes()) for p in attempt.rglob("*") if p.is_file()}}
        (attempt / "manifest.json").write_text(json.dumps(manifest))
        return attempt, manifest

    def test_replay_binds_exact_original_response_source_oracle_and_seed(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory); attempt, manifest = self.make_attempt(base)
            path, seed, files, _ = replay.load_attempt(base, attempt)
            self.assertEqual((path, seed, files), (attempt, 20261203, REFERENCE))
            original = (attempt / "author/response.json").read_bytes()
            (attempt / "author/response.json").write_bytes(original + b" ")
            with self.assertRaisesRegex(ValueError, "artifact changed"):
                replay.load_attempt(base, attempt)
            (attempt / "author/response.json").write_bytes(original)
            oracle = attempt / "harness/reservation_verifier.py"
            oracle.write_text("# altered oracle\n")
            manifest["files"]["harness/reservation_verifier.py"] = sha(oracle.read_bytes())
            (attempt / "manifest.json").write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "harness differs"):
                replay.load_attempt(base, attempt)

    def test_successful_wrong_stage_or_external_attempt_cannot_be_relabelled(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory); attempt, manifest = self.make_attempt(base)
            for key, value in (("passed", True), ("stage", "different-stage"), ("verification_seed", True)):
                changed = dict(manifest); changed[key] = value
                (attempt / "manifest.json").write_text(json.dumps(changed))
                with self.assertRaises(ValueError): replay.load_attempt(base, attempt)
            with self.assertRaises(ValueError): replay.load_attempt(base, base)


if __name__ == "__main__": unittest.main()
