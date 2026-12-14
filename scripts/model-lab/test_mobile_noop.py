import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import qualify_mobile_noop as lab
import test_mobile_observed as fixture
from mobile_noop_episode import NoopEpisode,packet,completion
from mobile_observed_episode import ObservedEpisode
from mobile_bundle_episode import terminal_receipt,independent
from mobile_bundle_request import packet as old_packet
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME

class MobileNoopTests(unittest.TestCase):
    def setUp(self):
        f=fixture.MobileObservedTests();f.setUp();self.addCleanup(f.doCleanups)
        self.root=f.root;self.initial=f.initial;self.controller=f.controller;self.tool=f.tool;self.Controller=f.Controller
    def episode(self):return NoopEpisode(self.controller,self.tool,'agent',self.initial)
    def prepare(self,e):e.dispatch(READ,{'snapshot_id':e.sid});e.dispatch(NAME,{'snapshot_id':e.sid})
    def submit(self,e,files=None,parent=None):return e.dispatch(SUBMIT,{'parent_snapshot_id':parent or e.sid,'files':files if files is not None else dict(e.files)})
    def test_identical_bundle_returns_bound_feedback_without_any_work_or_candidate(self):
        e=self.episode();self.prepare(e);state=(e.sid,e.gate,dict(e.files),copy.deepcopy(e.last),lab.previous.counts(self.tool,self.controller),set(self.tool.registered))
        r=self.submit(e);self.assertEqual(r['result']['code'],'unchanged_source');self.assertFalse(r['result']['candidate_applied']);self.assertEqual(e.edits,0);self.assertEqual(e.submission_attempts,1)
        self.assertEqual((e.sid,e.gate,e.files,e.last,lab.previous.counts(self.tool,self.controller),set(self.tool.registered)),state)
        self.assertEqual(r['result']['source_sha256'],lab.file_hashes(self.initial));self.assertEqual(r['allowed_next'],[SUBMIT])
    def test_second_identical_submission_ends_without_private_or_extra_request(self):
        e=self.episode();self.prepare(e);self.submit(e);self.submit(e);self.assertEqual(e.available(),[])
        stop=completion(e);self.assertEqual(stop['status'],'blocked_unchanged_submission');self.assertFalse(stop['independent_allowed']);self.assertEqual(stop['submissions'],0)
        with self.assertRaises(ValueError):packet(e)
        with self.assertRaises(ValueError):self.submit(e,lab.task.reference())
        self.assertEqual(self.controller.counts['independent'],0);self.assertEqual(self.tool.executions,1)
    def test_one_noop_then_changed_candidate_requires_fresh_tests_before_independent(self):
        e=self.episode();self.prepare(e);self.submit(e);r=self.submit(e,lab.task.reference())
        self.assertEqual(r['submissions_remaining'],0);self.assertEqual(e.edits,1);self.assertEqual(e.submission_attempts,2);self.assertEqual(e.available(),[NAME]);self.assertIsNone(completion(e))
        e.dispatch(NAME,{'snapshot_id':e.sid});receipt=completion(e);self.assertTrue(receipt['development_passed'])
        final,_=independent(self.controller,e,receipt,'private');self.assertTrue(final['independent_passed'])
    def test_changed_failed_candidate_then_noop_exhausts_instead_of_granting_extra_repair(self):
        e=self.episode();self.prepare(e);self.submit(e,lab.task.mutations()['unknown-flag']);e.dispatch(NAME,{'snapshot_id':e.sid});self.submit(e)
        self.assertEqual(e.submission_attempts,2);self.assertEqual(e.edits,1);self.assertFalse(completion(e)['development_passed']);self.assertEqual(e.available(),[])
    def test_two_changed_candidates_keep_existing_repair_semantics(self):
        e=self.episode();self.prepare(e);self.submit(e,lab.task.mutations()['unknown-flag']);e.dispatch(NAME,{'snapshot_id':e.sid});self.submit(e,lab.task.reference());e.dispatch(NAME,{'snapshot_id':e.sid})
        self.assertTrue(completion(e)['development_passed']);self.assertEqual(e.edits,2);self.assertEqual(e.submission_attempts,2);self.assertEqual(e.unchanged_rejections,[])
    def test_stale_parent_partial_extra_oversized_and_controls_fail_closed(self):
        e=self.episode();self.prepare(e)
        cases=[{'parent_snapshot_id':'0'*64,'files':self.initial},{'parent_snapshot_id':e.sid,'files':{lab.task.ENTRY:self.initial[lab.task.ENTRY]}},
               {'parent_snapshot_id':e.sid,'files':{**self.initial,'outside':'x'}},{'parent_snapshot_id':e.sid,'files':{**self.initial,lab.task.HELPER:'x'*6001}},
               {'parent_snapshot_id':e.sid,'files':{**self.initial,lab.task.HELPER:'\0'}},{'parent_snapshot_id':e.sid,'files':self.initial,'extra':True}]
        for args in cases:
            with self.assertRaises(ValueError):e.dispatch(SUBMIT,args)
        self.assertEqual(e.submission_attempts,0);self.assertEqual(e.edits,0);self.assertEqual(e.unchanged_rejections,[])
    def test_cannot_submit_before_read_and_tests(self):
        e=self.episode()
        with self.assertRaises(ValueError):self.submit(e)
        self.assertEqual(e.submission_attempts,0)
    def test_revocation_blocks_noop_feedback_and_extra_work(self):
        e=self.episode();self.prepare(e);p=json.loads(e.gate.policy_file.read_text());p['active']=False;e.gate.policy_file.write_text(json.dumps(p))
        with self.assertRaises(ValueError):self.submit(e)
        self.assertEqual(e.submission_attempts,0);self.assertEqual(e.unchanged_rejections,[])
    def test_current_source_tampering_blocks_feedback(self):
        e=self.episode();self.prepare(e);(e.gate.root/lab.task.HELPER).write_text('changed')
        with self.assertRaises(ValueError):self.submit(e)
        self.assertEqual(e.submission_attempts,0)
    def test_packet_feedback_is_defensive_current_only_and_has_no_private_cases(self):
        e=self.episode();self.prepare(e);r=self.submit(e);r['result']['code']='forged';p,s=packet(e)
        self.assertEqual(s['last_submission_feedback']['code'],'unchanged_source');self.assertEqual(s['submission_attempts_remaining'],1)
        for g in lab.task.PRIVATE_GROUPS:self.assertNotIn(g,json.dumps(p))
        self.submit(e,lab.task.reference());_,s=packet(e);self.assertIsNone(s['last_submission_feedback']);self.assertIsNone(s['current_public_test']);self.assertEqual(s['submission_attempts_remaining'],0)
    def test_earlier_adapter_still_rejects_noop_without_recovery(self):
        e=ObservedEpisode(self.controller,self.tool,'old-agent',self.initial);self.prepare(e)
        with self.assertRaises(ValueError):e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'files':self.initial})
        self.assertEqual(e.edits,0)
    def test_new_controls_prove_recovery_and_two_exhaustion_paths_with_real_node(self):
        r=lab.controls(self.controller,self.tool,self.root,self.initial);self.assertTrue(r['passed'])
        self.assertEqual(lab.previous.counts(self.tool,self.controller),{'snapshots':5,'parses':5,'behavioral':5,'independent':1,'modules_parsed':10,'observation_runs':5,'observation_calls':20})
        self.assertEqual(sum(c['turns'] for c in r['cases'].values()),11);self.assertEqual(sum(c['native_calls'] for c in r['cases'].values()),14)
        self.assertEqual(sum(c['unchanged_rejections'] for c in r['cases'].values()),4)
    def job(self,kind='pass'):
        work=self.root/'job';work.mkdir();parent=self.Controller
        class Controller(parent):
            def close(self):
                super().close()
                if kind=='cleanup':raise ValueError('DO_NOT_COPY')
        with patch.object(lab,'Benchmark',Controller),patch.object(lab,'bind_failed',side_effect=ValueError('changed') if kind=='guard' else None,return_value=(self.initial,{})),patch.object(lab.old.acquisition,'guard'):
            r=lab.evaluate(self.root,work)
        self.assertNotIn('DO_NOT_COPY',json.dumps(r));return r
    def test_offline_evaluator_never_starts_model_and_preserves_nonqualification(self):
        with patch.object(lab.previous,'ready_engine',side_effect=AssertionError('No engine permitted')),patch.object(lab.previous,'run_model',side_effect=AssertionError('No inference permitted')):
            r=self.job();self.assertTrue(r['passed'],r.get('error_type'))
        for k in ('models_evaluated','model_qualified','candidate_qualified','production_services_changed','repository_files_edited','historical_attempt_changed','generated_repair'):self.assertFalse(r[k])
        self.assertEqual(r['model_requests_started'],0)
    def test_cleanup_failure_blocks_offline_pass(self):self.assertFalse(self.job('cleanup')['passed'])
    def test_binding_failure_blocks_offline_pass(self):self.assertFalse(self.job('guard')['passed'])
    def receipt_fixture(self):
        root=self.root/'failed';root.mkdir();e=ObservedEpisode(self.controller,self.tool,'saved-agent',self.initial);artifacts={}
        def write(name,value):
            raw=value if isinstance(value,bytes) else json.dumps(value).encode();artifacts[name]=raw
        for p,s in self.initial.items():write('actual-agent-initial/source/'+p,s.encode())
        for turn,name in ((1,READ),(2,NAME),(3,SUBMIT)):
            request,state=old_packet(e);args={'snapshot_id':e.sid} if turn<3 else {'parent_snapshot_id':e.sid,'files':self.initial}
            choice=lab.previous.native(name,args,'turn-'+str(turn));response={'choices':[choice],'usage':{'prompt_tokens':1000,'completion_tokens':100}}
            write(f'turn-{turn}/request.json',request);write(f'turn-{turn}/request-state.json',state);write(f'turn-{turn}/response.json',response);write(f'turn-{turn}/verified-usage.json',{'prompt_tokens':1000,'completion_tokens':100,'total_tokens':1100})
            if turn<3:e.dispatch(name,args)
        write('continuation.patch',b'')
        for name,raw in artifacts.items():p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
        frozen=lab.previous.snapshot();profile=lab.old.sha(json.dumps({'files':frozen,'qualified_causal':{}},sort_keys=True).encode())
        r={'stage':'observed-mobile-continuation-106','passed':False,'integration_controls_passed':True,'episode_completed':False,'development_passed':False,'independent_acceptance_passed':False,'models_evaluated':True,'model_requests_started':3,'model_responses_with_usage':3,'submissions_started':0,'repairs_used':0,'owned_containers_cleaned':True,'status':'blocked','error_type':'ValueError','model_qualified':False,'candidate_qualified':False,'automatic_coding_enabled':False,'production_services_changed':False,'worker_connected':False,'repository_files_edited':False,'real_native_files_modified':False,'historical_attempt_changed':False,
           'source_sha256':frozen,'qualified_causal_binding':{},'profile_sha256':profile,'failure':{'phase':'validate_submission','turn':3,'submission':1,'code':'phase_failed'},'actual_model_execution_counts':{'snapshots':1,'parses':1,'behavioral':1,'independent':0,'modules_parsed':2,'observation_runs':1,'observation_calls':4},'submissions':[],'development_reports':[],'final_source_sha256':lab.file_hashes(self.initial),'final_bundle_sha256':lab.bundle_hash(self.initial),'final_snapshot_id':e.sid,'files':{n:lab.old.sha(v) for n,v in artifacts.items()}}
        return root,r
    def bound(self,root,r):
        raw=json.dumps(r).encode();reader=lab.old.reuse.read_artifact
        def read(base,name):return raw if name==lab.PATH else reader(root if base==(self.root/lab.PATH).parent else base,name)
        with patch.object(lab,'SHA',lab.old.sha(raw)),patch.object(lab.previous,'bind_causal',return_value=(self.initial,{})),patch.object(lab.old.reuse,'read_artifact',side_effect=read):return lab.bind_failed(self.root)
    def test_exact_saved_noop_response_request_usage_source_and_profile_bind(self):
        root,r=self.receipt_fixture();files,binding=self.bound(root,r);self.assertEqual(files,self.initial);self.assertEqual(binding['diagnosis'],'unchanged_source');self.assertFalse(binding['saved_submission_applied'])
        (root/'turn-3/response.json').write_text('{}')
        with self.assertRaises(ValueError):self.bound(root,r)
    def test_changed_payload_cannot_be_relabelled_as_saved_noop(self):
        root,r=self.receipt_fixture();p=root/'turn-3/response.json';response=json.loads(p.read_text());args=json.loads(response['choices'][0]['message']['tool_calls'][0]['function']['arguments']);args['files'][lab.task.HELPER]+='\n//changed';response['choices'][0]['message']['tool_calls'][0]['function']['arguments']=json.dumps(args);p.write_text(json.dumps(response));r['files']['turn-3/response.json']=lab.old.sha(p.read_bytes())
        with self.assertRaises(ValueError):self.bound(root,r)
    def test_changed_parent_or_fake_usage_cannot_pass_digest_only(self):
        root,r=self.receipt_fixture();p=root/'turn-3/verified-usage.json';p.write_text('{}');r['files']['turn-3/verified-usage.json']=lab.old.sha(p.read_bytes())
        with self.assertRaises(ValueError):self.bound(root,r)
    def test_receipt_strict_booleans_and_historical_grade_are_preserved(self):
        root,r=self.receipt_fixture()
        for k,v in (('integration_controls_passed',1),('passed',True),('owned_containers_cleaned',False),('historical_attempt_changed',True)):
            with self.assertRaises(ValueError):self.bound(root,{**r,k:v})
    def test_wrong_receipt_hash_stops_before_lineage_reads(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.previous,'bind_causal') as prior:
            with self.assertRaises(ValueError):lab.bind_failed(self.root)
            prior.assert_not_called()
    def test_new_one_shot_marker_does_not_reset_previous_marker(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        prior=self.root/'coder-tools/coder-106-once';prior.write_text('preserved')
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_failed',return_value=(self.initial,{})),patch.object(lab.old.compatibility,'verify_images'),patch.object(lab,'evaluate',return_value={'passed':True}) as run,patch('sys.argv',['noop','--base',str(self.root)]):
            lab.main()
            with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(prior.read_text(),'preserved')

if __name__=='__main__':unittest.main()
