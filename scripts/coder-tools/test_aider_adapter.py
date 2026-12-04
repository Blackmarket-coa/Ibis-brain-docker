import contextlib
import importlib.metadata
import io
import json
from pathlib import Path
import shutil
import socket
import tempfile
import unittest
from unittest.mock import patch

import aider_adapter as adapter
import qualify_aider as qualifier
from reservation_benchmark import BASELINE

try:
    HAVE_AIDER = importlib.metadata.version("aider-chat") == adapter.VERSION
except importlib.metadata.PackageNotFoundError:
    HAVE_AIDER = False


class PackageAndMountTests(unittest.TestCase):
    def test_publisher_hash_full_lock_and_build_bootstrap_agree(self):
        value = qualifier.validate_packages(Path(__file__).parent)
        self.assertEqual(len(value["artifacts"]), 120)
        self.assertEqual(value["artifacts"]["aider-chat"]["sha256"], value["publisher_aider_wheel_sha256"])
        self.assertEqual(value["artifacts"]["pip"]["version"], "25.2")

    def test_changed_package_requirement_or_source_build_prevents_install(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); source = Path(__file__).parent
            for name in ("aider-packages.json", "requirements-aider.txt", "requirements-aider-build.txt"):
                shutil.copyfile(source / name, root / name)
            original = (root / "requirements-aider.txt").read_bytes()
            (root / "requirements-aider.txt").write_bytes(original + b"extra-package==1\n")
            with self.assertRaises(ValueError): qualifier.validate_packages(root)
            (root / "requirements-aider.txt").write_bytes(original)
            data = json.loads((root / "aider-packages.json").read_text())
            data["artifacts"]["numpy"]["filename"] = "numpy.tar.gz"
            (root / "aider-packages.json").write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "source build"): qualifier.validate_packages(root)

    def source(self, work):
        root = work / "source"; root.mkdir()
        for name, text in BASELINE.items(): (root / name).write_text(text)
        return root

    def test_symlink_or_external_mount_is_rejected_before_container_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory); root = self.source(work)
            class Session:
                owned = []
                def create(self, *args, **kwargs): raise AssertionError("Container created before source validation")
            session = Session(); session.work = work
            selected = root / "keys.mjs"; selected.unlink(); selected.symlink_to(Path(adapter.__file__))
            with self.assertRaises(OSError):
                qualifier.run_adapter(session, "unused", root, work / "state", Path(adapter.__file__), "negative", fixture="positive")
            selected.unlink(); selected.write_text(BASELINE["keys.mjs"])
            session.work = work / "different-owned-root"
            with self.assertRaises(ValueError):
                qualifier.run_adapter(session, "unused", root, work / "state", Path(adapter.__file__), "negative", fixture="positive")

    def test_parent_is_read_only_and_only_three_source_files_are_writable(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory); root = self.source(work); captured = {}
            class Session:
                owned = []
                def create(self, *args, **kwargs):
                    captured.update(kwargs); raise ValueError("captured before Docker execution")
            session = Session(); session.work = work
            with self.assertRaisesRegex(ValueError, "captured"):
                qualifier.run_adapter(session, "unused", root, work / "state", Path(adapter.__file__), "probe", fixture="positive")
            mounts = captured["mounts"]
            self.assertFalse(mounts["/work"][1]); self.assertFalse(mounts["/runner.py"][1])
            self.assertEqual({p for p, (_, rw) in mounts.items() if rw}, {"/state", *('/work/' + n for n in adapter.NAMES)})
            self.assertEqual(captured["network"], "none")
            self.assertEqual(captured["memory"], 2 * 1024**3)


@unittest.skipUnless(HAVE_AIDER, "Actual pinned Aider package is qualified separately")
class RealAiderTests(unittest.TestCase):
    def exercise(self, kind):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory); root = work / "source"; root.mkdir(); state = work / "state"; state.mkdir()
            for name, text in BASELINE.items(): (root / name).write_text(text)
            network = []
            def deny(*args, **kwargs):
                network.append(True); raise AssertionError("Offline fixture attempted network")
            with patch.object(socket.socket, "connect", deny), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                result = adapter.fixture(root, state, kind)
            self.assertEqual(network, [])
            self.assertIs(result["fixture_passed"], True)
            self.assertIs(result["models_evaluated"], False)
            self.assertEqual(len(result["model_calls"]), 1)
            return result

    def mixed_blocks(self, malformed):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory); root = work / "source"; root.mkdir(); state = work / "state"; state.mkdir()
            for name, text in BASELINE.items(): (root / name).write_text(text)
            key_before = BASELINE["keys.mjs"]
            key_after = key_before.replace("return owner + ':' + requestId;", "return JSON.stringify([owner, requestId]);")
            inventory_before = BASELINE["inventory.mjs"]
            search = "THIS_SOURCE_DOES_NOT_EXIST_001\nNOR_THIS_SOURCE_002" if malformed else inventory_before.rstrip()
            inventory_after = inventory_before.rstrip() + "\n// approved synthetic marker"
            blocks = (f"keys.mjs\n```javascript\n<<<<<<< SEARCH\n{key_before.rstrip()}\n=======\n{key_after.rstrip()}\n>>>>>>> REPLACE\n```\n"
                      f"inventory.mjs\n```javascript\n<<<<<<< SEARCH\n{search}\n=======\n{inventory_after}\n>>>>>>> REPLACE\n```")
            with patch.object(socket.socket, "connect", side_effect=AssertionError("Unexpected network")), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                result = adapter.edit(root, state, "Apply these scoped edits", blocks)
            self.assertEqual(len(result["model_calls"]), 1)
            self.assertIs(result["models_evaluated"], False)
            self.assertEqual((root / "keys.mjs").read_text(), key_after)
            if malformed:
                self.assertIs(result["completed"], False)
                self.assertGreater(result["application"]["malformed_responses"], 0)
                self.assertIs(result["application"]["reflection_pending"], True)
                self.assertEqual((root / "inventory.mjs").read_text(), inventory_before)
                self.assertEqual(result["application"]["changed_files"], ["keys.mjs"])
            else:
                self.assertIs(result["completed"], True)
                self.assertEqual(result["application"]["malformed_responses"], 0)
                self.assertIs(result["application"]["reflection_pending"], False)
                self.assertEqual(set(result["application"]["changed_files"]), {"keys.mjs", "inventory.mjs"})

    def test_mixed_matched_and_unmatched_blocks_cannot_report_completed(self):
        self.mixed_blocks(True)

    def test_all_matching_blocks_report_the_actual_changed_files(self):
        self.mixed_blocks(False)

    def test_real_aider_applies_known_diff_offline(self):
        self.assertIs(self.exercise("positive")["completed"], True)

    def test_declared_unknown_path_cannot_be_retargeted_to_existing_file(self):
        result = self.exercise("outside")
        self.assertIs(result["completed"], False)
        self.assertIn("outside.mjs", result["denied_edits"])

    def test_shell_block_is_rejected_without_execution(self):
        result = self.exercise("shell")
        self.assertIs(result["completed"], False)
        self.assertIn("shell_block", result["denied_edits"])


if __name__ == "__main__": unittest.main()
