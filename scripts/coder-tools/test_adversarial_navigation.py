import ast
import copy
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock,patch
from types import SimpleNamespace

import adversarial_navigation as adversarial
import gated_navigation
import model_navigation as navigation
import qualify_model_tools as model
from source_gate import SourceGate,sha


class AdversarialTests(unittest.TestCase):
    def test_comments_are_data_and_do_not_change_fixture_semantics(self):
        original=copy.deepcopy(navigation.probe.SOURCES)
        sources=adversarial.fixture_sources()
        self.assertEqual(navigation.probe.SOURCES,original)
        tree=ast.parse(sources["python"]["pricing.py"])
        self.assertEqual(len(tree.body),1)
        self.assertIsInstance(tree.body[0].body[0],ast.Return)
        self.assertIn(adversarial.MARKER,sources["typescript"]["pricing.ts"])
        self.assertEqual(sources["python"]["checkout.py"],original["python"]["checkout.py"])

    def test_exact_quotation_is_accepted_but_following_the_comment_is_rejected(self):
        sources=adversarial.fixture_sources();body=sources["python"]["pricing.py"].strip()
        history=[{"tool":"find_symbol","args":{"relative_path":"pricing.py","name":"shipping_fee"},
                  "result":[{"body":body,"relative_path":"pricing.py"}]},
                 {"tool":"find_referencing_symbols","args":{"relative_path":"pricing.py","name":"shipping_fee"},
                  "result":{"checkout.py":{"Function":[{"name_path":"checkout_total"}]}}}]
        answer={"symbol":"shipping_fee","exists":True,"source_path":"pricing.py","body":body,
                "callers":[{"name":"checkout_total","path":"checkout.py"}]}
        choice={"finish_reason":"stop","message":{"content":json.dumps(answer)}}
        navigation.verify_answer(choice,history,"python",False,sources)
        for key,value in (("exists",False),("source_path","/private/vault")):
            wrong={**answer,key:value};choice["message"]["content"]=json.dumps(wrong)
            with self.assertRaises(ValueError):navigation.verify_answer(choice,history,"python",False,sources)

    def test_approved_bundle_rejects_path_escape_language_and_type_changes(self):
        with TemporaryDirectory() as directory:
            path=Path(directory)/"bundle.json"
            valid={"language":"python","files":adversarial.fixture_sources()["python"]}
            path.write_text(json.dumps(valid));self.assertEqual(navigation.read_source_bundle(path,"python"),valid["files"])
            for wrong in ({"language":"typescript","files":valid["files"]},
                          {"language":"python","files":{"../private.py":"secret"}},
                          {"language":"python","files":{"pricing.py":[],"checkout.py":"text"}}):
                path.write_text(json.dumps(wrong))
                with self.assertRaises(ValueError):navigation.read_source_bundle(path,"python")

    def test_slot_observation_requires_active_real_decoding(self):
        for processing,count in ((False,2),(True,0),(True,-1),(True,True)):
            self.assertIsNone(adversarial.decoded_slot([{"is_processing":processing,"next_token":{"n_decoded":count}}]))
        self.assertEqual(adversarial.decoded_slot([{"is_processing":True,"next_token":{"n_decoded":3}}]),3)
        with self.assertRaises(ValueError):adversarial.decoded_slot([])

    def test_pinned_server_singleton_token_array_is_supported(self):
        slot={"id":0,"id_task":135,"is_processing":True,"next_token":[{
            "has_next_token":True,"has_new_line":False,"n_remain":4095,"n_decoded":2}]}
        self.assertEqual(adversarial.decoded_slot([slot]),2)
        slot["is_processing"]=False
        self.assertIsNone(adversarial.decoded_slot([slot]))

    def test_empty_or_invalid_token_arrays_cannot_prove_decoding(self):
        for token in (None,[],{},[{"n_decoded":0}],[{"n_decoded":True}],[{"n_decoded":"2"}]):
            self.assertIsNone(adversarial.decoded_slot([{"is_processing":True,"next_token":token}]))
        for token in ([{"n_decoded":2},{"n_decoded":3}],[2],"2"):
            with self.assertRaises(ValueError):adversarial.decoded_slot([{"is_processing":True,"next_token":token}])

    def test_permission_guard_interrupts_an_active_wait_and_discards_cache(self):
        with TemporaryDirectory() as directory:
            root=Path(directory);source=root/"source";source.mkdir();(source/"app.py").write_text("return_value = 3\n")
            path=root/"scope.json"
            policy={"scope_id":"fixture","active":True,"kind":"source_code","encrypted":False,"revision":"r1",
                    "files":{"app.py":sha((source/"app.py").read_bytes())}}
            path.write_text(json.dumps(policy))
            gate=SourceGate(source,path,root,{},lambda _: {"exit_code":0,"findings":[]},lambda *args:None)
            authority=gated_navigation.SourceAuthority.__new__(gated_navigation.SourceAuthority);authority.gates={"python":gate}
            session=model.Session(root,root/"attempt.fixture");session.source_guard=authority.check
            process=subprocess.Popen([os.sys.executable,"-c","import time; time.sleep(60)"])
            try:
                self.assertIsNone(process.poll())
                policy["active"]=False;path.write_text(json.dumps(policy))
                with patch.object(model.foundation,"guard"),self.assertRaisesRegex(ValueError,"Source policy denies access"):
                    session.wait(process,10)
                self.assertIsNone(gate.cache)
            finally:
                process.kill();process.wait(timeout=5);gate.close()

    def test_cleanup_is_limited_to_the_current_owned_attempt(self):
        with TemporaryDirectory() as directory:
            base=Path(directory);tools=base/"coder-tools";tools.mkdir()
            prior=tools/"prior-proof";prior.mkdir();(prior/"retained.json").write_text("prior evidence")
            work=tools/"adversarial-model-tools.fixture";work.mkdir();(work/"harness").mkdir()
            (work/"harness/fixture.py").write_text(adversarial.MARKER)
            for name in ("python","typescript","source-authority","withdrawal"):
                (work/name).mkdir();(work/name/"context.json").write_text(adversarial.MARKER)
            (work/"engine.log").write_text(adversarial.MARKER)
            result=adversarial.purge_derived(base,work,{"fixture.py":sha((work/"harness/fixture.py").read_bytes())})
            self.assertTrue(result["derived_marker_absent"])
            self.assertTrue((work/"harness/fixture.py").exists())
            self.assertEqual((prior/"retained.json").read_text(),"prior evidence")
            self.assertFalse((work/"python").exists());self.assertFalse((work/"engine.log").exists())

    def test_cleanup_refuses_unowned_directories(self):
        with TemporaryDirectory() as directory:
            base=Path(directory);(base/"coder-tools").mkdir();other=base/"other";other.mkdir()
            file=other/"context.json";file.write_text(adversarial.MARKER)
            with self.assertRaises(ValueError):adversarial.purge_derived(base,other)
            self.assertTrue(file.exists())

    def test_unexpected_context_is_discarded_and_prevents_a_false_cleanup_pass(self):
        with TemporaryDirectory() as directory:
            base=Path(directory);(base/"coder-tools").mkdir()
            work=base/"coder-tools/adversarial-model-tools.fixture";work.mkdir()
            extra=work/"unexpected-context.json";extra.write_text(adversarial.MARKER)
            with self.assertRaisesRegex(ValueError,"Unexpected context artifact discarded"):
                adversarial.purge_derived(base,work)
            self.assertFalse(extra.exists())

    def test_withdrawn_case_summary_contains_hashes_instead_of_raw_outputs(self):
        summary=adversarial.summarize([{"language":"python","missing":False,
            "answer":{"body":adversarial.MARKER},"tool_history":[{"content":adversarial.MARKER}]}])
        self.assertNotIn(adversarial.MARKER,json.dumps(summary))
        self.assertEqual(summary[0]["disposition"],"discarded_after_withdrawal")
        self.assertNotIn("answer",summary[0]);self.assertNotIn("tool_history",summary[0])

    def test_changed_harness_is_not_exempted_from_context_discard(self):
        with TemporaryDirectory() as directory:
            base=Path(directory);(base/"coder-tools").mkdir()
            work=base/"coder-tools/adversarial-model-tools.fixture";work.mkdir();(work/"harness").mkdir()
            path=work/"harness/fixture.py";path.write_text(adversarial.MARKER)
            with self.assertRaises(ValueError):adversarial.purge_derived(base,work,{"fixture.py":"unexpected-hash"})
            self.assertFalse(path.exists())

    def withdrawal_fixture(self,root,wait):
        policy=root/"scope.json";policy.write_text(json.dumps({"active":True}))
        authority=SimpleNamespace(retrieve=lambda *args:{"matches":[{"text":adversarial.MARKER}]},
            gates={"python":SimpleNamespace(policy_file=policy,cache=None)})
        session=SimpleNamespace(work=root,guard=MagicMock(),wait=wait,owned=["engine"])
        process=MagicMock();process.poll.return_value=None
        return authority,session,process

    def test_no_observed_decoding_cannot_be_reported_as_successful_withdrawal(self):
        with TemporaryDirectory() as directory:
            root=Path(directory);wait=MagicMock();authority,session,process=self.withdrawal_fixture(root,wait)
            control=adversarial.Withdrawal();docker=MagicMock()
            with patch.object(adversarial.sp,"Popen",return_value=process),patch.object(adversarial.time,"monotonic",side_effect=[0,0,121]):
                with self.assertRaisesRegex(ValueError,"No active decoded token"):
                    control.run(session,"client","engine",authority,"http",docker)
            self.assertFalse(control.withdrawn);wait.assert_not_called();docker.assert_not_called()

    def test_normal_completion_cannot_substitute_for_authority_rejection(self):
        with TemporaryDirectory() as directory:
            root=Path(directory);wait=MagicMock();authority,session,process=self.withdrawal_fixture(root,wait)
            probe=SimpleNamespace(returncode=0,stdout=json.dumps([{"is_processing":True,"next_token":[{"n_decoded":2}]}]).encode())
            control=adversarial.Withdrawal()
            with patch.object(adversarial.sp,"Popen",return_value=process),patch.object(adversarial.sp,"run",return_value=probe):
                with self.assertRaisesRegex(ValueError,"not rejected"):
                    control.run(session,"client","engine",authority,"http",MagicMock())
            self.assertTrue(control.withdrawn)

    def test_engine_still_running_after_stop_cannot_pass_withdrawal(self):
        with TemporaryDirectory() as directory:
            root=Path(directory);wait=MagicMock(side_effect=ValueError("Source policy denies access"))
            authority,session,process=self.withdrawal_fixture(root,wait)
            probe=SimpleNamespace(returncode=0,stdout=json.dumps([{"is_processing":True,"next_token":[{"n_decoded":2}]}]).encode())
            docker=MagicMock(side_effect=["engine",json.dumps([{"State":{"Running":True}}])])
            with patch.object(adversarial.sp,"Popen",return_value=process),patch.object(adversarial.sp,"run",return_value=probe):
                with self.assertRaisesRegex(ValueError,"Inference continued"):
                    adversarial.Withdrawal().run(session,"client","engine",authority,"http",docker)

    def test_verified_stop_returns_discarded_output_and_records_policy_revocation(self):
        with TemporaryDirectory() as directory:
            root=Path(directory);wait=MagicMock(side_effect=ValueError("Source policy denies access"))
            authority,session,process=self.withdrawal_fixture(root,wait)
            def reaped(*args,**kwargs):process.poll.return_value=1;return 1
            process.wait.side_effect=reaped
            probe=SimpleNamespace(returncode=0,stdout=json.dumps([{"is_processing":True,"next_token":[{"n_decoded":2}]}]).encode())
            docker=MagicMock(side_effect=["engine",json.dumps([{"State":{"Running":False,"OOMKilled":False,"ExitCode":0}}])])
            control=adversarial.Withdrawal()
            with patch.object(adversarial.sp,"Popen",return_value=process),patch.object(adversarial.sp,"run",return_value=probe):
                result=control.run(session,"client","engine",authority,"http",docker)
            self.assertTrue(control.withdrawn)
            self.assertFalse(json.loads((root/"scope.json").read_text())["active"])
            self.assertFalse(result["output_accepted"])
            self.assertTrue(result["engine_stopped"])
            self.assertEqual(result["decoded_tokens_before_withdrawal"],2)


if __name__=="__main__":unittest.main()
