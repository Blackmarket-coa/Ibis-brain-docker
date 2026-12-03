import copy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

import source_gate as gate
import qualify_source_gate as qualification


class SourceGateTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.source=self.root/"source";self.source.mkdir()
        (self.source/"src").mkdir()
        self.file=self.source/"src/app.py";self.file.write_text("def shipping_fee():\n    return 3\n")
        self.policy_file=self.root/"policy.json"
        self.policy={"scope_id":"fixture","active":True,"kind":"source_code","encrypted":False,
            "revision":"r1","files":{"src/app.py":gate.sha(self.file.read_bytes())}}
        self.save()
        self.scan=MagicMock(return_value={"exit_code":0,"findings":[]})
        self.search=MagicMock(return_value={"exit_code":0,"matches":[
            {"path":"src/app.py","line":1,"text":"def shipping_fee():\n"}]})
        self.identity={"gitleaks":"pinned-fixture"}

    def save(self): self.policy_file.write_text(json.dumps(self.policy))
    def make(self):
        result=gate.SourceGate(self.source,self.policy_file,self.root,self.identity,self.scan,self.search)
        self.addCleanup(result.close)
        return result

    def test_clean_context_cites_exact_revision_and_reuses_scan_for_new_queries(self):
        source=self.make()
        first=source.retrieve("shipping_fee")
        self.assertEqual(first["revision"],"r1")
        self.assertEqual(first["matches"][0]["path"],"src/app.py")
        self.search.return_value={"exit_code":1,"matches":[]}
        self.assertEqual(source.retrieve("absent")["matches"],[])
        self.scan.assert_called_once()

    def test_secret_findings_or_scanner_errors_block_release_and_discard_copy(self):
        for outcome in ({"exit_code":1,"findings":[{"RuleID":"secret"}]},
                        {"exit_code":0,"findings":[{"RuleID":"secret"}]},
                        {"exit_code":2,"findings":[]}, {"findings":[]}):
            self.scan.return_value=outcome
            with self.assertRaises(ValueError): self.make()
            self.assertEqual(list(self.root.glob("approved.*")),[])
        self.search.assert_not_called()

    def test_unknown_protected_or_revoked_scope_is_rejected_before_source_reads(self):
        for changes in ({"active":False},{"encrypted":True},{"encrypted":None},{"kind":"room_content"}):
            original=copy.deepcopy(self.policy)
            self.policy.update(changes);self.save()
            with patch.object(gate,"file_bytes") as read:
                with self.assertRaises(ValueError):self.make()
                read.assert_not_called()
            self.policy=original
        self.scan.assert_not_called()

    def test_content_deletion_and_revision_changes_reject_before_search(self):
        for mutation in ("edit","delete","revision"):
            source=self.make()
            content=self.file.read_bytes()
            if mutation=="edit":self.file.write_bytes(content+b"# changed\n")
            elif mutation=="delete":self.file.unlink()
            else:self.policy["revision"]="r2";self.save()
            with self.assertRaises((ValueError,OSError)):source.retrieve("shipping_fee")
            self.assertIsNone(source.cache)
            self.search.assert_not_called()
            self.file.write_bytes(content);self.policy["revision"]="r1";self.save()

    def test_withdrawal_and_protected_reclassification_discard_existing_cache(self):
        for key,value in (("active",False),("encrypted",True)):
            source=self.make();self.policy[key]=value;self.save()
            with self.assertRaises(ValueError):source.retrieve("shipping_fee")
            self.assertIsNone(source.cache)
            self.search.assert_not_called()
            self.policy[key]=True if key=="active" else False;self.save()

    def test_file_or_directory_symlinks_cannot_reach_scanner(self):
        excluded=self.root/"excluded.py";excluded.write_text("EXCLUDED_SYNTHETIC_SENTINEL")
        self.file.unlink();self.file.symlink_to(excluded)
        with self.assertRaises((OSError,ValueError)):self.make()
        self.scan.assert_not_called()
        self.file.unlink();(self.source/"src").rmdir()
        (self.source/"src").symlink_to(self.root,target_is_directory=True)
        with self.assertRaises((OSError,ValueError)):self.make()
        self.scan.assert_not_called()

    def test_fifo_source_is_rejected_without_blocking_or_scanning(self):
        self.file.unlink();os.mkfifo(self.file)
        with self.assertRaises(ValueError):self.make()
        self.scan.assert_not_called()

    def test_tampered_copy_or_extra_cached_file_cannot_be_retrieved(self):
        for extra in (False,True):
            source=self.make()
            target=source.cache/("extra.py" if extra else "src/app.py")
            target.write_text("unscanned content")
            with self.assertRaises(ValueError):source.retrieve("shipping_fee")
            self.assertIsNone(source.cache)
        self.search.assert_not_called()

    def test_forged_excerpts_wrong_paths_and_inconsistent_exit_codes_are_rejected(self):
        for result in ({"exit_code":0,"matches":[{"path":"private.py","line":1,"text":"secret"}]},
                       {"exit_code":0,"matches":[{"path":"src/app.py","line":1,"text":"invented shipping_fee"}]},
                       {"exit_code":0,"matches":[]}, {"exit_code":2,"matches":[]}):
            source=self.make();self.search.return_value=result
            with self.assertRaises(ValueError):source.retrieve("shipping_fee")
            self.assertIsNone(source.cache)

    def test_authority_change_during_scan_invalidates_result_and_purges_copy(self):
        def scan(snapshot):
            self.policy["active"]=False;self.save()
            return {"exit_code":0,"findings":[]}
        self.scan.side_effect=scan
        with self.assertRaises(ValueError):self.make()
        self.assertEqual(list(self.root.glob("approved.*")),[])
        self.search.assert_not_called()

    def test_redaction_failure_and_malformed_scanner_report_fail_closed(self):
        report=[{"RuleID":"synthetic","Match":"REDACTED","Secret":qualification.CANARY}]
        with self.assertRaises(ValueError):
            qualification.scanner_result(1,json.dumps(report).encode(),b"",b"")
        with self.assertRaises(ValueError):
            qualification.scanner_result(0,b"{}",b"",b"")


if __name__=="__main__":unittest.main()
