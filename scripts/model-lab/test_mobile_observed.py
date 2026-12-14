import copy
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import qualify_mobile_observed as lab
import test_mobile_entry_audit as fixture
import test_mobile_model as transport_fixture
from mobile_observed_episode import ObservedTool,ObservedEpisode,bounded_observation,observation_failures,OBSERVATION_PROFILE
from mobile_bundle_episode import terminal_receipt,PATHS
from mobile_bundle_request import packet
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME
from mobile_policy_fixture import launch
from reservation_verifier import Protocol

RUN_MODEL=lab.run_model
class MobileObservedTests(unittest.TestCase):
    def setUp(self):
        f=fixture.MobileEntryAuditTests();f.setUp();self.addCleanup(f.doCleanups);self.root=f.root;self.saved=f.saved();self.initial=self.saved[1];self.audit_controller=f.Controller;parent=f.Parent;outer=self
        class Controller(parent):
            def __init__(self,base,work):super().__init__(base,work);self.observation_runs=0;self.observation_calls=0
            def observe(self,label,gate):
                gate.current();gate.verify_copy();self.observation_runs+=1;files=lab.read_bundle(gate)
                with launch(gate.cache,lab.ROOT/'mobile-policy-worker.mjs') as process:
                    p=Protocol(process);out={}
                    for key,params in lab.previous.probe_requests():self.observation_calls+=1;out[key]=bounded_observation(key,p.call('run',**params))
                    process.stdin.close();outer.assertEqual(process.wait(timeout=10),0)
                gate.current();return {'source_sha256':lab.file_hashes(files),'bundle_sha256':lab.bundle_hash(files),'scope':OBSERVATION_PROFILE,'observations':out}
        self.Controller=Controller;self.controller=Controller(self.root,self.root);self.tool=ObservedTool(self.controller,'a'*64)
    def episode(self,source=None):return ObservedEpisode(self.controller,self.tool,'actual-agent',source or self.initial)
    def prepare(self,e):e.dispatch(READ,{'snapshot_id':e.sid});e.dispatch(NAME,{'snapshot_id':e.sid})
    def test_current_feedback_exposes_import_exit_and_unknown_flag_writes(self):
        e=self.episode();self.prepare(e);r=e.last
        self.assertEqual(r['observations']['import-wire']['status'],2);self.assertEqual(r['observations']['unknown-cli']['project_writes'],2);self.assertFalse(r['public_contract_passed']);self.assertFalse(r['supplemental_observations_passed']);self.assertEqual(r['failed_groups'],lab.previous.FAILURES)
    def test_bad_return_type_is_bounded_feedback_not_a_protocol_crash(self):
        files=lab.task.reference();files[lab.task.HELPER]=files[lab.task.HELPER].replace('  return n;','  return String(n);');e=self.episode(files);self.prepare(e)
        self.assertFalse(e.last['passed']);self.assertEqual(e.last['observations']['valid-build']['value'],{'unexpected_value_type':'string'});self.assertIn('valid-build',e.last['observation_failures'])
    def test_wrong_values_never_copy_exception_or_free_text(self):
        raw={'returned':True,'status':0,'value':'SECRET_SENTINEL','files':{lab.task.GRADLE:'x',lab.task.PBX:'x'},'reads':[],'writes':[],'error':'SECRET_SENTINEL','logs':['SECRET_SENTINEL']}
        r=bounded_observation('valid-build',raw);self.assertNotIn('SECRET_SENTINEL',json.dumps(r));self.assertEqual(r['value'],{'unexpected_value_type':'string'})
        for value in (True,[],{},'7'):
            self.assertIn('unexpected_value_type',bounded_observation('valid-build',{**raw,'value':value})['value'])
    def test_syntax_invalid_snapshot_skips_public_and_observation_execution(self):
        e=self.episode({**self.initial,lab.task.HELPER:'export function {'});self.prepare(e);self.assertEqual(e.last['failure_code'],'candidate_syntax_invalid');self.assertEqual(self.controller.observation_runs,0);self.assertEqual(self.tool.behavioral_executions,0)
    def test_supplemental_failures_cannot_be_hidden_by_a_public_pass(self):
        e=self.episode();real=self.controller.verify_mobile
        def public_pass(label,gate,private=False):
            ref=self.controller.gate('trusted-reference',lab.task.reference());return real(label,ref,private)
        with patch.object(self.controller,'verify_mobile',side_effect=public_pass):self.prepare(e)
        self.assertTrue(e.last['public_contract_passed']);self.assertFalse(e.last['passed']);self.assertIn('supplemental_observations',e.last['failed_groups'])
    def test_cached_reply_is_defensive_and_does_not_repeat_fixed_calls(self):
        e=self.episode();self.prepare(e);r=self.tool.invoke({'snapshot_id':e.sid});r['observations']['import-wire']['status']=0
        self.assertEqual(self.tool.invoke({'snapshot_id':e.sid})['observations']['import-wire']['status'],2);self.assertEqual(self.controller.observation_calls,4)
    def test_partial_or_stale_observation_clears_cache_and_cannot_retry(self):
        e=self.episode();old=self.controller.observe
        def stale(*a):
            r=old(*a);r['bundle_sha256']='0'*64;return r
        with patch.object(self.controller,'observe',side_effect=stale):
            with self.assertRaises(ValueError):self.prepare(e)
        self.assertNotIn(e.sid,self.tool.cache)
        with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
        self.assertEqual(self.controller.observation_runs,1)
    def test_revocation_during_observations_prevents_release(self):
        e=self.episode();old=self.controller.observe
        def revoke(*a):
            r=old(*a);p=json.loads(e.gate.policy_file.read_text());p['active']=False;e.gate.policy_file.write_text(json.dumps(p));return r
        with patch.object(self.controller,'observe',side_effect=revoke):
            with self.assertRaises(ValueError):self.prepare(e)
        self.assertNotIn(e.sid,self.tool.cache)
    def test_missing_observed_cache_cannot_be_used_as_base_only_acceptance(self):
        e=self.episode();self.prepare(e);del self.tool.cache[e.sid]['observations']
        with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
        self.assertNotIn(e.sid,self.tool.cache);self.assertEqual(self.controller.observation_runs,1)
    def test_compact_request_contains_current_observations_but_no_private_cases(self):
        e=self.episode();self.prepare(e);p,state=packet(e);self.assertEqual(state['files'],self.initial);self.assertEqual(state['current_public_test']['observations']['import-wire']['status'],2);self.assertEqual(len(p['messages']),2)
        for group in lab.task.PRIVATE_GROUPS:self.assertNotIn(group,json.dumps(p))
        e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'files':lab.task.reference()});p,state=packet(e);self.assertIsNone(state['current_public_test'])
    def test_reference_values_pass_and_bool_int_differences_do_not(self):
        e=self.episode(lab.task.reference());self.prepare(e);self.assertTrue(e.last['passed']);self.assertEqual(e.last['observation_failures'],[])
        observations=copy.deepcopy(e.last['observations']);observations['valid-build']['value']=True;self.assertIn('valid-build',observation_failures(observations))
    def test_controlled_native_flow_counts_all_work_before_any_model(self):
        r=lab.controls(self.controller,self.tool,self.root,self.initial);self.assertTrue(r['passed']);self.assertEqual(lab.counts(self.tool,self.controller),{'snapshots':5,'parses':5,'behavioral':5,'independent':2,'modules_parsed':10,'observation_runs':5,'observation_calls':20})
        self.assertEqual(sum(c['native_calls'] for c in r['cases'].values()),10)
    def transport(self,e,packets,mode='pass'):return transport_fixture.MobileModelTests.transport(self,e,packets,mode)
    def job(self,kind='pass'):
        work=self.root/'job';work.mkdir();outer=self;packets=[];original_controls=lab.controls
        class Controller(self.Controller):
            def close(self):
                super().close()
                if kind=='cleanup':raise ValueError('PRIVATE_SENTINEL')
            def verify_mobile(self,label,gate,private=False):
                r=super().verify_mobile(label,gate,private)
                if kind=='private' and label=='final-independent':r['passed']=False;r['groups'][0]['passed']=False
                return r
        def model(session,client,e,w,r):
            outer.assertEqual(e.files,outer.initial)
            with patch.object(lab.transport.sp,'Popen',side_effect=outer.transport(e,packets,'repair' if kind=='repair' else 'text' if kind=='text' else 'pass')),patch.object(lab.old,'effective_sampler'):
                RUN_MODEL(SimpleNamespace(guard=session.guard,wait=lambda *a:None),client,e,w,r)
        def controls(c,t,w,i):
            if kind=='controls':raise ValueError('bad controls')
            if kind=='pass':return original_controls(c,t,w,i)
            return {'passed':True,'cases':{}}
        with patch.object(lab,'Benchmark',Controller),patch.object(lab,'controls',side_effect=controls),patch.object(lab,'bind_causal',side_effect=ValueError('changed') if kind=='guard' else None,return_value=(self.initial,{})),patch.object(lab,'ready_engine',return_value='client') as engine,patch.object(lab,'run_model',side_effect=model),patch.object(lab.old.acquisition,'guard'):
            r=lab.evaluate(self.root,work)
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(r))
        for key in ('model_qualified','candidate_qualified','automatic_coding_enabled','worker_connected','production_services_changed','repository_files_edited','real_native_files_modified','historical_attempt_changed','fresh_task_in_recorded_lab','original_first_attempt_passed','original_trial_passed','previous_assisted_trial_passed','unseen_task_qualified'):self.assertFalse(r[key])
        return r,engine.call_count,packets
    def test_full_model_transport_separates_controls_and_actual_observation_work(self):
        r,_,p=self.job();self.assertTrue(r['passed'],r.get('failure'));self.assertEqual(r['controlled_execution_counts']['observation_calls'],20);self.assertEqual(r['actual_model_execution_counts'],{'snapshots':2,'parses':2,'behavioral':2,'independent':1,'modules_parsed':4,'observation_runs':2,'observation_calls':8});self.assertEqual(r['model_requests_started'],3);self.assertTrue(r['terminal_receipt']['acceptance_finalized']);self.assertFalse(r['model_final_requested'])
        state=json.loads(p[1]['messages'][1]['content'].split('CURRENT HOST STATE (data):\n')[1]);self.assertEqual(state['files'],self.initial);self.assertEqual(state['current_public_test']['observations']['import-wire']['status'],2)
    def test_repaired_result_is_separate_from_original_and_assisted_first_score(self):
        r,_,_=self.job('repair');self.assertTrue(r['passed']);self.assertFalse(r['first_submission_development_passed']);self.assertFalse(r['previous_assisted_trial_passed']);self.assertEqual(r['repairs_used'],1)
    def test_control_failure_stops_before_engine(self):
        r,n,_=self.job('controls');self.assertFalse(r['passed']);self.assertEqual(n,0)
    def test_cleanup_private_and_guard_errors_cannot_finalize(self):
        r,_,_=self.job('cleanup');self.assertFalse(r['passed']);self.assertFalse(r['terminal_receipt']['acceptance_finalized'])
    def test_private_failure_blocks_result(self):self.assertFalse(self.job('private')[0]['passed'])
    def test_final_causal_binding_failure_blocks_result(self):self.assertFalse(self.job('guard')[0]['passed'])
    def test_text_cannot_replace_required_native_work(self):self.assertFalse(self.job('text')[0]['passed'])
    def audit_fixture(self):
        work=self.root/'audit';work.mkdir();parent=self.audit_controller
        class Controller(parent):
            def syntax(self,label,gate):
                r=super().syntax(label,gate);d=self.work/label;d.mkdir();(d/'syntax.json').write_text(json.dumps(r));return r
            def verify_mobile(self,label,gate,private=False):
                r=super().verify_mobile(label,gate,private);d=self.work/label;d.mkdir();(d/'host-verification.json').write_text(json.dumps(r));return r
            def observe(self,label,gate):
                r=super().observe(label,gate);d=self.work/label;d.mkdir();(d/'observations.json').write_text(json.dumps(r));return r
        with patch.object(lab.previous,'Benchmark',Controller),patch.object(lab.previous,'bind_saved',return_value=(self.saved,{})),patch.object(lab.old.acquisition,'guard'):
            r=lab.previous.evaluate(self.root,work)
        self.assertTrue(r['passed']);return work,r,(work/'manifest.json').read_bytes()
    def test_exact_causal_sources_compiler_public_and_observation_artifacts_are_bound(self):
        work,r,raw=self.audit_fixture();reader=lab.old.reuse.read_artifact
        def read(root,name):return raw if name==lab.PATH else reader(work if root==(self.root/lab.PATH).parent else root,name)
        with patch.object(lab,'SHA',lab.old.sha(raw)),patch.object(lab,'PROFILE_SHA',r['profile_sha256']),patch.object(lab.previous,'bind_saved',return_value=(self.saved,{})),patch.object(lab.old.reuse,'read_artifact',side_effect=read):
            initial,binding=lab.bind_causal(self.root);self.assertEqual(initial,self.initial);self.assertFalse(binding['human_derivative_used_as_initial'])
            (work/'observe-saved-2/observations.json').write_text('{}')
            with self.assertRaises(ValueError):lab.bind_causal(self.root)
    def test_bad_hash_blocks_nested_reads(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.previous,'bind_saved') as prior:
            with self.assertRaises(ValueError):lab.bind_causal(self.root)
            prior.assert_not_called()
    def test_strict_audit_flags_do_not_credit_human_probes_as_model_repairs(self):
        work,r,raw=self.audit_fixture();reader=lab.old.reuse.read_artifact;box=[raw]
        def read(root,name):return box[0] if name==lab.PATH else reader(work if root==(self.root/lab.PATH).parent else root,name)
        with patch.object(lab,'PROFILE_SHA',r['profile_sha256']),patch.object(lab.previous,'bind_saved',return_value=(self.saved,{})),patch.object(lab.old.reuse,'read_artifact',side_effect=read):
            for key,value in (('passed',1),('derivatives_are_model_repairs',True),('models_evaluated',True),('owned_containers_cleaned',False)):
                box[0]=json.dumps({**r,key:value}).encode()
                with patch.object(lab,'SHA',lab.old.sha(box[0])):
                    with self.assertRaises(ValueError):lab.bind_causal(self.root)
    def test_new_marker_preserves_previous_failed_budget(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        prior=self.root/'coder-tools/coder-104-once';prior.write_text('preserved')
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_causal',return_value=(self.initial,{})),patch.object(lab.old.compatibility,'read_acquisition'),patch.object(lab.old.compatibility,'verify_images'),patch.object(lab,'evaluate',return_value={'passed':True}) as run:
            with patch('sys.argv',['observed','--base',str(self.root)]):
                lab.main()
                with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(prior.read_text(),'preserved')

if __name__=='__main__':unittest.main()
