import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import qualify_mobile_continuation as lab
import test_mobile_compiler as fixture
import test_mobile_model as transport_fixture
from mobile_compiler_episode import CompilerEpisode,CompilerTool
from mobile_bundle_episode import terminal_receipt,PATHS
RUN_MODEL=lab.run_model

class MobileContinuationTests(unittest.TestCase):
    def setUp(self):
        f=fixture.MobileCompilerTests();f.setUp();self.addCleanup(f.doCleanups);self.root=f.root;self.Controller=f.Controller;self.initial=f.saved[1]
        self.controller=self.Controller(self.root,self.root);self.tool=CompilerTool(self.controller,'a'*64)
    def episode(self):return CompilerEpisode(self.controller,self.tool,'actual-agent',self.initial)
    def transport(self,e,packets,mode='pass'):
        return transport_fixture.MobileModelTests.transport(self,e,packets,mode)
    def run_transport(self,mode='pass'):
        e=self.episode();work=self.root/'transport';work.mkdir();packets=[];report={}
        with patch.object(lab.transport.sp,'Popen',side_effect=self.transport(e,packets,mode)),patch.object(lab.old,'effective_sampler'):
            lab.run_model(SimpleNamespace(guard=self.controller.check,wait=lambda *a:None),'client',e,work,report)
        return e,packets,work,report
    def test_actual_transport_carries_compiler_feedback_from_exact_rejected_checkpoint(self):
        e,packets,work,r=self.run_transport();self.assertTrue(r['development_passed']);self.assertEqual(len(packets),3);self.assertEqual(e.edits,1)
        first=json.loads((work/'turn-1/request-state.json').read_text());second=json.loads((work/'turn-2/request-state.json').read_text())
        self.assertNotIn('files',first);self.assertEqual(second['files'],self.initial);self.assertEqual(second['current_public_test']['failure_code'],'candidate_syntax_invalid');self.assertEqual(second['current_public_test']['syntax']['files'][lab.task.HELPER]['category'],'duplicate_export')
        self.assertEqual(self.tool.behavioral_executions,1);self.assertFalse(r['model_final_requested']);self.assertTrue(all(len(p['messages'])==2 for p in packets))
    def test_native_transport_allows_only_one_recorded_repair(self):
        e,p,w,r=self.run_transport('repair');self.assertEqual(len(p),5);self.assertEqual(e.edits,2);self.assertFalse(e.development_reports[0]['result']['passed']);self.assertTrue(r['development_passed'])
    def test_final_text_and_partial_bundles_cannot_replace_native_work(self):
        with self.assertRaises(ValueError):self.run_transport('text')
    def test_partial_bundle_is_rejected_before_applied_edit(self):
        e=self.episode();work=self.root/'partial';work.mkdir();packets=[]
        with patch.object(lab.transport.sp,'Popen',side_effect=self.transport(e,packets,'partial')),patch.object(lab.old,'effective_sampler'):
            with self.assertRaises(ValueError):lab.run_model(SimpleNamespace(guard=self.controller.check,wait=lambda *a:None),'client',e,work,{})
        self.assertEqual(e.edits,0);self.assertEqual(len(packets),2)
    def test_usage_missing_prompt_is_not_accepted_as_native_dispatch(self):
        with self.assertRaises(ValueError):self.run_transport('usage')
    def job(self,kind='pass'):
        work=self.root/'job';work.mkdir();outer=self;packets=[];initial=lab.file_hashes(self.initial);seen=[];original_controls=lab.previous.controls
        class Controller(self.Controller):
            def close(self):
                super().close()
                if kind=='cleanup':raise ValueError('PRIVATE_SENTINEL')
            def verify_mobile(self,label,gate,private=False):
                r=super().verify_mobile(label,gate,private)
                if kind=='private' and label=='final-independent':r['passed']=False;r['groups'][0]['passed']=False
                return r
        def model(session,client,e,work,r):
            seen.append(lab.file_hashes(e.files));outer.assertEqual(seen[-1],initial)
            with patch.object(lab.transport.sp,'Popen',side_effect=outer.transport(e,packets,'repair' if kind=='repair' else 'usage' if kind=='usage' else 'pass')),patch.object(lab.old,'effective_sampler'):
                RUN_MODEL(SimpleNamespace(guard=session.guard,wait=lambda *a:None),client,e,work,r)
        def controls(c,t,w,i):
            if kind=='controls':raise ValueError('bad controls')
            if kind=='pass':return original_controls(c,t,w,i)
            return {'passed':True,'cases':{}}
        with patch.object(lab,'Benchmark',Controller),patch.object(lab.previous,'controls',side_effect=controls),patch.object(lab,'run_model',side_effect=model),patch.object(lab,'ready_engine',return_value='client') as engine,patch.object(lab,'bind_compiler',side_effect=ValueError('changed') if kind=='guard' else None,return_value=(self.initial,{})),patch.object(lab.old.acquisition,'guard'):
            r=lab.evaluate(self.root,work)
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(r))
        for key in ('model_qualified','candidate_qualified','automatic_coding_enabled','worker_connected','production_services_changed','repository_files_edited','real_native_files_modified','historical_attempt_changed','fresh_task_in_recorded_lab','original_first_attempt_passed','original_trial_passed','unseen_task_qualified'):self.assertFalse(r[key])
        self.assertTrue(r['known_assisted_continuation']);return r,engine.call_count
    def test_full_flow_separates_controlled_and_actual_execution_counts(self):
        r,_=self.job();self.assertTrue(r['passed'],r.get('failure'));self.assertEqual(r['controlled_execution_counts'],{'snapshots':5,'parses':5,'behavioral':3,'independent':2,'modules_parsed':10});self.assertEqual(r['actual_model_execution_counts'],{'snapshots':2,'parses':2,'behavioral':1,'independent':1,'modules_parsed':4})
        self.assertEqual(r['model_requests_started'],3);self.assertEqual(r['model_responses_with_usage'],3);self.assertEqual(r['submissions_started'],1);self.assertEqual(r['status'],'awaiting_review');self.assertTrue(r['terminal_receipt']['acceptance_finalized']);self.assertTrue(r['first_submission_development_passed'])
    def test_repaired_success_does_not_change_original_failed_score(self):
        r,_=self.job('repair');self.assertTrue(r['passed']);self.assertFalse(r['first_submission_development_passed']);self.assertFalse(r['original_first_attempt_passed']);self.assertEqual(r['repairs_used'],1)
    def test_failed_controls_stop_before_model_engine(self):
        r,n=self.job('controls');self.assertFalse(r['passed']);self.assertEqual(n,0);self.assertEqual(r['model_requests_started'],0)
    def test_cleanup_failure_blocks_terminal_finalization(self):
        r,_=self.job('cleanup');self.assertFalse(r['passed']);self.assertFalse(r['terminal_receipt']['acceptance_finalized'])
    def test_private_failure_blocks_continuation(self):self.assertFalse(self.job('private')[0]['passed'])
    def test_final_lineage_guard_failure_blocks_continuation(self):self.assertFalse(self.job('guard')[0]['passed'])
    def test_incomplete_usage_cannot_be_a_passing_continuation(self):self.assertFalse(self.job('usage')[0]['passed'])
    def integration_fixture(self):
        work=self.root/'integration';work.mkdir();parent=self.Controller
        class Controller(parent):
            def syntax(self,label,gate):
                r=super().syntax(label,gate);d=self.work/label;d.mkdir();(d/'syntax.json').write_text(json.dumps(r));return r
            def verify_mobile(self,label,gate,private=False):
                r=super().verify_mobile(label,gate,private);d=self.work/label;d.mkdir();(d/'host-verification.json').write_text(json.dumps(r));return r
        with patch.object(lab.previous,'Benchmark',Controller),patch.object(lab.previous,'bind_audit',return_value=(self.initial,{})),patch.object(lab.old.acquisition,'guard'):
            r=lab.previous.evaluate(self.root,work)
        self.assertTrue(r['passed']);return work,r,(work/'manifest.json').read_bytes()
    def test_compiler_integration_sources_native_history_packets_and_raw_reports_are_bound(self):
        work,r,raw=self.integration_fixture();reader=lab.old.reuse.read_artifact
        def read(root,name):return raw if name==lab.PATH else reader(work if root==(self.root/lab.PATH).parent else root,name)
        with patch.object(lab,'SHA',lab.old.sha(raw)),patch.object(lab,'PROFILE_SHA',r['profile_sha256']),patch.object(lab.previous,'bind_audit',return_value=(self.initial,{})),patch.object(lab.old.reuse,'read_artifact',side_effect=read):
            source,binding=lab.bind_compiler(self.root);self.assertEqual(source,self.initial);self.assertFalse(binding['original_trial_passed'])
            (work/'compiler-1/syntax.json').write_text('{}')
            with self.assertRaises(ValueError):lab.bind_compiler(self.root)
    def test_bad_receipt_hash_blocks_before_nested_source_reads(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.previous,'bind_audit') as prior:
            with self.assertRaises(ValueError):lab.bind_compiler(self.root)
            prior.assert_not_called()
    def test_fixture_model_cleanup_and_strict_bool_flags_cannot_be_relabelled(self):
        work,r,raw=self.integration_fixture();reader=lab.old.reuse.read_artifact;box=[raw]
        def read(root,name):return box[0] if name==lab.PATH else reader(work if root==(self.root/lab.PATH).parent else root,name)
        with patch.object(lab,'PROFILE_SHA',r['profile_sha256']),patch.object(lab.previous,'bind_audit',return_value=(self.initial,{})),patch.object(lab.old.reuse,'read_artifact',side_effect=read):
            for key,value in (('passed',1),('models_evaluated',True),('owned_containers_cleaned',False),('generated_repair',True)):
                box[0]=json.dumps({**r,key:value}).encode()
                with patch.object(lab,'SHA',lab.old.sha(box[0])):
                    with self.assertRaises(ValueError):lab.bind_compiler(self.root)
    def test_native_submission_source_mismatch_is_rejected(self):
        work,r,raw=self.integration_fixture();p=work/'controlled-one-fix-history.json';h=json.loads(p.read_text());next(x for x in h if x['tool']=='submit_candidate')['args']['files'][lab.task.HELPER]='forged';p.write_text(json.dumps(h));r['files']['controlled-one-fix-history.json']=lab.old.sha(p.read_bytes());raw=json.dumps(r).encode();reader=lab.old.reuse.read_artifact
        def read(root,name):return raw if name==lab.PATH else reader(work if root==(self.root/lab.PATH).parent else root,name)
        with patch.object(lab,'SHA',lab.old.sha(raw)),patch.object(lab,'PROFILE_SHA',r['profile_sha256']),patch.object(lab.previous,'bind_audit',return_value=(self.initial,{})),patch.object(lab.old.reuse,'read_artifact',side_effect=read):
            with self.assertRaises(ValueError):lab.bind_compiler(self.root)
    def test_new_marker_preserves_all_prior_spent_budget(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        prior=self.root/'coder-tools/coder-101-once';prior.write_text('preserved')
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_compiler',return_value=(self.initial,{})),patch.object(lab.old.compatibility,'read_acquisition'),patch.object(lab.old.compatibility,'verify_images'),patch.object(lab,'evaluate',return_value={'passed':True}) as run:
            with patch('sys.argv',['continuation','--base',str(self.root)]):
                lab.main()
                with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(prior.read_text(),'preserved')

if __name__=='__main__':unittest.main()
