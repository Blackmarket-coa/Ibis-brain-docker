import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import acquire_coder_next as lab


class Response(io.BytesIO):
    def __init__(self, data, status=200, headers=None, url="https://cdn.example/file"):
        super().__init__(data)
        self.status = status
        self.headers = headers if headers is not None else {"Content-Length": str(len(data))}
        self.url = url

    def geturl(self):
        return self.url


class AcquisitionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.data = b"a pinned synthetic shard\x00\xff"
        self.spec = {"name": "fixture.gguf", "size": len(self.data),
                     "sha256": hashlib.sha256(self.data).hexdigest(),
                     "url": "https://huggingface.co/fixed/revision/fixture.gguf"}
        self.calls = []

    def opener(self, request, **kwargs):
        self.calls.append(request)
        return Response(self.data)

    def test_native_file_download_verifies_digest_without_duplicate_copy(self):
        self.assertEqual(lab.transfer(self.spec, self.root, lambda: None, self.opener),
                         "downloaded-and-verified")
        self.assertEqual((self.root / self.spec["name"]).read_bytes(), self.data)
        self.assertFalse((self.root / "fixture.gguf.part").exists())
        self.assertEqual(lab.remaining_bytes(self.root, [self.spec]), 0)

    def test_verified_existing_is_rehashed_and_never_downloaded(self):
        (self.root / "fixture.gguf").write_bytes(self.data)
        self.assertEqual(lab.transfer(self.spec, self.root, lambda: None, self.opener),
                         "verified-existing")
        self.assertEqual(self.calls, [])
        (self.root / "fixture.gguf").write_bytes(b"x" * len(self.data))
        with self.assertRaisesRegex(ValueError, "Existing artifact differs"):
            lab.transfer(self.spec, self.root, lambda: None, self.opener)
        self.assertEqual(self.calls, [])

    def test_partial_resumes_exact_range_and_hashes_entire_result(self):
        part = self.root / "fixture.gguf.part"
        part.write_bytes(self.data[:5])
        def resume(request, **kwargs):
            self.assertEqual(request.headers["Range"], "bytes=5-")
            return Response(self.data[5:], 206, {
                "Content-Range": f"bytes 5-{len(self.data)-1}/{len(self.data)}",
                "Content-Length": str(len(self.data)-5)})
        lab.transfer(self.spec, self.root, lambda: None, resume)
        self.assertEqual((self.root / "fixture.gguf").read_bytes(), self.data)

    def test_ignored_or_wrong_range_cannot_append_bytes(self):
        part = self.root / "fixture.gguf.part"
        for response in (Response(self.data), Response(self.data[5:], 206, {})):
            part.write_bytes(self.data[:5])
            with self.assertRaises(ValueError):
                lab.transfer(self.spec, self.root, lambda: None,
                             lambda *a, **k: response)
            self.assertEqual(part.read_bytes(), self.data[:5])

    def test_corrupt_complete_partial_is_not_published_or_deleted(self):
        part = self.root / "fixture.gguf.part"
        part.write_bytes(b"x" * len(self.data))
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            lab.transfer(self.spec, self.root, lambda: None, self.opener)
        self.assertFalse((self.root / "fixture.gguf").exists())
        self.assertTrue(part.exists())
        self.assertEqual(self.calls, [])

    def test_short_long_encoded_and_http_redirect_responses_cannot_publish(self):
        responses = [Response(self.data[:-1], headers={}),
                     Response(self.data+b"extra", headers={}),
                     Response(self.data, headers={"Content-Encoding": "gzip"}),
                     Response(self.data, url="http://cdn.example/file")]
        for i, response in enumerate(responses):
            directory = self.root / str(i)
            directory.mkdir()
            with self.assertRaises(ValueError):
                lab.transfer(self.spec, directory, lambda: None,
                             lambda *a, **k: response)
            self.assertFalse((directory / "fixture.gguf").exists())

    def test_guard_revocation_mid_stream_retains_only_unpublished_partial(self):
        count = 0
        def check():
            nonlocal count
            count += 1
            if count == 3:
                raise ValueError("revoked")
        with patch.object(lab, "BLOCK", 3):
            with self.assertRaisesRegex(ValueError, "revoked"):
                lab.transfer(self.spec, self.root, check, self.opener)
        self.assertFalse((self.root / "fixture.gguf").exists())
        self.assertEqual((self.root / "fixture.gguf.part").read_bytes(), self.data[:3])

    def test_symlink_hardlink_and_oversized_partial_are_rejected_before_network(self):
        part = self.root / "fixture.gguf.part"
        outside = self.root / "untouched"
        outside.write_bytes(b"original")
        part.symlink_to(outside)
        with self.assertRaises(OSError):
            lab.transfer(self.spec, self.root, lambda: None, self.opener)
        part.unlink()
        import os
        os.link(outside, part)
        with self.assertRaises(ValueError):
            lab.transfer(self.spec, self.root, lambda: None, self.opener)
        part.unlink()
        part.write_bytes(self.data + b"extra")
        with self.assertRaises(ValueError):
            lab.remaining_bytes(self.root, [self.spec])
        self.assertEqual(outside.read_bytes(), b"original")
        self.assertEqual(self.calls, [])

    def test_pause_disk_and_path_controls_reject_before_download(self):
        destination = self.root / "models"
        destination.mkdir()
        for relative in ("owner-task-dispatch/PAUSED", "fbm-coder-19/PAUSED"):
            p = self.root / relative
            p.parent.mkdir()
            p.touch()
        with patch.object(lab.shutil, "disk_usage") as usage:
            usage.return_value.free = lab.RESERVE + lab.HEADROOM + 100
            lab.guard(self.root, destination, 100)
            with self.assertRaises(ValueError):
                lab.guard(self.root, destination, 101)
            (self.root / "owner-task-dispatch/PAUSED").unlink()
            with self.assertRaises(FileNotFoundError):
                lab.guard(self.root, destination)
        alias = self.root / "alias"
        alias.symlink_to(destination, target_is_directory=True)
        with self.assertRaises(ValueError):
            lab.safe_directory(alias)

    def test_existing_final_is_never_replaced_during_publication(self):
        target = self.root / "fixture.gguf"
        count = 0
        def check():
            nonlocal count
            count += 1
            if count == 4:
                target.write_bytes(b"do not replace")
        with self.assertRaises(FileExistsError):
            lab.transfer(self.spec, self.root, check, self.opener)
        self.assertEqual(target.read_bytes(), b"do not replace")

    def test_conflicting_final_and_partial_are_not_cleaned_automatically(self):
        (self.root / "fixture.gguf").write_bytes(self.data)
        (self.root / "fixture.gguf.part").write_bytes(self.data[:2])
        with self.assertRaisesRegex(ValueError, "Both final and partial"):
            lab.remaining_bytes(self.root, [self.spec])

    def test_immutable_four_shard_selection_and_budget(self):
        specs = lab.artifacts()
        self.assertEqual(sum(s["size"] for s in specs), 48410992032)
        self.assertEqual(len({s["sha256"] for s in specs}), 4)
        self.assertTrue(all(lab.REVISION in s["url"] for s in specs))
        self.assertTrue(all("/Qwen/Qwen3-Coder-Next-GGUF/" in s["url"] for s in specs))
        self.assertEqual(lab.remaining_bytes(self.root, specs), 48410992032)
        self.assertEqual(len(lab.REVISION), 40)

    def base(self):
        for name in ("models", "coder-tools", "owner-task-dispatch", "fbm-coder-19"):
            (self.root / name).mkdir(exist_ok=True)
        for name in ("owner-task-dispatch/PAUSED", "fbm-coder-19/PAUSED"):
            (self.root / name).touch()
        (self.root / "models/hermes-4_3_36b.gguf").write_bytes(b"untouched assistant")
        (self.root / "models/current-coder.gguf").write_bytes(b"untouched coder")

    def test_main_native_files_receipt_and_baselines_preserved_without_inference(self):
        self.base()
        original = lab.transfer
        with patch("sys.argv", ["acquire", "--base", str(self.root)]), \
             patch.object(lab, "artifacts", return_value=[self.spec]), \
             patch.object(lab, "guard"), \
             patch.object(lab, "transfer", side_effect=lambda s, d, c: original(s, d, c, self.opener)):
            lab.main()
        receipt = json.loads(next((self.root / "coder-tools").glob("*/manifest.json")).read_text())
        self.assertTrue(receipt["passed"])
        self.assertFalse(receipt["models_evaluated"])
        self.assertFalse(receipt["model_qualified"])
        self.assertFalse(receipt["services_changed"])
        self.assertEqual(receipt["containers_created"], 0)
        self.assertEqual((self.root / "models/hermes-4_3_36b.gguf").read_bytes(), b"untouched assistant")
        self.assertEqual((self.root / "models/current-coder.gguf").read_bytes(), b"untouched coder")

    def test_main_failure_receipt_omits_signed_exception_and_never_claims_qualification(self):
        self.base()
        with patch("sys.argv", ["acquire", "--base", str(self.root)]), \
             patch.object(lab, "artifacts", return_value=[self.spec]), \
             patch.object(lab, "guard"), \
             patch.object(lab, "transfer", side_effect=OSError("https://cdn.example?secret=sentinel")):
            with self.assertRaises(SystemExit):
                lab.main()
        saved = next((self.root / "coder-tools").glob("*/manifest.json")).read_text()
        receipt = json.loads(saved)
        self.assertFalse(receipt["passed"])
        self.assertFalse(receipt["model_qualified"])
        self.assertEqual(receipt["error_type"], "OSError")
        self.assertNotIn("sentinel", saved)

    def test_competing_acquisition_stops_before_network_and_does_not_cleanup_owner(self):
        self.base()
        import fcntl
        with (self.root / "fbm-coder-19/worker.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with patch("sys.argv", ["acquire", "--base", str(self.root)]), \
                 patch.object(lab, "guard"), patch.object(lab, "transfer") as transfer:
                with self.assertRaises(BlockingIOError):
                    lab.main()
                transfer.assert_not_called()
        self.assertEqual(list((self.root / "coder-tools").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
