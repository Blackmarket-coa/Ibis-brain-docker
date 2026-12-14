import copy
import json
import unittest
from unittest.mock import patch
import qualify_mobile_exact_edits as lab
import test_mobile_noop as fixture
from mobile_exact_edits import ExactEditEpisode,apply_edits,packet
from mobile_noop_episode import completion
from mobile_bundle_episode import independent
from mobile_observed_episode import ObservedEpisode
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME

class MobileExactEditTests(unittest.TestCase):
    def setUp(self):
        f=fixture.MobileNoopTests();f.setUp();self.addCleanup(f.doCleanups)
        self.root=f.root;self.initial=f.initial;self.Controller=f.Controller;self.controller=f.controller;self.tool=f.tool
    def episode(self):return ExactEditEpisode(self.controller,self.tool,'agent',lab.fixture_source())
    def prepare(self,e):e.dispatch(READ,{'snapshot_id':e.sid});e.dispatch(NAME,{'snapshot_id':e.sid})
    def submit(self,e,edits,parent=None):return e.dispatch(SUBMIT,{'parent_snapshot_id':parent or e.sid,'edits':edits})
    def test_two_file_exact_edits_match_expected_full_bundle_and_preserve_input(self):
        source=lab.fixture_source();before=copy.deepcopy(source);edits=lab.fixture_edits()
        self.assertEqual(apply_edits(source,edits),lab.task.reference());self.assertEqual(source,before)
        self.assertEqual(apply_edits(source,list(reversed(edits))),lab.task.reference())
    def test_unique_matches_include_overlapping_occurrences(self):
        source={lab.task.ENTRY:'aaa',lab.task.HELPER:'helper'}
        with self.assertRaises(ValueError):apply_edits(source,[{'path':lab.task.ENTRY,'old':'aa','new':'z'}])
    def test_overlapping_edits_are_rejected_and_adjacent_edits_are_allowed(self):
        source={lab.task.ENTRY:'abcd',lab.task.HELPER:'helper'}
        with self.assertRaises(ValueError):apply_edits(source,[{'path':lab.task.ENTRY,'old':'ab','new':'z'},{'path':lab.task.ENTRY,'old':'bc','new':'y'}])
        self.assertEqual(apply_edits(source,[{'path':lab.task.ENTRY,'old':'ab','new':'x'},{'path':lab.task.ENTRY,'old':'cd','new':'y'}])[lab.task.ENTRY],'xy')
    def test_all_edits_target_parent_not_other_replacement_outputs(self):
        source={lab.task.ENTRY:'abc',lab.task.HELPER:'helper'}
        with self.assertRaises(ValueError):apply_edits(source,[{'path':lab.task.ENTRY,'old':'a','new':'Z'},{'path':lab.task.ENTRY,'old':'Z','new':'Y'}])
    def test_empty_missing_ambiguous_extra_and_outside_edits_are_rejected(self):
        source=lab.fixture_source();valid=lab.fixture_edits()[0]
        for changes in ([],[valid]*9,[{**valid,'old':''}],[{**valid,'old':'not present'}],[{**valid,'path':'../outside'}],[{**valid,'extra':True}],[{**valid,'new':None}]):
            with self.assertRaises(ValueError):apply_edits(source,changes)
    def test_unicode_byte_budget_and_combined_edit_budget_are_enforced(self):
        source={lab.task.ENTRY:'A B C D',lab.task.HELPER:'helper'}
        with self.assertRaises(ValueError):apply_edits(source,[{'path':lab.task.ENTRY,'old':'A','new':'é'*1001}])
        with self.assertRaisesRegex(ValueError,'Combined'):
            apply_edits(source,[{'path':lab.task.ENTRY,'old':c,'new':'x'*1600} for c in 'ABCD'])
    def test_final_full_bundle_limits_and_control_characters_still_apply(self):
        source=lab.fixture_source()
        with self.assertRaises(ValueError):apply_edits(source,[{'path':lab.task.HELPER,'old':source[lab.task.HELPER],'new':''}])
        with self.assertRaises(ValueError):apply_edits(source,[{'path':lab.task.ENTRY,'old':lab.causal.BAD_GUARD,'new':'\0'}])
        tiny={lab.task.ENTRY:'Z\n'+'a'*1998+'\n'+'b'*1998+'\n'+'c'*2000,lab.task.HELPER:'helper'}
        with self.assertRaises(ValueError):apply_edits(tiny,[{'path':lab.task.ENTRY,'old':'Z','new':'YY'}])
    def test_bad_second_edit_cannot_publish_first_edit_or_spend_attempt(self):
        e=self.episode();self.prepare(e);before=(dict(e.files),e.sid,set(self.tool.registered),lab.observed.counts(self.tool,self.controller))
        with self.assertRaises(ValueError):self.submit(e,[lab.fixture_edits()[0],{**lab.fixture_edits()[1],'old':'missing'}])
        self.assertEqual((e.files,e.sid,set(self.tool.registered),lab.observed.counts(self.tool,self.controller)),before);self.assertEqual(e.submission_attempts,0)
    def test_stale_parent_old_full_file_shape_and_before_read_are_rejected(self):
        e=self.episode()
        with self.assertRaises(ValueError):self.submit(e,lab.fixture_edits())
        self.prepare(e)
        with self.assertRaises(ValueError):self.submit(e,lab.fixture_edits(),'0'*64)
        with self.assertRaises(ValueError):e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'files':lab.task.reference()})
        self.assertEqual(e.submission_attempts,0)
    def test_atomic_accepted_change_needs_fresh_tests_and_independent_acceptance(self):
        e=self.episode();self.prepare(e);r=self.submit(e,lab.fixture_edits());self.assertEqual(e.files,lab.task.reference());self.assertIsNone(completion(e));self.assertEqual(r['literal_edits'],2);self.assertEqual(e.edits,1)
        e.dispatch(NAME,{'snapshot_id':e.sid});final,_=independent(self.controller,e,completion(e),'private');self.assertTrue(final['independent_passed'])
    def test_identity_replacement_consumes_attempt_without_testing_or_publishing(self):
        e=self.episode();self.prepare(e);before=lab.observed.counts(self.tool,self.controller);edit=lab.fixture_edits()[0];r=self.submit(e,[{**edit,'new':edit['old']}]);self.assertEqual(r['result']['code'],'unchanged_source');self.assertEqual(e.submission_attempts,1);self.assertEqual(e.edits,0);self.assertEqual(before,lab.observed.counts(self.tool,self.controller))
        self.submit(e,lab.fixture_edits());e.dispatch(NAME,{'snapshot_id':e.sid});self.assertTrue(completion(e)['development_passed']);self.assertEqual(e.submission_attempts,2)
    def test_two_identity_replacements_stop_without_extra_request_or_private_acceptance(self):
        e=self.episode();self.prepare(e);edit=lab.fixture_edits()[0]
        for _ in range(2):self.submit(e,[{**edit,'new':edit['old']}])
        self.assertEqual(completion(e)['status'],'blocked_unchanged_submission');self.assertEqual(self.controller.counts['independent'],0)
        with self.assertRaises(ValueError):packet(e)
    def test_revoked_or_changed_source_blocks_patch_authority(self):
        e=self.episode();self.prepare(e);p=json.loads(e.gate.policy_file.read_text());p['active']=False;e.gate.policy_file.write_text(json.dumps(p))
        with self.assertRaises(ValueError):self.submit(e,lab.fixture_edits())
        self.assertEqual(e.edits,0)
    def test_current_packet_has_exact_schema_and_no_whole_file_submission_instruction(self):
        e=self.episode();self.prepare(e);p,state=packet(e);fn=p['tools'][0]['function'];self.assertEqual(set(fn['parameters']['properties']),{'parent_snapshot_id','edits'});self.assertEqual(fn['parameters']['properties']['parent_snapshot_id']['enum'],[e.sid]);self.assertIn('Do not return whole files',p['messages'][0]['content']);self.assertEqual(state['files'],e.files)
        for g in lab.task.PRIVATE_GROUPS:self.assertNotIn(g,json.dumps(p))
        args={'parent_snapshot_id':e.sid,'edits':lab.fixture_edits()};full={'parent_snapshot_id':e.sid,'files':lab.task.reference()};self.assertLess(len(json.dumps(args)),len(json.dumps(full)))
    def test_old_adapter_does_not_accept_new_edit_interface(self):
        e=ObservedEpisode(self.controller,self.tool,'old-agent',lab.fixture_source());self.prepare(e)
        with self.assertRaises(ValueError):e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'edits':lab.fixture_edits()})
        self.assertEqual(e.edits,0)
    def test_trusted_controls_cover_two_file_atomic_and_one_file_repair_with_real_node(self):
        r=lab.controls(self.controller,self.tool,self.root);self.assertTrue(r['passed']);self.assertEqual(lab.observed.counts(self.tool,self.controller),{'snapshots':5,'parses':5,'behavioral':5,'independent':2,'modules_parsed':10,'observation_runs':5,'observation_calls':20});self.assertEqual(sum(c['native_calls'] for c in r['cases'].values()),10)
    def job(self,kind='pass'):
        work=self.root/'job';work.mkdir();parent=self.Controller
        class Controller(parent):
            def close(self):
                super().close()
                if kind=='cleanup':raise ValueError('SECRET_SENTINEL')
        with patch.object(lab,'Benchmark',Controller),patch.object(lab,'bind_failed',side_effect=ValueError('changed') if kind=='guard' else None,return_value=(self.initial,{})),patch.object(lab.old.acquisition,'guard'):
            r=lab.evaluate(self.root,work)
        self.assertNotIn('SECRET_SENTINEL',json.dumps(r));return r
    def test_offline_evaluation_never_starts_engine_and_cannot_claim_model_quality(self):
        with patch.object(lab.previous,'ready_engine',side_effect=AssertionError('No engine')),patch.object(lab.previous,'run_model',side_effect=AssertionError('No inference')):
            r=self.job();self.assertTrue(r['passed'],r.get('error_type'))
        for k in ('models_evaluated','model_qualified','candidate_qualified','automatic_coding_enabled','worker_connected','production_services_changed','repository_files_edited','historical_attempt_changed','saved_source_edited','generated_repair','partial_output_applied'):self.assertFalse(r[k])
    def test_cleanup_failure_blocks_component_pass(self):self.assertFalse(self.job('cleanup')['passed'])
    def test_lineage_failure_blocks_component_pass(self):self.assertFalse(self.job('guard')['passed'])
    def receipt_fixture(self):
        work=self.root/'failed';work.mkdir();artifacts={}
        def write(name,data):artifacts[name]=data if isinstance(data,bytes) else json.dumps(data).encode()
        from mobile_noop_episode import packet as old_packet
        # Historical packet schema is NoopEpisode's complete-files interface, not the new edits interface.
        from mobile_noop_episode import NoopEpisode
        e=NoopEpisode(self.controller,self.tool,'historical-agent',self.initial)
        for p,s in self.initial.items():write('actual-agent-initial/source/'+p,s.encode())
        for turn,name in ((1,READ),(2,NAME),(3,SUBMIT)):
            request,state=old_packet(e);args={'snapshot_id':e.sid} if turn<3 else {'parent_snapshot_id':e.sid,'files':self.initial}
            choice=lab.observed.native(name,args,'turn-'+str(turn));usage={'prompt_tokens':4812 if turn==3 else 1000,'completion_tokens':3072 if turn==3 else 100}
            if turn==3:choice['finish_reason']='length';choice['message']['content']='x'*2268;choice['message']['tool_calls'][0]['function']['arguments']='{"files":{"x":"'+'x'*(9065-len('{"files":{"x":"'))
            write(f'turn-{turn}/request.json',request);write(f'turn-{turn}/request-state.json',state);write(f'turn-{turn}/response.json',{'choices':[choice],'usage':usage});write(f'turn-{turn}/verified-usage.json',{**usage,'total_tokens':sum(usage.values())})
            if turn<3:e.dispatch(name,args)
        write('continuation.patch',b'')
        for name,data in artifacts.items():p=work/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
        frozen=lab.previous.snapshot();profile=lab.old.sha(json.dumps({'files':frozen,'qualified_noop':{}},sort_keys=True).encode())
        r={'stage':'counted-noop-mobile-continuation-108','passed':False,'integration_controls_passed':True,'episode_completed':False,'development_passed':False,'independent_acceptance_passed':False,'models_evaluated':True,'model_requests_started':3,'model_responses_with_usage':3,'submission_attempts_used':0,'submissions_started':0,'unchanged_rejections':0,'repairs_used':0,'owned_containers_cleaned':True,'status':'blocked','error_type':'RequiredCallMissing','model_qualified':False,'candidate_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,'production_services_changed':False,'repository_files_edited':False,'real_native_files_modified':False,'historical_attempt_changed':False,
           'source_sha256':frozen,'qualified_noop_binding':{},'profile_sha256':profile,'failure':{'phase':'model_request','turn':3,'submission':None,'code':'phase_failed'},'actual_model_execution_counts':{'snapshots':1,'parses':1,'behavioral':1,'independent':0,'modules_parsed':2,'observation_runs':1,'observation_calls':4},'submissions':[],'development_reports':[],'rejected_submissions':[],'final_source_sha256':lab.file_hashes(self.initial),'final_bundle_sha256':lab.bundle_hash(self.initial),'final_snapshot_id':e.sid,'files':{n:lab.old.sha(v) for n,v in artifacts.items()}}
        return work,r
    def bound(self,work,r):
        raw=json.dumps(r).encode();reader=lab.old.reuse.read_artifact
        def read(base,name):return raw if name==lab.PATH else reader(work if base==(self.root/lab.PATH).parent else base,name)
        with patch.object(lab,'SHA',lab.old.sha(raw)),patch.object(lab.previous,'bind_controls',return_value=(self.initial,{})),patch.object(lab.old.reuse,'read_artifact',side_effect=read):return lab.bind_failed(self.root)
    def test_raw_usage_length_stop_invalid_arguments_source_and_profile_bind(self):
        work,r=self.receipt_fixture();files,b=self.bound(work,r);self.assertEqual(files,self.initial);self.assertEqual(b['diagnosis'],'output_limit_incomplete_arguments');self.assertFalse(b['saved_output']['arguments_json_valid']);self.assertFalse(b['saved_output']['partial_output_applied'])
        (work/'turn-3/response.json').write_text('{}')
        with self.assertRaises(ValueError):self.bound(work,r)
    def test_complete_arguments_cannot_be_relabelled_as_this_truncated_artifact(self):
        work,r=self.receipt_fixture();p=work/'turn-3/response.json';response=json.loads(p.read_text());response['choices'][0]['message']['tool_calls'][0]['function']['arguments']=json.dumps({'files':self.initial});p.write_text(json.dumps(response));r['files']['turn-3/response.json']=lab.old.sha(p.read_bytes())
        with self.assertRaises(ValueError):self.bound(work,r)
    def test_changed_usage_or_claimed_success_cannot_regrade_failure(self):
        work,r=self.receipt_fixture()
        with self.assertRaises(ValueError):self.bound(work,{**r,'passed':True})
        p=work/'turn-3/verified-usage.json';p.write_text('{}');r['files']['turn-3/verified-usage.json']=lab.old.sha(p.read_bytes())
        with self.assertRaises(ValueError):self.bound(work,r)
    def test_wrong_receipt_hash_stops_before_nested_reads(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.previous,'bind_controls') as prior:
            with self.assertRaises(ValueError):lab.bind_failed(self.root)
            prior.assert_not_called()
    def test_distinct_marker_keeps_failed_model_marker_spent(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        prior=self.root/'coder-tools/coder-108-once';prior.write_text('preserved')
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_failed',return_value=(self.initial,{})),patch.object(lab.old.compatibility,'verify_images'),patch.object(lab,'evaluate',return_value={'passed':True}) as run,patch('sys.argv',['edits','--base',str(self.root)]):
            lab.main()
            with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(prior.read_text(),'preserved')

if __name__=='__main__':unittest.main()
