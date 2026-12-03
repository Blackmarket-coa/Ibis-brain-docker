import io
import fcntl
import json
from pathlib import Path
import subprocess
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import install_foundation as foundation


class FoundationTests(unittest.TestCase):
    def test_competing_installer_does_not_clean_up_the_active_installation(self):
        with TemporaryDirectory() as directory:
            base=Path(directory)
            root=base / "coder-tools"
            root.mkdir()
            with (root / "install.lock").open("a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                with patch.object(foundation,"guard"), patch.object(foundation.platform,"machine",return_value="x86_64"), \
                        patch("sys.argv",["installer","--base",str(base)]), patch.object(foundation,"cleanup_owned") as cleanup:
                    with self.assertRaises(BlockingIOError):
                        foundation.main()
                    cleanup.assert_not_called()

    def archive(self, *, name="rg", kind=tarfile.REGTYPE, duplicate=False):
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode="w:gz") as archive:
            for _ in range(2 if duplicate else 1):
                member = tarfile.TarInfo(name)
                member.type = kind
                member.size = 4 if kind == tarfile.REGTYPE else 0
                archive.addfile(member, io.BytesIO(b"test") if member.size else None)
            member = tarfile.TarInfo("LICENSE")
            member.size = 7
            archive.addfile(member, io.BytesIO(b"license"))
        return data.getvalue()

    def test_only_selected_regular_binary_is_extracted(self):
        with TemporaryDirectory() as directory:
            binary = foundation.unpack(self.archive(), {"member":"rg","binary":"rg"}, Path(directory))
            self.assertEqual(binary.read_bytes(), b"test")
            self.assertEqual(binary.stat().st_mode & 0o777, 0o755)
            self.assertEqual((Path(directory) / "rg-licenses/LICENSE").read_text(), "license")

    def test_wrong_member_symlink_and_duplicate_binary_are_rejected(self):
        for data in (self.archive(name="../rg"), self.archive(kind=tarfile.SYMTYPE), self.archive(duplicate=True)):
            with TemporaryDirectory() as directory, self.assertRaises(ValueError):
                foundation.unpack(data, {"member":"rg","binary":"rg"}, Path(directory))

    def test_corrupt_cached_download_cannot_be_reused(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "archive"
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError), patch.object(foundation, "urlopen") as network:
                foundation.download("https://invalid.example/unused", foundation.sha(b"original"), path)
            network.assert_not_called()

    def test_missing_pause_or_disk_reserve_prevents_installation(self):
        with TemporaryDirectory() as directory:
            base = Path(directory)
            for relative in ("owner-task-dispatch/PAUSED", "fbm-coder-19/PAUSED"):
                path = base / relative
                path.parent.mkdir()
                path.touch()
            with patch.object(foundation.shutil, "disk_usage", return_value=type("Disk", (), {"free": 39*1024**3})()):
                with self.assertRaisesRegex(ValueError, "40 GiB"):
                    foundation.guard(base)
            (base / "fbm-coder-19/PAUSED").unlink()
            with patch.object(foundation.shutil, "disk_usage", return_value=type("Disk", (), {"free": 60*1024**3})()):
                with self.assertRaisesRegex(ValueError, "pause"):
                    foundation.guard(base)

    def test_search_rejects_out_of_scope_and_multiple_matches(self):
        def result(paths):
            return subprocess.CompletedProcess([], 0, stdout="\n".join(json.dumps({"type":"match","data":{"path":{"text":p}}}) for p in paths))
        foundation.check_search(result(["/fixtures/search/src/entry.js"]))
        for paths in ([], ["/fixtures/search/docs/notes.md"], ["/fixtures/search/src/entry.js"]*2):
            with self.assertRaises(ValueError):
                foundation.check_search(result(paths))

    def test_eval_exit_and_statistics_must_both_agree(self):
        with TemporaryDirectory() as directory:
            work = Path(directory)
            (work / "results").mkdir()
            path = work / "results/negative-eval.json"
            for stats, code in (({"successes":0,"failures":3}, 0), ({"successes":0,"failures":2},100),
                                ({"successes":0,"failures":3,"errors":1},100)):
                path.write_text(json.dumps({"results":{"stats":stats}}))
                with self.assertRaises(ValueError):
                    foundation.check_eval(work, subprocess.CompletedProcess([],code), "negative")
            path.write_text(json.dumps({"results":{"stats":{"successes":0,"failures":3,"errors":0}}}))
            foundation.check_eval(work, subprocess.CompletedProcess([],100), "negative")

    def test_secret_redaction_is_checked_in_json_and_logs(self):
        with TemporaryDirectory() as directory:
            work=Path(directory)
            (work / "results").mkdir()
            report=work / "results/infected.json"
            report.write_text(json.dumps([{"RuleID":"bmc-synthetic-canary","Secret":"REDACTED"}]))
            result=subprocess.CompletedProcess([],1,stdout="",stderr="")
            foundation.check_secrets(work,result,"infected","BMC_FAKE_SENTINEL")
            result.stderr="BMC_FAKE_SENTINEL"
            with self.assertRaisesRegex(ValueError,"redacted"):
                foundation.check_secrets(work,result,"infected","BMC_FAKE_SENTINEL")


if __name__ == "__main__":
    unittest.main()
