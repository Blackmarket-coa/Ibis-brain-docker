import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock,patch

import gated_navigation as gated
import model_navigation as nav
import qualify_model_tools as model


class GatedNavigationTests(unittest.TestCase):
    def authority(self):
        authority=gated.SourceAuthority.__new__(gated.SourceAuthority)
        authority.gates={"python":SimpleNamespace(policy={"scope_id":"fixture","revision":"r1",
            "files":{"pricing.py":"expected-hash"}},policy_sha="policy-hash",receipt={"binding_sha256":"binding-hash"})}
        authority.check=MagicMock()
        return authority

    def history(self):
        return [{"tool":"search_source","args":{"query":"shipping_fee"},"result":{
            "scope_id":"fixture","revision":"r1","policy_sha256":"policy-hash","binding_sha256":"binding-hash",
            "matches":[{"path":"pricing.py","line":1,"text":"def shipping_fee():\n"}]}}]

    def test_source_search_tool_is_opt_in_and_rejects_invalid_arguments(self):
        call={"id":"call_search","type":"function","function":{"name":"search_source",
            "arguments":json.dumps({"query":"shipping_fee"})}}
        choice={"finish_reason":"tool_calls","message":{"role":"assistant","tool_calls":[call]}}
        with self.assertRaises(ValueError):nav.tool_calls(choice,"python")
        nav.tool_calls(choice,"python",True)
        for args in ({"query":"shipping_fee","path":"/private"},{"query":"shipping_fee; run()"}):
            call["function"]["arguments"]=json.dumps(args)
            with self.assertRaises(ValueError):nav.tool_calls(choice,"python",True)
        self.assertNotIn("search_source",[tool["function"]["name"] for tool in nav.tools()])

    def test_navigator_must_match_the_exact_scanned_source_hashes(self):
        authority=self.authority()
        authority.verify_navigator("python",{"source_hashes":{"pricing.py":"expected-hash"}})
        for files in ({"pricing.py":"other"},{"pricing.py":"expected-hash","extra.py":"other"}):
            with self.assertRaises(ValueError):authority.verify_navigator("python",{"source_hashes":files})

    def test_final_answer_needs_real_search_with_current_provenance(self):
        authority=self.authority()
        authority.verify_history(self.history(),"python","shipping_fee",False)
        with self.assertRaises(ValueError):authority.verify_history([],"python","shipping_fee",False)
        for field in ("revision","policy_sha256","binding_sha256","scope_id"):
            history=self.history();history[0]["result"][field]="stale"
            with self.assertRaises(ValueError):authority.verify_history(history,"python","shipping_fee",False)
        history=self.history();history[0]["args"]["query"]="different"
        with self.assertRaises(ValueError):authority.verify_history(history,"python","shipping_fee",False)

    def test_absence_needs_an_empty_search_for_the_exact_missing_name(self):
        authority=self.authority();history=self.history()
        target="BMC_symbol_that_does_not_exist"
        history[0]["args"]["query"]=target;history[0]["result"]["matches"]=[]
        authority.verify_history(history,"python",target,True)
        history[0]["result"]["matches"]=[{"path":"pricing.py","line":1,"text":"unexpected"}]
        with self.assertRaises(ValueError):authority.verify_history(history,"python",target,True)

    def test_withdrawn_authority_blocks_before_model_http_request(self):
        with TemporaryDirectory() as directory:
            session=model.Session(Path(directory),Path(directory)/"attempt.fixture")
            session.source_guard=MagicMock(side_effect=ValueError("withdrawn authority"))
            with patch.object(model.foundation,"guard"),patch.object(model.sp,"Popen") as generate:
                with self.assertRaisesRegex(ValueError,"withdrawn authority"):
                    model.evaluate_case(session,"client",None,"python",False,Path(directory),self.authority())
                generate.assert_not_called()


if __name__=="__main__":unittest.main()
