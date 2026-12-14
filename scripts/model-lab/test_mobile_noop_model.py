import copy
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import qualify_mobile_noop_model as lab
import test_mobile_noop as fixture
from mobile_noop_episode import NoopEpisode,packet
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME

RUN_MODEL=lab.run_model
class MobileNoopModelTests(unittest.TestCase):
    def setUp(self):
        f=fixture.MobileNoopTests();f.setUp();self.addCleanup(f.doCleanups)
        self.root=f.root;self.initial=f.initial;self.Controller=f.Controller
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
            outer.assertEqual(e.files,outer.initial)
            def popen(args,**kw):
                if args[:3]!=['docker','exec','-i']:return real(args,**kw)
                request=json.load(kw['stdin']);packets.append(request);allowed=e.available()
                if READ in allowed:name=READ;arguments={'snapshot_id':e.sid}
                elif NAME in allowed:name=NAME;arguments={'snapshot_id':e.sid}
                else:
                    name=SUBMIT
                    if kind in ('noop-exhaust','text','length','usage','bad-parent'):files=dict(e.files)
                    elif kind=='noop-recover':files=dict(e.files) if e.submission_attempts==0 else lab.task.reference()
                    elif kind=='changed-noop':files=lab.task.mutations()['unknown-flag'] if e.submission_attempts==0 else dict(e.files)
                    elif kind=='repair':files=lab.task.mutations()['unknown-flag'] if e.submission_attempts==0 else lab.task.reference()
                    else:files=lab.task.reference()
                    arguments={'parent_snapshot_id':'0'*64 if kind=='bad-parent' else e.sid,'files':files}
                choice=lab.previous.previous.native(name,arguments,'turn-'+str(len(packets)))
                if kind=='text':choice={'finish_reason':'stop','message':{'role':'assistant','content':'done'}}
                if kind=='length':choice['finish_reason']='length'
                response={'choices':[choice],'usage':{'prompt_tokens':8192 if kind=='usage' else 1000,'completion_tokens':100}}
                kw['stdout'].write(json.dumps(response).encode());kw['stdout'].flush();return SimpleNamespace(poll=lambda:0)
            with patch.object(lab.sp,'Popen',side_effect=popen),patch.object(lab.old,'effective_sampler'):
                RUN_MODEL(SimpleNamespace(guard=session.guard,wait=lambda *a:None),client,e,w,r)
        def bind(base):
            if kind=='guard' and (work/'host-terminal.json').exists():raise ValueError('lineage changed')
            return self.initial,{}
        controls=lab.controls if full_controls else lambda *a: {'passed':True,'cases':{}}
        if kind=='controls':
            def controls(*a):raise ValueError('bad controls')
        with patch.object(lab,'Benchmark',Controller),patch.object(lab,'bind_controls',side_effect=bind),patch.object(lab,'controls',side_effect=controls),patch.object(lab,'ready_engine',return_value='client') as engine,patch.object(lab,'run_model',side_effect=model),patch.object(lab.old.acquisition,'guard'):
            r=lab.evaluate(self.root,work)
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(r))
        for k in ('model_qualified','candidate_qualified','automatic_coding_enabled','worker_connected','production_services_changed','repository_files_edited','real_native_files_modified','historical_attempt_changed','fresh_task_in_recorded_lab','original_first_attempt_passed','original_trial_passed','previous_assisted_trial_passed','unseen_task_qualified'):self.assertFalse(r[k])
        return r,engine.call_count,packets
    def test_actual_transport_pass_separates_controlled_and_model_execution_counts(self):
        r,_,packets=self.job(full_controls=True);self.assertTrue(r['passed'],r.get('failure'));self.assertEqual(r['controlled_execution_counts'],{'snapshots':5,'parses':5,'behavioral':5,'independent':1,'modules_parsed':10,'observation_runs':5,'observation_calls':20});self.assertEqual(r['actual_model_execution_counts'],{'snapshots':2,'parses':2,'behavioral':2,'independent':1,'modules_parsed':4,'observation_runs':2,'observation_calls':8});self.assertEqual(r['model_requests_started'],4);self.assertEqual(r['submission_attempts_used'],1);self.assertEqual(r['unchanged_rejections'],0);self.assertTrue(r['terminal_receipt']['acceptance_finalized']);self.assertFalse(r['model_final_requested'])
        for p in packets:
            for group in lab.task.PRIVATE_GROUPS:self.assertNotIn(group,json.dumps(p))
    def test_noop_then_changed_source_succeeds_only_after_fresh_public_and_private_checks(self):
        r,_,p=self.job('noop-recover');self.assertTrue(r['passed']);self.assertEqual(r['submission_attempts_used'],2);self.assertEqual(r['submissions_started'],1);self.assertEqual(r['unchanged_rejections'],1);self.assertFalse(r['first_attempt_development_passed']);self.assertTrue(r['first_submission_development_passed']);self.assertEqual(r['model_requests_started'],5);self.assertEqual(r['actual_model_execution_counts']['snapshots'],2)
        state=json.loads(p[3]['messages'][1]['content'].split('CURRENT HOST STATE (data):\n')[1]);self.assertEqual(state['last_submission_feedback']['code'],'unchanged_source');self.assertEqual(state['submission_attempts_remaining'],1);self.assertEqual(state['files'],self.initial)
    def test_two_noops_complete_as_blocked_without_candidate_tests_private_or_third_request(self):
        r,_,_=self.job('noop-exhaust');self.assertFalse(r['passed']);self.assertTrue(r['episode_completed']);self.assertNotIn('error_type',r);self.assertTrue(r['noop_budget_exhausted']);self.assertEqual(r['submissions_started'],0);self.assertEqual(r['unchanged_rejections'],2);self.assertEqual(r['model_requests_started'],4);self.assertEqual(r['actual_model_execution_counts'],{'snapshots':1,'parses':1,'behavioral':1,'independent':0,'modules_parsed':2,'observation_runs':1,'observation_calls':4});self.assertFalse(r['terminal_receipt']['acceptance_finalized'])
    def test_failed_change_then_noop_blocks_with_only_two_attempts(self):
        r,_,_=self.job('changed-noop');self.assertFalse(r['passed']);self.assertTrue(r['episode_completed']);self.assertEqual(r['submission_attempts_used'],2);self.assertEqual(r['submissions_started'],1);self.assertEqual(r['model_requests_started'],5);self.assertEqual(r['actual_model_execution_counts']['independent'],0);self.assertNotIn('error_type',r)
    def test_two_changed_candidates_keep_first_failure_and_one_repair(self):
        r,_,_=self.job('repair');self.assertTrue(r['passed']);self.assertEqual(r['repairs_used'],1);self.assertEqual(r['unchanged_rejections'],0);self.assertFalse(r['first_submission_development_passed']);self.assertFalse(r['first_attempt_development_passed']);self.assertEqual(r['model_requests_started'],6)
    def test_control_failure_prevents_engine_start(self):
        r,n,_=self.job('controls');self.assertFalse(r['passed']);self.assertEqual(n,0);self.assertEqual(r['model_requests_started'],0)
    def test_text_cannot_replace_native_work(self):self.assertFalse(self.job('text')[0]['passed'])
    def test_truncated_output_is_not_recovered_as_noop(self):self.assertFalse(self.job('length')[0]['passed'])
    def test_context_usage_overflow_blocks_before_dispatch(self):
        r,_,_=self.job('usage');self.assertFalse(r['passed']);self.assertEqual(r['submissions_started'],0);self.assertEqual(r['submission_attempts_used'],0)
    def test_stale_parent_remains_fatal_without_recovery_attempt(self):
        r,_,_=self.job('bad-parent');self.assertFalse(r['passed']);self.assertEqual(r['submission_attempts_used'],0);self.assertEqual(r['unchanged_rejections'],0)
    def test_cleanup_failure_prevents_acceptance(self):self.assertFalse(self.job('cleanup')[0]['passed'])
    def test_private_failure_prevents_acceptance(self):self.assertFalse(self.job('private')[0]['passed'])
    def test_final_lineage_revocation_prevents_acceptance(self):self.assertFalse(self.job('guard')[0]['passed'])
    def control_fixture(self):
        work=self.root/'controls';work.mkdir();outer=self;parent=self.Controller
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
    def test_exact_controlled_packets_history_raw_oracles_counts_and_source_profile_bind(self):
        work,r=self.control_fixture();initial,b=self.bound(work,r);self.assertEqual(initial,self.initial);self.assertFalse(b['human_derivative_used_as_initial'])
        (work/'compiler-3/syntax.json').write_text('{}')
        with self.assertRaises(ValueError):self.bound(work,r)
    def test_mutated_noop_history_cannot_gain_recovery_credit(self):
        work,r=self.control_fixture();p=work/'controlled-exhaust.json';saved=json.loads(p.read_text());saved['history'][-1]['result']['result']['candidate_applied']=True;p.write_text(json.dumps(saved));r['files'][p.name]=lab.old.sha(p.read_bytes())
        with self.assertRaises(ValueError):self.bound(work,r)
    def test_wrong_type_flags_and_relabelled_model_work_are_rejected(self):
        work,r=self.control_fixture()
        for key,value in (('passed',1),('models_evaluated',True),('generated_repair',True),('owned_containers_cleaned',False)):
            with self.assertRaises(ValueError):self.bound(work,{**r,key:value})
    def test_missing_raw_observation_cannot_be_replaced_by_claimed_terminal(self):
        work,r=self.control_fixture();(work/'observe-test-2/observations.json').write_text('{}')
        with self.assertRaises(ValueError):self.bound(work,r)
    def test_bad_receipt_hash_stops_before_nested_source_reads(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.previous,'bind_failed') as prior:
            with self.assertRaises(ValueError):lab.bind_controls(self.root)
            prior.assert_not_called()
    def test_new_marker_cannot_reset_existing_failed_or_controlled_budgets(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        for n in (106,107):(self.root/f'coder-tools/coder-{n}-once').write_text('preserved')
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_controls',return_value=(self.initial,{})),patch.object(lab.old.compatibility,'read_acquisition'),patch.object(lab.old.compatibility,'verify_images'),patch.object(lab,'evaluate',return_value={'passed':True}) as run,patch('sys.argv',['model','--base',str(self.root)]):
            lab.main()
            with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        for n in (106,107):self.assertEqual((self.root/f'coder-tools/coder-{n}-once').read_text(),'preserved')

if __name__=='__main__':unittest.main()
