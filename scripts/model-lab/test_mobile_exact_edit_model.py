import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import qualify_mobile_exact_edit_model as lab
import test_mobile_exact_edits as fixture
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME

RUN_MODEL=lab.run_model
SENTINEL='\n// ACTUAL_INITIAL_SENTINEL\n'
class MobileExactEditModelTests(unittest.TestCase):
    def setUp(self):
        f=fixture.MobileExactEditTests();f.setUp();self.addCleanup(f.doCleanups)
        self.root=f.root;self.Controller=f.Controller;self.initial=lab.previous.fixture_source();self.initial[lab.task.ENTRY]+=SENTINEL
    def corrections(self):return lab.previous.fixture_edits()+[{'path':lab.task.ENTRY,'old':SENTINEL,'new':''}]
    def identity(self,e):
        bad=lab.previous.causal.BAD_GUARD;good=lab.previous.causal.GOOD_GUARD
        text=bad if bad in e.files[lab.task.ENTRY] else good
        return [{'path':lab.task.ENTRY,'old':text,'new':text}]
    def job(self,kind='pass',full_controls=False):
        work=self.root/'job';work.mkdir();outer=self;packets=[];real=lab.sp.Popen;parent=self.Controller
        class Controller(parent):
            def close(self):
                super().close()
                if kind=='cleanup':raise ValueError('PRIVATE_SENTINEL')
            def verify_mobile(self,label,gate,private=False):
                r=super().verify_mobile(label,gate,private)
                if kind=='private' and label=='final-independent':r['passed']=False;r['groups'][0]['passed']=False
                return r
        def model(session,client,e,w,r):
            outer.assertEqual(e.files,outer.initial);outer.assertNotEqual(e.files,lab.previous.fixture_source())
            def popen(args,**kw):
                if args[:3]!=['docker','exec','-i']:return real(args,**kw)
                request=json.load(kw['stdin']);packets.append(request);allowed=e.available()
                if READ in allowed:name=READ;arguments={'snapshot_id':e.sid}
                elif NAME in allowed:name=NAME;arguments={'snapshot_id':e.sid}
                else:
                    name=SUBMIT
                    if kind in ('noop-exhaust','text','length','usage','bad-parent'):edits=outer.identity(e)
                    elif kind=='noop-recover':edits=outer.identity(e) if e.submission_attempts==0 else outer.corrections()
                    elif kind=='changed-noop':edits=[lab.previous.fixture_edits()[0]] if e.submission_attempts==0 else outer.identity(e)
                    elif kind=='repair':edits=[lab.previous.fixture_edits()[0]] if e.submission_attempts==0 else [lab.previous.fixture_edits()[1],outer.corrections()[-1]]
                    elif kind=='missing-match':edits=[{'path':lab.task.ENTRY,'old':'NOT_IN_SOURCE','new':'x'}]
                    elif kind=='bad-second':edits=[lab.previous.fixture_edits()[0],{'path':lab.task.HELPER,'old':'NOT_IN_SOURCE','new':'x'}]
                    else:edits=outer.corrections()
                    arguments={'parent_snapshot_id':'0'*64 if kind=='bad-parent' else e.sid,'edits':edits}
                choice=lab.previous.observed.native(name,arguments,'turn-'+str(len(packets)))
                if kind=='text':choice={'finish_reason':'stop','message':{'role':'assistant','content':'done'}}
                if kind=='length' and name==SUBMIT:
                    choice['finish_reason']='length';choice['message']['tool_calls'][0]['function']['arguments']='{"edits":['
                if kind=='json' and name==SUBMIT:choice['message']['tool_calls'][0]['function']['arguments']='{"edits":['
                response={'choices':[choice],'usage':{'prompt_tokens':8192 if kind=='usage' else 1000,'completion_tokens':100}}
                kw['stdout'].write(json.dumps(response).encode());kw['stdout'].flush();return SimpleNamespace(poll=lambda:0)
            with patch.object(lab.sp,'Popen',side_effect=popen),patch.object(lab.old,'effective_sampler'):
                RUN_MODEL(SimpleNamespace(guard=session.guard,wait=lambda *a:None),client,e,w,r)
        def bind(base):
            if kind=='guard' and (work/'host-terminal.json').exists():raise ValueError('changed lineage')
            return self.initial,{}
        controls=lab.controls if full_controls else lambda *a: {'passed':True,'cases':{}}
        if kind=='controls':
            def controls(*a):raise ValueError('bad controls')
        with patch.object(lab,'Benchmark',Controller),patch.object(lab,'bind_controls',side_effect=bind),patch.object(lab,'controls',side_effect=controls),patch.object(lab,'ready_engine',return_value='client') as engine,patch.object(lab,'run_model',side_effect=model),patch.object(lab.old.acquisition,'guard'):
            r=lab.evaluate(self.root,work)
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(r))
        for k in ('model_qualified','candidate_qualified','automatic_coding_enabled','worker_connected','production_services_changed','repository_files_edited','real_native_files_modified','historical_attempt_changed','fresh_task_in_recorded_lab','original_first_attempt_passed','original_trial_passed','previous_assisted_trial_passed','unseen_task_qualified'):self.assertFalse(r[k])
        return r,engine.call_count,packets
    def test_actual_transport_uses_literal_edits_and_separates_controls_and_model_counts(self):
        r,_,packets=self.job(full_controls=True);self.assertTrue(r['passed'],r.get('failure'));self.assertEqual(r['controlled_execution_counts'],{'snapshots':5,'parses':5,'behavioral':5,'independent':2,'modules_parsed':10,'observation_runs':5,'observation_calls':20});self.assertEqual(r['actual_model_execution_counts'],{'snapshots':2,'parses':2,'behavioral':2,'independent':1,'modules_parsed':4,'observation_runs':2,'observation_calls':8});self.assertEqual(r['model_requests_started'],4);self.assertEqual(r['submission_attempts_used'],1);self.assertTrue(r['terminal_receipt']['acceptance_finalized']);self.assertFalse(r['model_final_requested'])
        schema=packets[2]['tools'][0]['function']['parameters'];self.assertEqual(set(schema['properties']),{'parent_snapshot_id','edits'})
        state=json.loads(packets[2]['messages'][1]['content'].split('CURRENT HOST STATE (data):\n')[1]);self.assertEqual(state['files'],self.initial)
        for p in packets:
            for group in lab.task.PRIVATE_GROUPS:self.assertNotIn(group,json.dumps(p))
        history=json.loads((self.root/'job/tool-history.json').read_text());args=history[2]['args'];self.assertIn('edits',args);self.assertNotIn('files',args)
    def test_noop_then_exact_change_uses_two_attempts_one_candidate_and_fresh_checks(self):
        r,_,p=self.job('noop-recover');self.assertTrue(r['passed']);self.assertEqual(r['submission_attempts_used'],2);self.assertEqual(r['submissions_started'],1);self.assertEqual(r['unchanged_rejections'],1);self.assertFalse(r['first_attempt_development_passed']);self.assertTrue(r['first_submission_development_passed']);self.assertEqual(r['model_requests_started'],5);self.assertEqual(r['actual_model_execution_counts']['snapshots'],2)
        state=json.loads(p[3]['messages'][1]['content'].split('CURRENT HOST STATE (data):\n')[1]);self.assertEqual(state['last_submission_feedback']['code'],'unchanged_source');self.assertEqual(state['submission_attempts_remaining'],1)
    def test_two_identity_edits_end_blocked_without_candidate_or_private_acceptance(self):
        r,_,_=self.job('noop-exhaust');self.assertFalse(r['passed']);self.assertTrue(r['episode_completed']);self.assertNotIn('error_type',r);self.assertTrue(r['noop_budget_exhausted']);self.assertEqual(r['submissions_started'],0);self.assertEqual(r['unchanged_rejections'],2);self.assertEqual(r['model_requests_started'],4);self.assertEqual(r['actual_model_execution_counts'],{'snapshots':1,'parses':1,'behavioral':1,'independent':0,'modules_parsed':2,'observation_runs':1,'observation_calls':4})
    def test_failed_exact_change_then_identity_edit_cannot_gain_third_attempt(self):
        r,_,_=self.job('changed-noop');self.assertFalse(r['passed']);self.assertTrue(r['episode_completed']);self.assertEqual(r['submission_attempts_used'],2);self.assertEqual(r['submissions_started'],1);self.assertEqual(r['actual_model_execution_counts']['independent'],0);self.assertNotIn('error_type',r)
    def test_guard_then_helper_exact_repair_keeps_first_failure_and_one_repair(self):
        r,_,_=self.job('repair');self.assertTrue(r['passed']);self.assertEqual(r['repairs_used'],1);self.assertEqual(r['unchanged_rejections'],0);self.assertFalse(r['first_submission_development_passed']);self.assertFalse(r['first_attempt_development_passed']);self.assertEqual(r['model_requests_started'],6)
    def test_controls_fail_before_engine_load(self):
        r,n,_=self.job('controls');self.assertFalse(r['passed']);self.assertEqual(n,0);self.assertEqual(r['model_requests_started'],0)
    def test_prose_cannot_replace_native_edit_call(self):self.assertFalse(self.job('text')[0]['passed'])
    def test_output_truncation_is_never_repaired_or_applied(self):
        r,_,_=self.job('length');self.assertFalse(r['passed']);self.assertEqual(r['submissions_started'],0);self.assertEqual(r['model_requests_started'],3);self.assertEqual(r['actual_model_execution_counts']['snapshots'],1)
    def test_malformed_json_is_never_completed_or_applied(self):
        r,_,_=self.job('json');self.assertFalse(r['passed']);self.assertEqual(r['submissions_started'],0);self.assertEqual(r['submission_attempts_used'],0)
    def test_context_overflow_blocks_before_dispatch(self):
        r,_,_=self.job('usage');self.assertFalse(r['passed']);self.assertEqual(r['submission_attempts_used'],0)
    def test_stale_parent_stays_fatal_without_noop_recovery(self):
        r,_,_=self.job('bad-parent');self.assertFalse(r['passed']);self.assertEqual(r['submission_attempts_used'],0);self.assertEqual(r['unchanged_rejections'],0)
    def test_missing_exact_match_does_not_publish_a_candidate(self):
        r,_,_=self.job('missing-match');self.assertFalse(r['passed']);self.assertEqual(r['submissions_started'],0)
    def test_invalid_second_edit_does_not_publish_first_edit(self):
        r,_,_=self.job('bad-second');self.assertFalse(r['passed']);self.assertEqual(r['submissions_started'],0);self.assertEqual(r['final_source_sha256'],lab.file_hashes(self.initial));self.assertEqual(r['actual_model_execution_counts']['snapshots'],1)
    def test_cleanup_error_cannot_finalize_acceptance(self):self.assertFalse(self.job('cleanup')[0]['passed'])
    def test_private_failure_cannot_finalize_acceptance(self):self.assertFalse(self.job('private')[0]['passed'])
    def test_final_lineage_failure_cannot_finalize_acceptance(self):self.assertFalse(self.job('guard')[0]['passed'])
    def control_fixture(self):
        work=self.root/'controls';work.mkdir();parent=self.Controller
        class Controller(parent):
            def syntax(self,label,gate):
                r=super().syntax(label,gate);d=self.work/label;d.mkdir();(d/'syntax.json').write_text(json.dumps(r));return r
            def verify_mobile(self,label,gate,private=False):
                r=super().verify_mobile(label,gate,private);d=self.work/label;d.mkdir();(d/'host-verification.json').write_text(json.dumps(r));return r
            def observe(self,label,gate):
                r=super().observe(label,gate);d=self.work/label;d.mkdir();(d/'observations.json').write_text(json.dumps(r));return r
        with patch.object(lab.previous,'Benchmark',Controller),patch.object(lab.previous,'bind_failed',return_value=(self.initial,{})),patch.object(lab.old.acquisition,'guard'):
            r=lab.previous.evaluate(self.root,work)
        self.assertTrue(r['passed']);return work,r
    def bound(self,work,r):
        raw=json.dumps(r).encode();reader=lab.old.reuse.read_artifact
        def read(base,name):return raw if name==lab.PATH else reader(work if base==(self.root/lab.PATH).parent else base,name)
        with patch.object(lab,'SHA',lab.old.sha(raw)),patch.object(lab,'PROFILE_SHA',r['profile_sha256']),patch.object(lab.previous,'bind_failed',return_value=(self.initial,{})),patch.object(lab.old.reuse,'read_artifact',side_effect=read):return lab.bind_controls(self.root)
    def test_raw_control_edits_tests_observations_private_and_profile_bind(self):
        work,r=self.control_fixture();initial,binding=self.bound(work,r);self.assertEqual(initial,self.initial);self.assertNotEqual(initial,lab.previous.fixture_source());self.assertFalse(binding['fixture_source_used_as_model_input'])
        (work/'compiler-3/syntax.json').write_text('{}')
        with self.assertRaises(ValueError):self.bound(work,r)
    def test_changed_literal_edit_cannot_be_hidden_by_claimed_terminal(self):
        work,r=self.control_fixture();p=work/'controlled-atomic.json';saved=json.loads(p.read_text());saved['history'][2]['args']['edits'][0]['new']='WRONG';p.write_text(json.dumps(saved));r['files'][p.name]=lab.old.sha(p.read_bytes())
        with self.assertRaises(ValueError):self.bound(work,r)
    def test_bad_flags_or_model_repair_credit_cannot_pass_binding(self):
        work,r=self.control_fixture()
        for k,v in (('passed',1),('models_evaluated',True),('generated_repair',True),('partial_output_applied',True),('owned_containers_cleaned',False)):
            with self.assertRaises(ValueError):self.bound(work,{**r,k:v})
    def test_missing_raw_observation_is_not_replaced_by_fixture_success(self):
        work,r=self.control_fixture();(work/'observe-test-2/observations.json').write_text('{}')
        with self.assertRaises(ValueError):self.bound(work,r)
    def test_bad_receipt_hash_blocks_before_nested_reads(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.previous,'bind_failed') as prior:
            with self.assertRaises(ValueError):lab.bind_controls(self.root)
            prior.assert_not_called()
    def test_new_marker_preserves_failed_and_offline_markers(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        for n in (108,109):(self.root/f'coder-tools/coder-{n}-once').write_text('preserved')
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_controls',return_value=(self.initial,{})),patch.object(lab.old.compatibility,'read_acquisition'),patch.object(lab.old.compatibility,'verify_images'),patch.object(lab,'evaluate',return_value={'passed':True}) as run,patch('sys.argv',['exact-model','--base',str(self.root)]):
            lab.main()
            with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        for n in (108,109):self.assertEqual((self.root/f'coder-tools/coder-{n}-once').read_text(),'preserved')

if __name__=='__main__':unittest.main()
