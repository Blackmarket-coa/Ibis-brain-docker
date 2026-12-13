import copy
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import qualify_repo_native as lab
from repo_update_episode import UpdateTool,UpdateEpisode,terminal_receipt,independent
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME
import test_repo_update as fixture


class RepositoryNativeTests(unittest.TestCase):
    def setUp(self):
        f=fixture.RepositoryUpdateTests();f.setUp();self.addCleanup(f.doCleanups);self.f=f;self.root=f.root
        self.Controller=f.Controller;self.controller=self.Controller(self.root,self.root)
        self.tool=UpdateTool(self.controller,'a'*64)
    def episode(self):return UpdateEpisode(self.controller,self.tool,'agent',lab.task.source().decode())
    def prepare(self,e):e.dispatch(READ,{'snapshot_id':e.sid});e.dispatch(NAME,{'snapshot_id':e.sid})
    def submit(self,e,source):e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'source':source});e.dispatch(NAME,{'snapshot_id':e.sid})
    def test_fixed_nested_path_schemas_and_raw_initial_bytes(self):
        e=self.episode();self.assertEqual(e.source.encode(),lab.task.source());wire=json.dumps(e.tools())
        self.assertIn(lab.task.TARGET,wire);self.assertNotIn('fresh-cache.mjs',wire)
        self.prepare(e);schema=e.tools()[0]['function']['parameters'];self.assertEqual(schema['properties']['parent_snapshot_id']['enum'],[e.sid])
        self.assertEqual(set(schema['properties']),{'parent_snapshot_id','source'})
    def test_native_reference_passes_public_and_private_without_parse_claim(self):
        e=self.episode();self.prepare(e);self.assertFalse(e.last['passed']);self.assertNotIn('syntax',e.last)
        self.submit(e,lab.task.REFERENCE);final,result=independent(self.controller,e,terminal_receipt(e),'private')
        self.assertTrue(final['independent_passed']);self.assertTrue(lab.task.complete(result,True));self.assertEqual(self.tool.parse_executions,0)
    def test_stale_noop_extra_path_and_oversized_submissions_do_not_publish(self):
        e=self.episode();self.prepare(e);sid=e.sid
        for args in ({'parent_snapshot_id':'0'*64,'source':lab.task.REFERENCE}, {'parent_snapshot_id':sid,'source':e.source},
                     {'parent_snapshot_id':sid,'source':lab.task.REFERENCE,'filename':'other'}, {'parent_snapshot_id':sid,'source':'x'*4001}):
            with self.assertRaises(ValueError):e.dispatch(SUBMIT,args)
            self.assertEqual(e.sid,sid);self.assertEqual(e.edits,0)
    def test_cache_is_defensive_and_spent_snapshot_cannot_repeat(self):
        e=self.episode();self.prepare(e);before=self.tool.executions
        result=self.tool.invoke({'snapshot_id':e.sid});result['passed']=True
        self.assertFalse(self.tool.invoke({'snapshot_id':e.sid})['passed']);self.assertEqual(self.tool.executions,before)
        del self.tool.cache[e.sid]
        with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
    def test_two_tested_failures_end_without_private_execution(self):
        e=self.episode();self.prepare(e)
        for i in range(2):self.submit(e,lab.task.MUTATIONS['continue-after-build']+'\n# '+str(i)+'\n')
        before=self.controller.counts['independent'];final,result=independent(self.controller,e,terminal_receipt(e),'private')
        self.assertFalse(final['development_passed']);self.assertIsNone(result);self.assertEqual(self.controller.counts['independent'],before)
    def test_secret_scan_denial_preserves_parent_and_edit_budget(self):
        e=self.episode();self.prepare(e);sid=e.sid;self.controller.scan_hook=lambda *a:{'exit_code':1,'findings':[{}]}
        # SourceGate uses tools.scan from this fixture; change that callable directly.
        self.controller.tools.scan=lambda *a:{'exit_code':1,'findings':[{}]}
        with self.assertRaises(ValueError):e.dispatch(SUBMIT,{'parent_snapshot_id':sid,'source':lab.task.REFERENCE})
        self.assertEqual(e.edits,0);self.assertEqual(e.sid,sid)
    def test_revocation_removes_cached_context(self):
        e=self.episode();self.prepare(e);policy=json.loads(e.gate.policy_file.read_text());policy['active']=False;e.gate.policy_file.write_text(json.dumps(policy))
        with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
        self.assertNotIn(e.sid,self.tool.cache)
    def test_private_revocation_blocks_terminal_release(self):
        e=self.episode();self.prepare(e);self.submit(e,lab.task.REFERENCE);receipt=terminal_receipt(e);original=self.controller.verify_update
        def revoke(*args,**kwargs):
            result=original(*args,**kwargs);policy=json.loads(e.gate.policy_file.read_text());policy['active']=False;e.gate.policy_file.write_text(json.dumps(policy));return result
        with patch.object(self.controller,'verify_update',side_effect=revoke):
            with self.assertRaises(ValueError):independent(self.controller,e,receipt,'private')
    def test_controlled_native_one_edit_and_behavior_repair_are_real_shell_checks(self):
        r=lab.controls(self.controller,self.tool,self.root)
        self.assertTrue(r['passed']);self.assertEqual(self.tool.executions,5);self.assertEqual(self.tool.parse_executions,0)
        self.assertEqual(self.controller.counts,{'public':5,'independent':2})
    def transport(self,e,packets,mode='pass'):
        real=lab.sp.Popen
        def popen(args,**kwargs):
            if args[0]!='docker':return real(args,**kwargs)
            packet=json.load(kwargs['stdin']);packets.append(packet);allowed=e.available();ident=str(len(packets))
            if mode=='text':choice={'finish_reason':'stop','message':{'role':'assistant','content':'Done'}}
            elif READ in allowed:
                choice=lab.native(READ,{'snapshot_id':e.sid},'read-'+ident)
                choice['message']['tool_calls']+=lab.native(NAME,{'snapshot_id':e.sid},'test-'+ident)['message']['tool_calls']
            elif SUBMIT in allowed:
                source=lab.task.MUTATIONS['continue-after-build'] if mode=='repair' and not e.edits else lab.task.REFERENCE
                choice=lab.native(SUBMIT,{'parent_snapshot_id':e.sid,'source':source},'submit-'+ident)
            else:choice=lab.native(NAME,{'snapshot_id':e.sid},'test-'+ident)
            kwargs['stdout'].write(json.dumps({'choices':[choice],'usage':{'completion_tokens':100}}).encode());kwargs['stdout'].flush();return SimpleNamespace(poll=lambda:0)
        return popen
    def test_transport_ends_after_native_test_without_final_or_private_feedback(self):
        e=self.episode();packets=[];work=self.root/'transport';work.mkdir();r={}
        with patch.object(lab.sp,'Popen',side_effect=self.transport(e,packets)),patch.object(lab.old,'effective_sampler'):
            lab.run_model(SimpleNamespace(guard=self.controller.check,wait=lambda *a:None),'client',e,work,r)
        self.assertEqual([p['max_tokens'] for p in packets],[768,3072,768]);self.assertTrue(r['development_passed']);self.assertFalse(r['model_final_requested'])
        wire=json.dumps(packets)
        for group in lab.task.PRIVATE_GROUPS:self.assertNotIn(group,wire)
        self.assertNotIn(lab.task.REFERENCE,packets[0]['messages'][0]['content'])
    def test_transport_limits_repair_and_records_first_failure(self):
        e=self.episode();packets=[];work=self.root/'transport';work.mkdir();r={}
        with patch.object(lab.sp,'Popen',side_effect=self.transport(e,packets,'repair')),patch.object(lab.old,'effective_sampler'):
            lab.run_model(SimpleNamespace(guard=self.controller.check,wait=lambda *a:None),'client',e,work,r)
        self.assertEqual(len(packets),5);self.assertEqual(e.edits,2);self.assertFalse(e.development_reports[0]['result']['passed'])
    def test_text_response_cannot_replace_required_native_work(self):
        e=self.episode();work=self.root/'transport';work.mkdir()
        with patch.object(lab.sp,'Popen',side_effect=self.transport(e,[],'text')),patch.object(lab.old,'effective_sampler'):
            with self.assertRaises(ValueError):lab.run_model(SimpleNamespace(guard=self.controller.check,wait=lambda *a:None),'client',e,work,{})
        self.assertFalse(e.read);self.assertEqual(e.edits,0)
    def job(self,kind='pass'):
        work=self.root/'job';work.mkdir();outer=self
        class Controller(self.Controller):
            def close(self):
                super().close()
                if kind=='cleanup':raise ValueError('PRIVATE_SENTINEL')
            def verify_update(self,label,gate,private=False):
                r=super().verify_update(label,gate,private)
                if kind=='private' and label=='final-independent':r['passed']=False;r['groups'][0]['passed']=False
                return r
        def model(session,client,e,work,r):
            outer.prepare(e);outer.submit(e,lab.task.REFERENCE)
            r.update(episode_completed=True,development_passed=True,terminal_receipt=terminal_receipt(e))
            d=work/'turn-1';d.mkdir();(d/'request.json').write_text('{}');(d/'response.json').write_text(json.dumps({'usage':{'completion_tokens':100}}))
        with patch.object(lab,'Benchmark',Controller),patch.object(lab,'run_model',side_effect=model),patch.object(lab,'ready_engine',return_value='client'),patch.object(lab,'bind_component',side_effect=ValueError('changed') if kind=='guard' else None,return_value={}),patch.object(lab.old.acquisition,'guard'):
            r=lab.evaluate(self.root,work,{})
        for key in ('model_qualified','candidate_qualified','automatic_coding_enabled','worker_connected','production_services_changed','real_docker_compose_executed','repository_files_edited'):self.assertFalse(r[key])
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(r));return r
    def test_trial_counts_separate_actual_work_and_finalize_after_cleanup(self):
        r=self.job();self.assertTrue(r['passed']);self.assertEqual(r['controlled_execution_counts'],{'snapshots':5,'parses':0,'behavioral':5,'independent':2})
        self.assertEqual(r['actual_model_execution_counts'],{'snapshots':2,'parses':0,'behavioral':2,'independent':1});self.assertEqual(r['status'],'awaiting_review');self.assertTrue(r['terminal_receipt']['acceptance_finalized'])
    def test_cleanup_failure_blocks_finalization(self):
        r=self.job('cleanup');self.assertFalse(r['passed']);self.assertFalse(r['terminal_receipt']['acceptance_finalized'])
    def test_private_failure_blocks_finalization(self):self.assertFalse(self.job('private')['passed'])
    def test_guard_failure_blocks_finalization(self):self.assertFalse(self.job('guard')['passed'])
    def test_bad_component_hash_stops_before_nested_reads(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.previous,'bind_previous') as prior:
            with self.assertRaises(ValueError):lab.bind_component(self.root)
            prior.assert_not_called()
    def component_fixture(self):
        frozen=lab.previous.snapshot();binding={};origin={'revision':lab.task.REVISION,'git_blob':lab.task.BLOB,'source_sha256':lab.task.SOURCE_SHA}
        profile=lab.old.sha(json.dumps({'files':frozen,'repository_source':origin,'previous_episode_binding':binding},sort_keys=True).encode())
        r={'stage':'real-repository-update-controls-97','passed':True,'component_qualified':True,'models_evaluated':False,
            'model_requests_started':0,'model_generations':0,'repository_files_edited':False,'historical_attempt_changed':False,
            'model_qualified':False,'candidate_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
            'production_services_changed':False,'real_docker_compose_executed':False,'owned_containers_cleaned':True,
            'status':'offline_repository_task_controls_only','source_sha256':frozen,'repository_source':origin,'previous_episode_binding':binding,
            'profile_sha256':profile,'task_contract_sha256':lab.CONTRACT_SHA,'shell_runtime_image':lab.previous.runtime.IMAGE,
            'shell_scratch_tmpfs':lab.previous.runtime.SCRATCH+':'+lab.previous.runtime.SCRATCH_OPTIONS,
            'actual_execution_counts':{'public':8,'independent':8},'controls':{'public':{},'independent':{},'intended_mutations_rejected':True}}
        blobs={}
        for private,field,prefix in ((False,'public','public'),(True,'independent','private')):
            for label in ('original','original-lf-diagnostic','reference',*lab.task.MUTATIONS):
                report={'passed':label=='reference','runtime_exit':0,'assertions':1,'groups':[{'name':n,'passed':label=='reference'} for n in sorted(lab.task.PRIVATE_GROUPS if private else lab.task.GROUPS)]}
                r['controls'][field][label]=report;blobs[f'{prefix}-{label}/host-verification.json']=json.dumps(report).encode()
        r['files']={n:lab.old.sha(v) for n,v in blobs.items()};blobs[lab.PATH]=json.dumps(r).encode();return blobs,r,origin,profile
    def test_component_binds_all_sixteen_raw_host_reports_and_profile(self):
        blobs,r,origin,profile=self.component_fixture();reader=lab.old.reuse.read_artifact
        with patch.object(lab,'SHA',lab.old.sha(blobs[lab.PATH])),patch.object(lab,'PROFILE_SHA',profile),patch.object(lab.previous,'bind_previous',return_value={}),patch.object(lab.task,'origin',return_value=origin),patch.object(lab.old.reuse,'read_artifact',side_effect=lambda root,n:blobs[n] if n in blobs else reader(root,n)):
            self.assertEqual(lab.bind_component(self.root)['profile_sha256'],profile)
            blobs['private-reference/host-verification.json']+=b' '
            with self.assertRaises(ValueError):lab.bind_component(self.root)
    def test_component_rejects_contradictory_flags_and_changed_scratch(self):
        blobs,r,origin,profile=self.component_fixture();reader=lab.old.reuse.read_artifact
        with patch.object(lab,'PROFILE_SHA',profile),patch.object(lab.previous,'bind_previous',return_value={}),patch.object(lab.task,'origin',return_value=origin),patch.object(lab.old.reuse,'read_artifact',side_effect=lambda root,n:blobs[n] if n in blobs else reader(root,n)):
            for key,value in (('models_evaluated',True),('owned_containers_cleaned',False),('passed',1),('shell_scratch_tmpfs','/tmp:rw,exec')):
                changed={**r,key:value};blobs[lab.PATH]=json.dumps(changed).encode()
                with patch.object(lab,'SHA',lab.old.sha(blobs[lab.PATH])):
                    with self.assertRaises(ValueError):lab.bind_component(self.root)
    def test_failed_native_controls_block_before_model_load(self):
        work=self.root/'job';work.mkdir()
        with patch.object(lab,'Benchmark',self.Controller),patch.object(lab,'controls',side_effect=ValueError('control failed')),patch.object(lab,'ready_engine') as engine,patch.object(lab,'bind_component',return_value={}),patch.object(lab.old.acquisition,'guard'):
            result=lab.evaluate(self.root,work,{})
        self.assertFalse(result['passed']);engine.assert_not_called();self.assertEqual(result['model_requests_started'],0)
    def test_incomplete_runtime_observation_is_not_cached_as_a_behavioral_failure(self):
        e=self.episode()
        with patch.object(self.controller,'verify_update',return_value={'passed':False}):
            with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
        self.assertNotIn(e.sid,self.tool.cache)
        with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
    def test_durable_marker_never_resets_component_or_repeats_trial(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        prior=self.root/'coder-tools/coder-97-once';prior.write_text('preserved')
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_component',return_value={}),patch.object(lab.old.compatibility,'read_acquisition'),patch.object(lab.old.compatibility,'verify_images'),patch.object(lab.previous.runtime,'verify_image'),patch.object(lab,'evaluate',return_value={'passed':True}) as run:
            with patch('sys.argv',['trial','--base',str(self.root)]):
                lab.main()
                with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(prior.read_text(),'preserved')

if __name__=='__main__':unittest.main()
