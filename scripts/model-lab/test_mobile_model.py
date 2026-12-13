import copy
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import qualify_mobile_model as lab
import mobile_bundle_request as request
from mobile_bundle_episode import BundleTool,BundleEpisode,terminal_receipt,PATHS
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME
import test_mobile_bundle as fixture

class MobileModelTests(unittest.TestCase):
    def setUp(self):
        f=fixture.MobileBundleTests();f.setUp();self.addCleanup(f.doCleanups);self.root=f.root;self.Controller=f.Controller
        self.controller=self.Controller(self.root,self.root);self.tool=BundleTool(self.controller,'a'*64)
    def episode(self):return BundleEpisode(self.controller,self.tool,'agent',lab.task.baseline())
    def prepare(self,e):e.dispatch(READ,{'snapshot_id':e.sid});e.dispatch(NAME,{'snapshot_id':e.sid})
    def submit_test(self,e,files):e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'files':files});e.dispatch(NAME,{'snapshot_id':e.sid})
    def test_source_is_withheld_before_read_and_current_schema_is_forced_after_test(self):
        e=self.episode();p,state=request.packet(e);self.assertEqual(len(p['messages']),2);self.assertNotIn('files',state)
        self.prepare(e);p,state=request.packet(e);self.assertEqual(state['files'],e.files);self.assertEqual(p['max_tokens'],3072)
        self.assertEqual(p['tool_choice']['function']['name'],SUBMIT);schema=p['tools'][0]['function']['parameters'];self.assertEqual(schema['properties']['parent_snapshot_id']['enum'],[e.sid])
    def test_compact_request_omits_earlier_versions_and_audit_history(self):
        e=self.episode();self.prepare(e);files=lab.task.mutations()['unsafe-build'];files[PATHS[1]]+='\n// STALE_SOURCE_SENTINEL\n';self.submit_test(e,files)
        old_sid=e.sid;e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'files':lab.task.reference()});p,state=request.packet(e)
        wire=json.dumps(p);self.assertNotIn('STALE_SOURCE_SENTINEL',wire);self.assertNotIn(old_sid,wire);self.assertIsNone(state['current_public_test']);self.assertEqual(len(p['messages']),2)
    def test_cached_public_result_cannot_be_forged_into_request_context(self):
        e=self.episode();self.prepare(e);e.last['passed']=True
        with self.assertRaises(ValueError):request.packet(e)
    def test_revocation_blocks_request_and_terminal_blocks_more_generations(self):
        e=self.episode();self.prepare(e);self.submit_test(e,lab.task.reference())
        with self.assertRaises(ValueError):request.packet(e)
        p=json.loads(e.gate.policy_file.read_text());p['active']=False;e.gate.policy_file.write_text(json.dumps(p))
        with self.assertRaises(ValueError):request.packet(e)
    def test_usage_requires_real_integer_prompt_completion_and_context_bound(self):
        good={'usage':{'prompt_tokens':1000,'completion_tokens':100},'choices':[{}]}
        self.assertEqual(request.verify_usage(good,768)['total_tokens'],1100)
        for usage in ({'completion_tokens':100},{'prompt_tokens':True,'completion_tokens':100},{'prompt_tokens':1000,'completion_tokens':True},
                      {'prompt_tokens':8192,'completion_tokens':1},{'prompt_tokens':0,'completion_tokens':1},{'prompt_tokens':100,'completion_tokens':769}):
            with self.assertRaises(ValueError):request.verify_usage({'usage':usage,'choices':[{}]},768)
    def test_current_state_packet_is_defensive_and_private_groups_are_absent(self):
        e=self.episode();self.prepare(e);p,state=request.packet(e);state['files'][PATHS[0]]='FORGED';state['current_public_test']['passed']=True
        p2,s2=request.packet(e);self.assertNotEqual(s2['files'][PATHS[0]],'FORGED');self.assertFalse(s2['current_public_test']['passed'])
        for group in lab.task.PRIVATE_GROUPS:self.assertNotIn(group,json.dumps(p2))
    def test_controlled_compact_request_flows_keep_existing_budgets(self):
        r=lab.controls(self.controller,self.tool,self.root);self.assertTrue(r['passed']);self.assertEqual(self.controller.counts,{'public':5,'independent':2})
        self.assertEqual([p['max_tokens'] for p in r['cases']['one-bundle']['packets']],[768,3072,768])
    def transport(self,e,packets,mode='pass'):
        real=lab.sp.Popen
        def popen(args,**kwargs):
            if args[:3]!=['docker','exec','-i']:return real(args,**kwargs)
            p=json.load(kwargs['stdin']);packets.append(p);allowed=e.available();ident=str(len(packets))
            if mode=='text':choice={'finish_reason':'stop','message':{'role':'assistant','content':'done'}}
            elif READ in allowed:
                choice=lab.native(READ,{'snapshot_id':e.sid},'read-'+ident)
                if NAME in allowed:choice['message']['tool_calls']+=lab.native(NAME,{'snapshot_id':e.sid},'test-'+ident)['message']['tool_calls']
            elif SUBMIT in allowed:
                files=lab.task.mutations()['unsafe-build'] if mode=='repair' and not e.edits else lab.task.reference()
                if mode=='partial':files={PATHS[0]:files[PATHS[0]]}
                choice=lab.native(SUBMIT,{'parent_snapshot_id':e.sid,'files':files},'submit-'+ident)
            else:choice=lab.native(NAME,{'snapshot_id':e.sid},'test-'+ident)
            usage={'completion_tokens':100,'prompt_tokens':1000} if mode!='usage' else {'completion_tokens':100}
            kwargs['stdout'].write(json.dumps({'choices':[choice],'usage':usage}).encode());kwargs['stdout'].flush();return SimpleNamespace(poll=lambda:0)
        return popen
    def run_transport(self,mode='pass'):
        e=self.episode();packets=[];work=self.root/'transport';work.mkdir();r={}
        with patch.object(lab.sp,'Popen',side_effect=self.transport(e,packets,mode)),patch.object(lab.old,'effective_sampler'):
            lab.run_model(SimpleNamespace(guard=self.controller.check,wait=lambda *a:None),'client',e,work,r)
        return e,packets,work,r
    def test_actual_transport_stops_after_test_without_model_final_echo(self):
        e,p,w,r=self.run_transport();self.assertTrue(r['development_passed']);self.assertFalse(r['model_final_requested']);self.assertEqual(len(p),3)
        self.assertTrue(all(len(packet['messages'])==2 for packet in p));self.assertTrue((w/'turn-3/request-state.json').is_file());self.assertTrue((w/'turn-3/verified-usage.json').is_file())
    def test_transport_allows_one_repair_and_preserves_first_failure(self):
        e,p,w,r=self.run_transport('repair');self.assertEqual(len(p),5);self.assertEqual(e.edits,2);self.assertFalse(e.development_reports[0]['result']['passed']);self.assertTrue(r['development_passed'])
    def test_text_instead_of_native_call_is_rejected_before_source_release(self):
        with self.assertRaises(ValueError):self.run_transport('text')
    def test_partial_bundle_gets_no_extra_completion_or_submission(self):
        e=self.episode();packets=[];work=self.root/'transport';work.mkdir()
        with patch.object(lab.sp,'Popen',side_effect=self.transport(e,packets,'partial')),patch.object(lab.old,'effective_sampler'):
            with self.assertRaises(ValueError):lab.run_model(SimpleNamespace(guard=self.controller.check,wait=lambda *a:None),'client',e,work,{})
        self.assertEqual(len(packets),2);self.assertEqual(e.edits,0)
    def test_missing_prompt_usage_blocks_before_native_dispatch(self):
        with self.assertRaises(ValueError):self.run_transport('usage')
    def job(self,kind='pass'):
        work=self.root/'job';work.mkdir();outer=self
        class Controller(self.Controller):
            def close(self):
                super().close()
                if kind=='cleanup':raise ValueError('PRIVATE_SENTINEL')
            def verify_mobile(self,label,gate,private=False):
                r=super().verify_mobile(label,gate,private)
                if kind=='private' and label=='final-independent':r['passed']=False;r['groups'][0]['passed']=False
                return r
        def model(session,client,e,work,r):
            outer.prepare(e)
            if kind=='repair':outer.submit_test(e,lab.task.mutations()['unsafe-build'])
            outer.submit_test(e,lab.task.reference());r.update(episode_completed=True,development_passed=True,terminal_receipt=terminal_receipt(e))
            d=work/'turn-1';d.mkdir();(d/'request.json').write_text('{}');(d/'response.json').write_text(json.dumps({} if kind=='usage' else {'usage':{'prompt_tokens':1000,'completion_tokens':100}}))
        controls=lab.controls if kind!='controls' else lambda *a:(_ for _ in ()).throw(ValueError('bad packet control'))
        with patch.object(lab,'Benchmark',Controller),patch.object(lab,'controls',side_effect=controls),patch.object(lab,'run_model',side_effect=model),patch.object(lab,'ready_engine',return_value='client') as engine,patch.object(lab,'bind_integration',side_effect=ValueError('changed') if kind=='guard' else None,return_value={}),patch.object(lab.old.acquisition,'guard'):
            r=lab.evaluate(self.root,work,{})
        for key in ('model_qualified','candidate_qualified','automatic_coding_enabled','worker_connected','production_services_changed','real_native_files_modified','repository_files_edited'):self.assertFalse(r[key])
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(r));return r,engine.call_count
    def test_trial_counts_actual_work_separately_and_finalizes_after_guards(self):
        r,_=self.job();self.assertTrue(r['passed']);self.assertEqual(r['controlled_execution_counts'],{'snapshots':5,'parses':0,'behavioral':5,'independent':2})
        self.assertEqual(r['actual_model_execution_counts'],{'snapshots':2,'parses':0,'behavioral':2,'independent':1});self.assertEqual(r['status'],'awaiting_review');self.assertTrue(r['terminal_receipt']['acceptance_finalized'])
        self.assertEqual(set(r['final_source_sha256']),set(PATHS));self.assertEqual(r['final_bundle_sha256'],r['terminal_receipt']['bundle_sha256'])
    def test_repaired_success_remains_distinct_from_first_submission_pass(self):
        r,_=self.job('repair');self.assertTrue(r['passed']);self.assertFalse(r['first_submission_development_passed']);self.assertEqual(r['repairs_used'],1)
    def test_cleanup_failure_blocks_finalization(self):
        r,_=self.job('cleanup');self.assertFalse(r['passed']);self.assertFalse(r['terminal_receipt']['acceptance_finalized'])
    def test_private_failure_blocks_trial(self):self.assertFalse(self.job('private')[0]['passed'])
    def test_final_guard_failure_blocks_trial(self):self.assertFalse(self.job('guard')[0]['passed'])
    def test_no_usage_is_not_a_model_pass(self):self.assertFalse(self.job('usage')[0]['passed'])
    def test_failed_packet_controls_stop_before_model_load(self):
        r,count=self.job('controls');self.assertFalse(r['passed']);self.assertEqual(count,0)
    def test_bad_integration_hash_stops_before_nested_reads(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.previous,'bind_component') as prior:
            with self.assertRaises(ValueError):lab.bind_integration(self.root)
            prior.assert_not_called()
    def integration_fixture(self):
        work=self.root/'integration';work.mkdir()
        class Controller(self.Controller):
            def verify_mobile(self,label,gate,private=False):
                report=super().verify_mobile(label,gate,private);directory=self.work/label;directory.mkdir()
                (directory/'host-verification.json').write_text(json.dumps(report));return report
        with patch.object(lab.previous,'Benchmark',Controller),patch.object(lab.previous,'bind_component',return_value={}),patch.object(lab.old.acquisition,'guard'):
            r=lab.previous.evaluate(self.root,work,{})
        self.assertTrue(r['passed']);return work,r,(work/'manifest.json').read_bytes()
    def test_integration_binds_reference_sources_private_reports_and_histories(self):
        work,r,raw=self.integration_fixture();reader=lab.old.reuse.read_artifact
        def read(root,n):return raw if n==lab.PATH else reader(work if root == (self.root/lab.PATH).parent else root,n)
        with patch.object(lab,'SHA',lab.old.sha(raw)),patch.object(lab,'PROFILE_SHA',r['profile_sha256']),patch.object(lab.previous,'bind_component',return_value={}),patch.object(lab.old.reuse,'read_artifact',side_effect=read):
            self.assertEqual(lab.bind_integration(self.root)['scoped_paths'],list(PATHS))
            p=work/'control-helper-repair-revision-2/source'/PATHS[1];p.write_text('tampered')
            with self.assertRaises(ValueError):lab.bind_integration(self.root)
    def test_prior_controlled_work_cannot_be_relabelled_as_model_or_unclean(self):
        work,r,raw=self.integration_fixture();reader=lab.old.reuse.read_artifact;box=[raw]
        def read(root,n):return box[0] if n==lab.PATH else reader(work if root == (self.root/lab.PATH).parent else root,n)
        with patch.object(lab,'PROFILE_SHA',r['profile_sha256']),patch.object(lab.previous,'bind_component',return_value={}),patch.object(lab.old.reuse,'read_artifact',side_effect=read):
            for key,value in (('models_evaluated',True),('owned_containers_cleaned',False),('controlled_native_calls',11),('passed',1)):
                box[0]=json.dumps({**r,key:value}).encode()
                with patch.object(lab,'SHA',lab.old.sha(box[0])):
                    with self.assertRaises(ValueError):lab.bind_integration(self.root)
    def test_durable_marker_preserves_100_and_does_not_repeat_trial(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        prior=self.root/'coder-tools/coder-100-once';prior.write_text('preserved')
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_integration',return_value={}),patch.object(lab.old.compatibility,'read_acquisition'),patch.object(lab.old.compatibility,'verify_images'),patch.object(lab,'evaluate',return_value={'passed':True}) as run:
            with patch('sys.argv',['trial','--base',str(self.root)]):
                lab.main()
                with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(prior.read_text(),'preserved')

if __name__=='__main__':unittest.main()
