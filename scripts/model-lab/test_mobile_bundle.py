import copy
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import qualify_mobile_bundle as lab
from mobile_bundle_episode import BundleTool,BundleEpisode,terminal_receipt,independent,candidate,PATHS,bundle_hash
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME
from diagnostic_native_episode import process_choice
import test_mobile_policy as fixture

class MobileBundleTests(unittest.TestCase):
    def setUp(self):
        f=fixture.MobilePolicyTests();f.setUp();self.addCleanup(f.doCleanups);self.root=f.root;self.Controller=f.Controller
        self.controller=self.Controller(self.root,self.root);self.tool=BundleTool(self.controller,'a'*64)
    def episode(self):return BundleEpisode(self.controller,self.tool,'agent',lab.task.baseline())
    def prepare(self,e):e.dispatch(READ,{'snapshot_id':e.sid});e.dispatch(NAME,{'snapshot_id':e.sid})
    def submit(self,e,files):return e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'files':files})
    def submit_and_test(self,e,files):self.submit(e,files);e.dispatch(NAME,{'snapshot_id':e.sid})
    def test_schema_requires_both_fixed_paths_and_exact_current_parent(self):
        e=self.episode();self.prepare(e);schema=e.tools()[0]['function']['parameters']
        self.assertEqual(set(schema['properties']),{'parent_snapshot_id','files'});self.assertEqual(schema['properties']['parent_snapshot_id']['enum'],[e.sid])
        inner=schema['properties']['files'];self.assertFalse(inner['additionalProperties']);self.assertEqual(set(inner['required']),set(PATHS));self.assertEqual(set(inner['properties']),set(PATHS))
        data=e.tools();data[0]['function']['parameters']['properties']['parent_snapshot_id']['enum']=['forged']
        self.assertEqual(e.tools()[0]['function']['parameters']['properties']['parent_snapshot_id']['enum'],[e.sid])
    def test_reference_bundle_and_private_acceptance_pass_without_model_final(self):
        e=self.episode();self.prepare(e);self.assertFalse(e.last['passed']);result=self.submit(e,lab.task.reference())
        self.assertEqual(set(result['result']['registered_files']),set(PATHS));self.assertIsNone(terminal_receipt(e))
        e.dispatch(NAME,{'snapshot_id':e.sid});before=self.tool.executions;receipt=terminal_receipt(e)
        self.assertEqual(self.tool.executions,before);final,r=independent(self.controller,e,receipt,'private')
        self.assertTrue(final['independent_passed']);self.assertTrue(lab.task.complete(r,True));self.assertEqual(final['source_sha256'],e.last['source_sha256'])
    def test_partial_extra_alias_stale_unchanged_and_oversized_bundles_preserve_parent(self):
        e=self.episode();self.prepare(e);ref=lab.task.reference();before=(e.sid,e.edits,len(self.tool.registered))
        for args in ({'parent_snapshot_id':e.sid,'files':{PATHS[0]:ref[PATHS[0]]}}, {'parent_snapshot_id':e.sid,'files':{**ref,'outside.mjs':'x'}},
                     {'parent_snapshot_id':e.sid,'files':{PATHS[0]:ref[PATHS[0]],'mobile/scripts/../scripts/version-policy.mjs':ref[PATHS[1]]}},
                     {'parent_snapshot_id':'0'*64,'files':ref}, {'parent_snapshot_id':e.sid,'files':e.files},
                     {'parent_snapshot_id':e.sid,'files':{PATHS[0]:'x'*6001,PATHS[1]:'x'}},
                     {'parent_snapshot_id':e.sid,'source':'not-a-bundle'}):
            with self.assertRaises(ValueError):e.dispatch(SUBMIT,args)
            self.assertEqual((e.sid,e.edits,len(self.tool.registered)),before)
    def test_utf8_and_aggregate_limits_are_separate_from_old_single_file_budget(self):
        for files in ({PATHS[0]:'😀'*1600,PATHS[1]:'x'}, {PATHS[0]:'x'*5000,PATHS[1]:'y'*5000}, {PATHS[0]:'x'*2001,PATHS[1]:'y'}):
            with self.assertRaises(ValueError):candidate(files)
        import coding_episode
        self.assertEqual(coding_episode.MAX_SOURCE_BYTES,4000)
    def test_helper_only_repair_still_requires_full_bundle(self):
        e=self.episode();self.prepare(e);self.submit_and_test(e,lab.task.mutations()['unsafe-build']);self.assertFalse(e.last['passed'])
        result=self.submit(e,lab.task.reference());self.assertEqual(result['result']['changed_files'],[lab.task.HELPER])
        e.dispatch(NAME,{'snapshot_id':e.sid});self.assertTrue(terminal_receipt(e)['development_passed']);self.assertEqual(e.edits,2)
    def test_duplicate_json_paths_and_submission_batch_are_rejected_before_dispatch(self):
        e=self.episode();self.prepare(e);choice=lab.native(SUBMIT,{'parent_snapshot_id':e.sid,'files':lab.task.reference()},'id')
        raw='{"parent_snapshot_id":'+json.dumps(e.sid)+',"files":{"x":"1","x":"2"}}';choice['message']['tool_calls'][0]['function']['arguments']=raw
        with self.assertRaises(ValueError):process_choice(choice,e,set(),[],{},1)
        choice=lab.native(SUBMIT,{'parent_snapshot_id':e.sid,'files':lab.task.reference()},'id')
        choice['message']['tool_calls']+=lab.native(NAME,{'snapshot_id':e.sid},'id2')['message']['tool_calls']
        with self.assertRaises(ValueError):process_choice(choice,e,set(),[],{},1)
        self.assertEqual(e.edits,0)
    def test_native_call_budget_and_final_text_cannot_bypass_required_work(self):
        e=self.episode();choice=lab.native(READ,{'snapshot_id':e.sid},'new')
        with self.assertRaises(ValueError):process_choice(choice,e,set(),[{}]*8,{},9)
        with self.assertRaises(ValueError):process_choice({'finish_reason':'stop','message':{'role':'assistant','content':'done'}},e,set(),[],{},1)
        self.assertFalse(e.read);self.assertEqual(self.tool.executions,0)
    def test_cache_is_defensive_and_spent_missing_cache_cannot_rerun(self):
        e=self.episode();self.prepare(e);r=self.tool.invoke({'snapshot_id':e.sid});r['source_sha256'][PATHS[1]]='forged'
        self.assertNotEqual(self.tool.invoke({'snapshot_id':e.sid})['source_sha256'][PATHS[1]],'forged');before=self.tool.executions
        del self.tool.cache[e.sid]
        with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
        self.assertEqual(self.tool.executions,before)
    def test_secret_in_second_file_denies_entire_child(self):
        e=self.episode();self.prepare(e);sid=e.sid
        def scan(root):return {'exit_code':1,'findings':[{}]} if 'SECRET_SENTINEL' in (root/lab.task.HELPER).read_text() else {'exit_code':0,'findings':[]}
        self.controller.tools.scan=scan;files=lab.task.reference();files[PATHS[1]]+='\n// SECRET_SENTINEL\n'
        with self.assertRaises(ValueError):self.submit(e,files)
        self.assertEqual(e.sid,sid);self.assertEqual(e.edits,0)
    def test_parent_revocation_during_child_registration_never_publishes_child(self):
        e=self.episode();self.prepare(e);sid=e.sid;parent=e.gate;old=self.tool.add;created=[]
        def revoke(gate):
            child=old(gate);created.append(child);p=json.loads(parent.policy_file.read_text());p['active']=False;parent.policy_file.write_text(json.dumps(p));return child
        with patch.object(self.tool,'add',side_effect=revoke):
            with self.assertRaises(ValueError):self.submit(e,lab.task.reference())
        self.assertEqual(e.sid,sid);self.assertEqual(e.edits,0);self.assertNotIn(created[0],self.tool.registered)
    def test_current_helper_mutation_invalidates_cached_truth(self):
        e=self.episode();self.prepare(e);self.submit_and_test(e,lab.task.reference());(e.gate.root/PATHS[1]).write_text('changed')
        with self.assertRaises(ValueError):terminal_receipt(e)
        self.assertNotIn(e.sid,self.tool.cache)
    def test_forged_terminal_hash_is_rejected(self):
        e=self.episode();self.prepare(e);self.submit_and_test(e,lab.task.reference());e.last['bundle_sha256']='0'*64
        with self.assertRaises(ValueError):terminal_receipt(e)
    def test_private_check_is_one_shot_and_revocation_blocks_release(self):
        e=self.episode();self.prepare(e);self.submit_and_test(e,lab.task.reference());receipt=terminal_receipt(e);old=self.controller.verify_mobile
        def revoke(*a,**kw):
            r=old(*a,**kw);p=json.loads(e.gate.policy_file.read_text());p['active']=False;e.gate.policy_file.write_text(json.dumps(p));return r
        with patch.object(self.controller,'verify_mobile',side_effect=revoke):
            with self.assertRaises(ValueError):independent(self.controller,e,receipt,'private')
        self.assertTrue(e.private_spent)
    def test_two_tested_failures_do_not_run_private_or_request_extra_repair(self):
        e=self.episode();self.prepare(e)
        for i in range(2):
            files=lab.task.mutations()['unsafe-build'];files[PATHS[1]]+='\n// revision '+str(i);self.submit_and_test(e,files)
        final,r=independent(self.controller,e,terminal_receipt(e),'private');self.assertIsNone(r);self.assertFalse(final['development_passed']);self.assertEqual(e.available(),[])
    def test_controlled_native_cases_keep_private_groups_out_of_history(self):
        r=lab.controls(self.controller,self.tool,self.root);self.assertTrue(r['passed']);self.assertEqual(self.controller.counts,{'public':5,'independent':2})
        self.assertEqual(sum(c['turns'] for c in r['cases'].values()),8);self.assertEqual(sum(c['native_calls'] for c in r['cases'].values()),10)
        self.assertEqual(r['cases']['helper-repair']['submissions'],2)
    def job(self,kind='pass'):
        work=self.root/'job';work.mkdir()
        class Controller(self.Controller):
            def close(self):
                super().close()
                if kind=='cleanup':raise ValueError('PRIVATE_SENTINEL')
            def verify_mobile(self,label,gate,private=False):
                r=super().verify_mobile(label,gate,private)
                if kind=='private' and label=='controlled-helper-repair-private':r['passed']=False;r['groups'][0]['passed']=False
                return r
        with patch.object(lab,'Benchmark',Controller),patch.object(lab,'bind_component',side_effect=ValueError('changed') if kind=='guard' else None,return_value={}),patch.object(lab.old.acquisition,'guard'):
            r=lab.evaluate(self.root,work,{})
        self.assertFalse(r['models_evaluated']);self.assertEqual(r['model_requests_started'],0);self.assertNotIn('PRIVATE_SENTINEL',json.dumps(r));return r
    def test_offline_flow_records_controlled_counts_without_model_work(self):
        r=self.job();self.assertTrue(r['passed']);self.assertEqual(r['actual_execution_counts'],{'public':5,'independent':2})
        self.assertEqual((r['controlled_native_turns'],r['controlled_native_calls'],r['controlled_submissions']),(8,10,3))
        self.assertTrue(all(c['terminal']['acceptance_finalized'] for c in r['controls']['cases'].values()))
    def test_cleanup_failure_blocks_component_and_fixture_finalization(self):
        r=self.job('cleanup');self.assertFalse(r['passed']);self.assertTrue(all(not c['terminal']['acceptance_finalized'] for c in r['controls']['cases'].values()))
    def test_final_guard_failure_blocks_component(self):self.assertFalse(self.job('guard')['passed'])
    def test_private_failure_blocks_component(self):self.assertFalse(self.job('private')['passed'])
    def test_bad_receipt_hash_stops_before_nested_reads(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.previous,'bind_previous') as prior:
            with self.assertRaises(ValueError):lab.bind_component(self.root)
            prior.assert_not_called()
    def component_fixture(self):
        files=lab.previous.snapshot();binding={};origin=lab.task.origin();profile=lab.old.sha(json.dumps({'files':files,'repository_source':origin,'previous_episode_binding':binding},sort_keys=True).encode())
        r={'stage':'multi-file-mobile-policy-controls-99','passed':True,'component_qualified':True,'models_evaluated':False,
            'model_requests_started':0,'model_generations':0,'repository_files_edited':False,'historical_attempt_changed':False,
            'model_qualified':False,'candidate_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
            'production_services_changed':False,'real_docker_compose_executed':False,'real_native_files_modified':False,
            'known_mobile_task_family':True,'owned_containers_cleaned':True,'status':'offline_multi_file_task_controls_only',
            'source_sha256':files,'previous_episode_binding':binding,'repository_source':origin,'profile_sha256':profile,
            'task_contract_sha256':lab.CONTRACT_SHA,'runtime_image':lab.old.isolation.NODE,'scoped_paths':list(PATHS),
            'actual_execution_counts':{'public':8,'independent':8},'controls':{'public':{},'independent':{},'intended_mutations_rejected':True}}
        blobs={}
        for private,field,prefix in ((False,'public','public'),(True,'independent','private')):
            for label in ('baseline','reference',*lab.task.mutations()):
                report={'passed':label=='reference','runtime_exit':0,'assertions':1,'groups':[{'name':n,'passed':label=='reference'} for n in sorted(lab.task.PRIVATE_GROUPS if private else lab.task.GROUPS)]}
                r['controls'][field][label]=report;blobs[f'{prefix}-{label}/host-verification.json']=json.dumps(report).encode()
        r['files']={n:lab.old.sha(v) for n,v in blobs.items()};blobs[lab.PATH]=json.dumps(r).encode();return blobs,r,profile
    def test_all_sixteen_prior_reports_and_profile_are_bound(self):
        blobs,r,profile=self.component_fixture();reader=lab.old.reuse.read_artifact
        with patch.object(lab,'SHA',lab.old.sha(blobs[lab.PATH])),patch.object(lab,'PROFILE_SHA',profile),patch.object(lab.previous,'bind_previous',return_value={}),patch.object(lab.old.reuse,'read_artifact',side_effect=lambda root,n:blobs[n] if n in blobs else reader(root,n)):
            self.assertEqual(lab.bind_component(self.root)['scoped_paths'],list(PATHS));blobs['private-reference/host-verification.json']+=b' '
            with self.assertRaises(ValueError):lab.bind_component(self.root)
    def test_prior_false_flags_and_scope_cannot_be_relabelled(self):
        blobs,r,profile=self.component_fixture();reader=lab.old.reuse.read_artifact
        with patch.object(lab,'PROFILE_SHA',profile),patch.object(lab.previous,'bind_previous',return_value={}),patch.object(lab.old.reuse,'read_artifact',side_effect=lambda root,n:blobs[n] if n in blobs else reader(root,n)):
            for key,value in (('models_evaluated',True),('passed',1),('scoped_paths',[PATHS[0]]),('owned_containers_cleaned',False)):
                blobs[lab.PATH]=json.dumps({**r,key:value}).encode()
                with patch.object(lab,'SHA',lab.old.sha(blobs[lab.PATH])):
                    with self.assertRaises(ValueError):lab.bind_component(self.root)
    def test_durable_marker_preserves_99_and_never_repeats(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        prior=self.root/'coder-tools/coder-99-once';prior.write_text('preserved')
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_component',return_value={}),patch.object(lab.old.compatibility,'verify_images'),patch.object(lab,'evaluate',return_value={'passed':True}) as run:
            with patch('sys.argv',['integration','--base',str(self.root)]):
                lab.main()
                with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(prior.read_text(),'preserved')

if __name__=='__main__':unittest.main()
