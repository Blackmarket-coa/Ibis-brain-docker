import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import qualify_mobile_compiler as lab
import test_mobile_failure_audit as fixture
from mobile_compiler_episode import CompilerTool,CompilerEpisode
from mobile_bundle_episode import BundleTool,terminal_receipt,independent
from mobile_bundle_request import packet
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME

class MobileCompilerTests(unittest.TestCase):
    def setUp(self):
        f=fixture.MobileFailureAuditTests();f.setUp();self.addCleanup(f.doCleanups);self.root=f.root;self.saved=f.saved();parent=f.Controller;policy_parent=parent.__bases__[0]
        class Controller(parent):
            def verify_mobile(self,label,gate,private=False):
                if private:return policy_parent.verify_mobile(self,label,gate,True)
                return super().verify_mobile(label,gate,False)
        self.Controller=Controller;self.controller=Controller(self.root,self.root);self.tool=CompilerTool(self.controller,'a'*64)
    def episode(self,initial=None):return CompilerEpisode(self.controller,self.tool,'agent',initial or self.saved[1])
    def prepare(self,e):e.dispatch(READ,{'snapshot_id':e.sid});e.dispatch(NAME,{'snapshot_id':e.sid})
    def submit_test(self,e,files):e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'files':files});e.dispatch(NAME,{'snapshot_id':e.sid})
    def test_syntax_failure_has_exact_hashes_and_never_runs_behavior(self):
        e=self.episode();self.prepare(e);r=e.last
        self.assertEqual(r['failure_code'],'candidate_syntax_invalid');self.assertEqual(r['syntax']['files'][lab.task.HELPER]['category'],'duplicate_export');self.assertEqual(r['source_sha256'],lab.file_hashes(e.files))
        self.assertEqual((self.tool.executions,self.tool.parse_executions,self.tool.behavioral_executions),(1,1,0));self.assertEqual(self.controller.counts['public'],0)
    def test_valid_syntax_still_exposes_wiring_and_cli_failures(self):
        e=self.episode(self.saved[0]);self.prepare(e);self.assertEqual(e.last['kind'],'behavioral');self.assertEqual(e.last['failed_groups'],['cli_validation','wiring']);self.assertTrue(all(d['syntax_valid'] for d in e.last['syntax']['files'].values()))
    def test_compile_success_is_not_link_or_behavior_acceptance(self):
        files=lab.task.reference();files[lab.task.HELPER]='import "unavailable";\n'+files[lab.task.HELPER];e=self.episode(files);self.prepare(e)
        self.assertTrue(all(d['syntax_valid'] for d in e.last['syntax']['files'].values()));self.assertFalse(e.last['passed']);self.assertEqual(self.tool.behavioral_executions,1)
    def test_cache_is_defensive_and_does_not_recompile(self):
        e=self.episode();self.prepare(e);r=self.tool.invoke({'snapshot_id':e.sid});r['syntax']['files'][lab.task.HELPER]['identifier']='forged'
        self.assertNotEqual(self.tool.invoke({'snapshot_id':e.sid})['syntax']['files'][lab.task.HELPER]['identifier'],'forged');self.assertEqual(self.controller.syntax_runs,1)
    def test_missing_spent_cache_cannot_reexecute(self):
        e=self.episode();self.prepare(e);del self.tool.cache[e.sid]
        with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
        self.assertEqual(self.controller.syntax_runs,1)
    def test_forged_compiler_hash_spends_attempt_without_behavior_or_cache(self):
        e=self.episode();old=self.controller.syntax
        def forged(*a):
            r=old(*a);r['files'][lab.task.HELPER]['source_sha256']='0'*64;return r
        with patch.object(self.controller,'syntax',side_effect=forged):
            with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
        self.assertNotIn(e.sid,self.tool.cache);self.assertEqual(self.tool.behavioral_executions,0)
        with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
        self.assertEqual(self.controller.syntax_runs,1)
    def test_revocation_between_compile_and_behavior_blocks_release(self):
        e=self.episode(lab.task.reference());old=self.controller.syntax
        def revoke(*a):
            r=old(*a);p=json.loads(e.gate.policy_file.read_text());p['active']=False;e.gate.policy_file.write_text(json.dumps(p));return r
        with patch.object(self.controller,'syntax',side_effect=revoke):
            with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
        self.assertEqual(self.tool.behavioral_executions,0);self.assertNotIn(e.sid,self.tool.cache)
    def test_changed_helper_invalidates_cached_compiler_truth(self):
        e=self.episode();self.prepare(e);(e.gate.root/lab.task.HELPER).write_text('changed')
        with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
    def test_invalid_submitted_source_consumes_edit_then_gets_one_repair(self):
        e=self.episode(self.saved[0]);self.prepare(e);self.submit_test(e,self.saved[1]);self.assertEqual(e.edits,1);self.assertEqual(e.last['failure_code'],'candidate_syntax_invalid')
        self.submit_test(e,lab.task.reference());receipt=terminal_receipt(e);self.assertTrue(receipt['development_passed']);self.assertEqual(e.edits,2)
        final,_=independent(self.controller,e,receipt,'private');self.assertTrue(final['independent_passed'])
    def test_two_failed_edits_end_without_private_or_extra_repair(self):
        e=self.episode();self.prepare(e)
        for i in range(2):
            files={**self.saved[1],lab.task.ENTRY:self.saved[1][lab.task.ENTRY]+'\n// revision '+str(i)};self.submit_test(e,files)
        receipt=terminal_receipt(e);final,r=independent(self.controller,e,receipt,'not-run');self.assertIsNone(r);self.assertFalse(final['development_passed']);self.assertEqual(e.available(),[]);self.assertEqual(self.controller.counts['independent'],0)
    def test_partial_and_stale_bundle_are_denied_without_budget_change(self):
        e=self.episode();self.prepare(e);before=(e.sid,e.edits,len(self.tool.registered))
        for args in ({'parent_snapshot_id':e.sid,'files':{lab.task.ENTRY:lab.task.reference()[lab.task.ENTRY]}},{'parent_snapshot_id':'0'*64,'files':lab.task.reference()}):
            with self.assertRaises(ValueError):e.dispatch(SUBMIT,args)
            self.assertEqual((e.sid,e.edits,len(self.tool.registered)),before)
    def test_compact_request_contains_only_current_compiler_evidence(self):
        e=self.episode();p,state=packet(e);self.assertNotIn('files',state);self.prepare(e);p,state=packet(e)
        self.assertEqual(state['current_public_test']['syntax']['files'][lab.task.HELPER]['category'],'duplicate_export');self.assertEqual(p['tool_choice']['function']['name'],SUBMIT);self.assertEqual(len(p['messages']),2)
        old_sid=e.sid;e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'files':lab.task.reference()});p,state=packet(e);self.assertIsNone(state['current_public_test']);self.assertNotIn(old_sid,json.dumps(p))
        for group in lab.task.PRIVATE_GROUPS:self.assertNotIn(group,json.dumps(p))
    def test_forged_last_feedback_is_not_request_or_terminal_authority(self):
        e=self.episode();self.prepare(e);e.last['syntax']['files'][lab.task.HELPER]['category']='none'
        with self.assertRaises(ValueError):packet(e)
    def test_old_profile_remains_unchanged_and_wrong_tool_is_rejected(self):
        old=BundleTool(self.controller,'b'*64)
        with self.assertRaises(ValueError):CompilerEpisode(self.controller,old,'wrong',self.saved[1])
        self.assertEqual(old.parse_executions,0)
    def test_controlled_native_requests_use_five_compiles_three_public_and_two_private(self):
        r=lab.controls(self.controller,self.tool,self.root,self.saved[1]);self.assertTrue(r['passed'])
        self.assertEqual((self.tool.executions,self.tool.parse_executions,self.tool.behavioral_executions,self.controller.modules_parsed),(5,5,3,10));self.assertEqual(self.controller.counts,{'public':3,'independent':2})
        self.assertEqual(sum(c['turns'] for c in r['cases'].values()),8);self.assertEqual(sum(c['native_calls'] for c in r['cases'].values()),10);self.assertFalse(r['cases']['helper-repair']['first_submission_passed'])
    def job(self,kind='pass'):
        work=self.root/'job';work.mkdir();parent=self.Controller
        class Controller(parent):
            def close(self):
                super().close()
                if kind=='cleanup':raise ValueError('PRIVATE_SENTINEL')
            def verify_mobile(self,label,gate,private=False):
                r=super().verify_mobile(label,gate,private)
                if kind=='private' and private:r['passed']=False;r['groups'][0]['passed']=False
                return r
        with patch.object(lab,'Benchmark',Controller),patch.object(lab,'bind_audit',side_effect=ValueError('changed') if kind=='guard' else None,return_value=(self.saved[1],{})),patch.object(lab.old.acquisition,'guard'):
            r=lab.evaluate(self.root,work)
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(r));return r
    def test_offline_fixture_finalization_does_not_claim_model_or_generated_repair(self):
        r=self.job();self.assertTrue(r['passed'],r.get('failure'));self.assertEqual(r['actual_execution_counts'],{'snapshots':5,'parses':5,'behavioral':3,'independent':2,'modules_parsed':10})
        self.assertEqual((r['controlled_native_turns'],r['controlled_native_calls'],r['controlled_submissions']),(8,10,3))
        for k in ('models_evaluated','generated_repair','model_qualified','candidate_qualified','automatic_coding_enabled','worker_connected','production_services_changed','repository_files_edited','real_native_files_modified'):self.assertFalse(r[k])
        self.assertEqual(r['model_requests_started'],0);self.assertTrue(all(c['terminal']['acceptance_finalized'] for c in r['controls']['cases'].values()))
    def test_cleanup_failure_invalidates_fixture_terminal(self):
        r=self.job('cleanup');self.assertFalse(r['passed']);self.assertTrue(all(not c['terminal']['acceptance_finalized'] for c in r['controls']['cases'].values()))
    def test_private_failure_blocks_integration(self):self.assertFalse(self.job('private')['passed'])
    def test_final_audit_guard_blocks_integration(self):self.assertFalse(self.job('guard')['passed'])
    def audit_fixture(self):
        work=self.root/'audit';work.mkdir();parent=self.Controller
        class Controller(parent):
            def syntax(self,label,gate):
                r=super().syntax(label,gate);d=self.work/label;d.mkdir();(d/'syntax.json').write_text(json.dumps(r));return r
            def verify_mobile(self,label,gate,private=False):
                r=super().verify_mobile(label,gate,private);d=self.work/label;d.mkdir();(d/'host-verification.json').write_text(json.dumps(r));return r
        with patch.object(lab.previous,'Benchmark',Controller),patch.object(lab.previous,'bind_saved',return_value=(self.saved,{})),patch.object(lab.old.acquisition,'guard'):
            r=lab.previous.evaluate(self.root,work)
        self.assertTrue(r['passed']);return work,r,(work/'manifest.json').read_bytes()
    def test_successful_audit_sources_parser_and_raw_behavior_reports_are_bound(self):
        work,r,raw=self.audit_fixture();reader=lab.old.reuse.read_artifact
        def read(root,name):return raw if name==lab.PATH else reader(work if root==(self.root/lab.PATH).parent else root,name)
        with patch.object(lab,'SHA',lab.old.sha(raw)),patch.object(lab.previous,'bind_saved',return_value=(self.saved,{})),patch.object(lab.old.reuse,'read_artifact',side_effect=read):
            initial,binding=lab.bind_audit(self.root);self.assertEqual(initial,self.saved[1]);self.assertFalse(binding['historical_candidate_qualified'])
            (work/'parse-saved-2/syntax.json').write_text('{}')
            with self.assertRaises(ValueError):lab.bind_audit(self.root)
    def test_bad_audit_hash_stops_before_nested_lineage_reads(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.previous,'bind_saved') as prior:
            with self.assertRaises(ValueError):lab.bind_audit(self.root)
            prior.assert_not_called()
    def test_strict_audit_flags_cannot_claim_model_or_private_work(self):
        work,r,raw=self.audit_fixture();reader=lab.old.reuse.read_artifact;box=[raw]
        def read(root,name):return box[0] if name==lab.PATH else reader(work if root==(self.root/lab.PATH).parent else root,name)
        with patch.object(lab.previous,'bind_saved',return_value=(self.saved,{})),patch.object(lab.old.reuse,'read_artifact',side_effect=read):
            for key,value in (('passed',1),('models_evaluated',True),('owned_containers_cleaned',False),('private_tests_run',True)):
                box[0]=json.dumps({**r,key:value}).encode()
                with patch.object(lab,'SHA',lab.old.sha(box[0])):
                    with self.assertRaises(ValueError):lab.bind_audit(self.root)
    def test_durable_marker_preserves_102_and_prevents_repeated_integration(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        prior=self.root/'coder-tools/coder-102-once';prior.write_text('preserved')
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_audit',return_value=(self.saved[1],{})),patch.object(lab,'evaluate',return_value={'passed':True}) as run:
            with patch('sys.argv',['integration','--base',str(self.root)]):
                lab.main()
                with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(prior.read_text(),'preserved')

if __name__=='__main__':unittest.main()
