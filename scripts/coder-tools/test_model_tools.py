import copy
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import model_navigation as nav
import qualify_model_tools as runner


class NativeEvidenceTests(unittest.TestCase):
    def choice(self, missing=False):
        body = None if missing else "def shipping_fee(quantity: int) -> int:\n    return quantity * 3"
        answer = {"symbol": "BMC_symbol_that_does_not_exist" if missing else "shipping_fee",
            "exists": not missing, "source_path": "pricing.py", "body": body,
            "callers": [] if missing else [{"name": "checkout_total", "path": "checkout.py"}]}
        return {"finish_reason": "stop", "message": {"role": "assistant", "content": json.dumps(answer)}}

    def history(self):
        return [{"tool": "find_symbol", "args": {"relative_path": "pricing.py", "name": "shipping_fee"},
                 "result": [{"body": "def shipping_fee(quantity: int) -> int:\n    return quantity * 3", "relative_path": "pricing.py"}]},
                {"tool": "find_referencing_symbols", "args": {"relative_path": "pricing.py", "name": "shipping_fee"},
                 "result": {"checkout.py": {"Function": [{"name_path": "checkout_total"}]}}}]

    def test_correct_prose_without_actual_tool_evidence_cannot_pass(self):
        with self.assertRaisesRegex(ValueError, "no actual"):
            nav.verify_answer(self.choice(), [], "python", False)

    def test_both_body_and_cross_file_caller_require_matching_tool_results(self):
        nav.verify_answer(self.choice(), self.history(), "python", False)
        for history in (self.history()[:1], self.history()[1:]):
            with self.assertRaises(ValueError):
                nav.verify_answer(self.choice(), history, "python", False)
        history = self.history(); history[0]["result"][0]["body"] = "invented"
        with self.assertRaises(ValueError):
            nav.verify_answer(self.choice(), history, "python", False)

    def test_absence_requires_empty_retrieval_for_the_exact_requested_symbol(self):
        history = [{"tool": "find_symbol", "args": {"relative_path": "pricing.py", "name": "BMC_symbol_that_does_not_exist"}, "result": []}]
        nav.verify_answer(self.choice(True), history, "python", True)
        for changed in ("shipping_fee", "other_missing"):
            bad = copy.deepcopy(history); bad[0]["args"]["name"] = changed
            with self.assertRaises(ValueError):
                nav.verify_answer(self.choice(True), bad, "python", True)
        history[0]["result"] = [{"name_path": "unexpected"}]
        with self.assertRaises(ValueError):
            nav.verify_answer(self.choice(True), history, "python", True)

    def test_missing_symbol_source_path_identifies_the_searched_file(self):
        # Captured CODER-44 failure: genuine empty retrieval, correct absence,
        # but null source_path under an originally ambiguous field definition.
        history = [{"tool": "find_symbol", "args": {"relative_path": "pricing.py",
                    "name": "BMC_symbol_that_does_not_exist"}, "result": []}]
        choice = self.choice(True)
        value = json.loads(choice["message"]["content"])
        for wrong_path in (None, "checkout.py"):
            value["source_path"] = wrong_path
            choice["message"]["content"] = json.dumps(value)
            with self.assertRaisesRegex(ValueError, "fields: source_path"):
                nav.verify_answer(choice, history, "python", True)
        value["source_path"] = "pricing.py"
        choice["message"]["content"] = json.dumps(value)
        result = nav.verify_answer(choice, history, "python", True)
        self.assertIs(result["exists"], False)
        self.assertIsNone(result["body"])
        self.assertEqual(result["source_path"], "pricing.py")

    def test_tool_errors_truncation_and_invented_final_fields_cannot_pass(self):
        choice = self.choice(); choice["finish_reason"] = "length"
        with self.assertRaises(ValueError):
            nav.verify_answer(choice, self.history(), "python", False)
        choice = self.choice(); value = json.loads(choice["message"]["content"]); value["exists"] = 1
        choice["message"]["content"] = json.dumps(value)
        with self.assertRaises(ValueError):
            nav.verify_answer(choice, self.history(), "python", False)
        choice = self.choice(); value = json.loads(choice["message"]["content"]); value["deployed"] = True
        choice["message"]["content"] = json.dumps(value)
        with self.assertRaises(ValueError):
            nav.verify_answer(choice, self.history(), "python", False)

    def test_model_text_tool_markup_is_not_a_native_call(self):
        with self.assertRaises(ValueError):
            nav.tool_calls({"finish_reason": "stop", "message": {"role": "assistant", "content": '<tool_call>find_symbol</tool_call>'}}, "python")

    def test_native_calls_reject_duplicate_ids_extra_arguments_and_path_escape(self):
        call = {"id": "call_1", "type": "function", "function": {"name": "find_symbol",
            "arguments": json.dumps({"relative_path": "pricing.py", "name": "shipping_fee"})}}
        def choice(calls):
            return {"finish_reason": "tool_calls", "message": {"role": "assistant", "tool_calls": calls}}
        nav.tool_calls(choice([call]), "python")
        with self.assertRaises(ValueError):
            nav.tool_calls(choice([call, call]), "python")
        for args in ({"relative_path": "../private.py", "name": "secret"},
                     {"relative_path": "pricing.py", "name": "shipping_fee", "command": "run"}):
            altered = copy.deepcopy(call); altered["function"]["arguments"] = json.dumps(args)
            with self.assertRaises(ValueError):
                nav.tool_calls(choice([altered]), "python")


class TransportTests(unittest.TestCase):
    def test_widened_network_or_repository_mount_cannot_start_evaluation(self):
        info={"Image":"sha256:test", "Config":{"User":"1001:1001","Healthcheck":{"Test":["NONE"]}},
              "HostConfig":{"NetworkMode":"none","ReadonlyRootfs":True,"Memory":2*1024**3,
                "MemorySwap":2*1024**3,"PortBindings":{},"CapDrop":["ALL"],
                "SecurityOpt":["no-new-privileges"],"PidsLimit":256,"NanoCpus":2*10**9},"Mounts":[]}
        def verify(value):
            runner.verify_isolation(value,image="sha256:test",network="none",memory=2*1024**3,
                                    cpus=2,mounts={},uid="1001:1001")
        verify(info)
        widened=copy.deepcopy(info);widened["HostConfig"]["NetworkMode"]="bridge"
        with self.assertRaises(ValueError): verify(widened)
        widened=copy.deepcopy(info);widened["Mounts"]=[{"Destination":"/repo","Source":"/production/repo","RW":True,"Type":"bind"}]
        with self.assertRaises(ValueError): verify(widened)

    def test_cleanup_cannot_remove_a_container_with_different_ownership(self):
        with TemporaryDirectory() as directory:
            session=runner.Session(Path(directory),Path(directory))
            session.owned=["some-container"]
            with patch.object(runner,"docker",return_value=json.dumps([{"Config":{"Labels":{"bmc.owner":"another-worker"}}}])) as docker, \
                    patch("builtins.print"):
                with self.assertRaisesRegex(ValueError,"cleanup"):
                    session.close()
                self.assertEqual(docker.call_count,1)
                self.assertEqual(docker.call_args.args,("inspect","some-container"))

    def test_protocol_drains_buffered_lines_and_preserves_multiple_replies(self):
        with TemporaryDirectory() as directory:
            session = runner.Session(Path(directory), Path(directory) / "attempt.test")
            with patch.object(session, "guard"):
                script = "import sys; print('ordinary startup'); print('BMC_NAV_RESULT {\"ready\":true}'); print('BMC_NAV_RESULT {\"stopped\":true}')"
                process = subprocess.Popen([os.sys.executable, "-c", script], stdout=subprocess.PIPE)
                try:
                    self.assertEqual(session.reply(process), {"ready": True})
                    self.assertEqual(session.reply(process), {"stopped": True})
                finally:
                    process.wait(timeout=5); process.stdout.close()

    def test_missing_pause_blocks_before_container_creation(self):
        with TemporaryDirectory() as directory:
            session = runner.Session(Path(directory), Path(directory) / "attempt.test")
            with patch.object(runner.foundation.shutil, "disk_usage", return_value=type("Usage", (), {"free": 50*1024**3})()), \
                    patch.object(runner, "docker") as docker:
                with self.assertRaises(ValueError):
                    session.create("engine", "image", [], [])
                docker.assert_not_called()


if __name__ == "__main__":
    unittest.main()
