import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch
import qualify_required_episode as lab
from required_tool_policy import tool_policy,require_native_choice,RequiredCallMissing
import test_model_diagnostics as fixtures

class RequiredEpisodeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
    def stopped(self,sid='a'*64):
        return {'finish_reason':'stop','message':{'role':'assistant','content':'```json\n'+json.dumps({'snapshot_id':sid,'passed':False,'runtime_failure':True,'failed_groups':[]})+'\n```'}}
    def phase(self,names):
        return SimpleNamespace(available=lambda:names,tools=lambda:[{'type':'function','function':{'name':n}} for n in names])
    def test_each_mandatory_phase_requires_only_current_authorized_tool(self):
        for name in ('read_source','run_acceptance','submit_candidate'):
            p=tool_policy(self.phase([name]));self.assertEqual(p['tool_choice'],{'type':'function','function':{'name':name}})
            with self.assertRaises(RequiredCallMissing):require_native_choice(self.stopped(),[name])
        self.assertEqual(tool_policy(self.phase(['read_source','run_acceptance']))['tool_choice'],'required')
        self.assertEqual(tool_policy(self.phase([])),{});require_native_choice(self.stopped(),[])
    def test_unknown_widened_or_mismatched_tool_authority_is_rejected(self):
        for names in (['shell'],['submit_candidate','run_acceptance'],['read_source','read_source']):
            with self.assertRaises(ValueError):tool_policy(self.phase(names))
        with self.assertRaises(ValueError):tool_policy(SimpleNamespace(available=lambda:['read_source'],tools=lambda:[]))
    def test_policy_does_not_fabricate_calls_or_treat_markup_as_native(self):
        for content in ('<tool_call>submit_candidate</tool_call>','{}',''):
            with self.assertRaises(RequiredCallMissing):require_native_choice({'finish_reason':'stop','message':{'content':content}},['submit_candidate'])
        choice={'finish_reason':'tool_calls','message':{'tool_calls':[{'function':{'name':'unapproved'}}]}}
        require_native_choice(choice,['submit_candidate']) # Dispatcher must still reject the unapproved name.
    def model_fixture(self):
        f=fixtures.ModelDiagnosticTests();f.setUp();self.addCleanup(f.doCleanups);return f
    def test_transport_requests_required_then_exact_names_then_final_without_tools(self):
        f=self.model_fixture();work=f.root/'required';work.mkdir();packets=[];r={}
        with patch.object(lab.sp,'Popen',side_effect=f.process(packets)),patch.object(lab.old,'effective_sampler'):
            lab.run_model(SimpleNamespace(guard=f.controller.check,wait=lambda *a:None),'client',f.episode,work,r)
        self.assertTrue(r['episode_completed']);self.assertTrue(r['development_passed'])
        self.assertEqual(packets[0]['tool_choice'],'required')
        self.assertEqual(packets[1]['tool_choice'],{'type':'function','function':{'name':'submit_candidate'}})
        self.assertEqual(packets[2]['tool_choice'],{'type':'function','function':{'name':'run_acceptance'}})
        self.assertNotIn('tools',packets[3]);self.assertNotIn('tool_choice',packets[3])
        self.assertEqual([p['max_tokens'] for p in packets],[768,3072,768,768]);self.assertEqual(f.episode.edits,1)
    def test_engine_ignoring_required_choice_stops_without_retry_or_edit(self):
        f=self.model_fixture();work=f.root/'ignored';work.mkdir();packets=[];base=f.process(packets)
        def popen(args,**kwargs):
            if args[0]=='docker' and f.episode.available()==['submit_candidate']:
                packet=json.load(kwargs['stdin']);packets.append(packet)
                kwargs['stdout'].write(json.dumps(f.reply(self.stopped(f.episode.sid))).encode());kwargs['stdout'].flush()
                return SimpleNamespace(poll=lambda:0)
            return base(args,**kwargs)
        r={}
        with patch.object(lab.sp,'Popen',side_effect=popen),patch.object(lab.old,'effective_sampler'):
            with self.assertRaises(RequiredCallMissing):lab.run_model(SimpleNamespace(guard=f.controller.check,wait=lambda *a:None),'client',f.episode,work,r)
        self.assertEqual(len(packets),2);self.assertEqual(f.episode.edits,0);self.assertEqual(r['failure']['phase'],'model_request')
    def test_saved_premature_final_offline_controls_do_not_infer_engine_support(self):
        r=lab.controls(self.stopped());self.assertTrue(r['saved_premature_final_rejected']);self.assertFalse(r['models_evaluated'])
        self.assertIn('not yet established',r['scope'])
    def failed_fixture(self):
        sid='a'*64;feedback={'result':{'failure_code':'candidate_syntax_invalid','syntax':{'line':64,'source_sha256':lab.integration.component.SOURCE_SHA}},'allowed_next':['submit_candidate'],'current_snapshot_id':sid}
        r={'stage':'actual-native-diagnostic-continuation-84','passed':False,'models_evaluated':True,'model_requests_started':3,
            'model_responses_with_usage':3,'submissions_started':0,'repairs_used':0,'actual_parse_executions':1,'actual_behavioral_executions':0,
            'owned_containers_cleaned':True,'error_type':'ValueError','source_sha256':lab.previous.snapshot(),'integration_binding':{},
            'failure':{'phase':'development_tests','turn':3,'submission':None,'code':'phase_failed'},'files':{}}
        blobs={'tool-history.json':json.dumps([{'tool':'run_acceptance','result':feedback}]).encode(),
            'turn-3/response.json':json.dumps({'choices':[self.stopped(sid)]}).encode(),
            'turn-3/request.json':json.dumps({'tool_choice':'auto','tools':[{'function':{'name':'submit_candidate'}}]}).encode(),
            'candidate.patch':b''}
        r['files']={n:lab.old.sha(v) for n,v in blobs.items()};blobs[lab.PATH]=json.dumps(r).encode();return blobs
    def test_exact_failed_receipt_response_feedback_and_no_diff_are_bound(self):
        blobs=self.failed_fixture();reader=lab.old.reuse.read_artifact
        def read(root,name):return blobs[name] if name in blobs else reader(root,name)
        with patch.object(lab,'SHA',lab.old.sha(blobs[lab.PATH])),patch.object(lab.previous,'bind_integration',return_value={}),patch.object(lab.old.reuse,'read_artifact',side_effect=read):
            binding,choice=lab.bind_failed(self.root);self.assertEqual(binding['sha256'],lab.old.sha(blobs[lab.PATH]));self.assertEqual(choice['finish_reason'],'stop')
            blobs['candidate.patch']=b'edited'
            with self.assertRaises(ValueError):lab.bind_failed(self.root)
    def test_wrong_failed_receipt_hash_rejects_before_prior_chain(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.previous,'bind_integration') as chain:
            with self.assertRaises(ValueError):lab.bind_failed(self.root)
            chain.assert_not_called()
    def test_offline_controls_need_no_engine_source_release_or_model_call(self):
        binding={'integration_binding':{}};work=self.root/'offline';work.mkdir()
        with patch.object(lab,'bind_failed',return_value=(binding,self.stopped())),patch.object(lab.old.acquisition,'guard'),patch.object(lab,'ready_engine') as engine,patch.object(lab,'run_model') as model:
            r=lab.evaluate(self.root,work,binding,False,self.stopped())
            engine.assert_not_called();model.assert_not_called()
        self.assertTrue(r['passed']);self.assertTrue(r['tool_policy_controls_passed']);self.assertFalse(r['models_evaluated']);self.assertEqual(r['status'],'component_only')
    def test_combined_actual_mode_requires_real_usage_and_both_acceptance_results(self):
        f=self.model_fixture();work=f.root/'combined';work.mkdir();binding={'integration_binding':{'profile_sha256':'a'*64}}
        def run(session,client,e,work,r):
            e.dispatch('read_source',{'snapshot_id':e.sid});e.dispatch('run_acceptance',{'snapshot_id':e.sid})
            e.dispatch('submit_candidate',{'parent_snapshot_id':e.sid,'source':lab.old.task.REFERENCE});e.dispatch('run_acceptance',{'snapshot_id':e.sid})
            e.finish({'finish_reason':'stop','message':{'role':'assistant','content':json.dumps({'snapshot_id':e.sid,'passed':True,'runtime_failure':False,'failed_groups':[]})}})
            r.update(episode_completed=True,development_passed=True)
            directory=work/'turn-1';directory.mkdir();(directory/'request.json').write_text('{}');(directory/'response.json').write_text(json.dumps({'usage':{'completion_tokens':10}}))
        with patch.object(lab,'Benchmark',f.Controller),patch.object(lab.integration.component,'bind_saved',return_value=(f.broken,{})),patch.object(lab,'ready_engine',return_value='client'),\
             patch.object(lab,'run_model',side_effect=run) as model,patch.object(lab,'bind_failed',return_value=(binding,self.stopped())),patch.object(lab.old.acquisition,'guard'):
            r=lab.evaluate(f.root,work,binding,True,self.stopped())
        self.assertTrue(r['passed']);self.assertTrue(r['models_evaluated']);self.assertEqual(model.call_count,1)
        self.assertFalse(r['model_qualified']);self.assertFalse(r['automatic_coding_enabled'])
    def test_required_call_violation_is_explicit_and_never_retried(self):
        f=self.model_fixture();work=f.root/'violation';work.mkdir();binding={'integration_binding':{'profile_sha256':'a'*64}}
        with patch.object(lab,'Benchmark',f.Controller),patch.object(lab.integration.component,'bind_saved',return_value=(f.broken,{})),patch.object(lab,'ready_engine',return_value='client'),\
             patch.object(lab,'run_model',side_effect=RequiredCallMissing('ignored')) as model,patch.object(lab,'bind_failed',return_value=(binding,self.stopped())),patch.object(lab.old.acquisition,'guard'):
            r=lab.evaluate(f.root,work,binding,True,self.stopped())
        self.assertFalse(r['passed']);self.assertEqual(r['policy_failure_code'],'required_native_call_missing');self.assertEqual(model.call_count,1)
    def test_separate_85_86_markers_preserve_all_prior_attempts(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        previous=self.root/'coder-tools/coder-84-once';previous.write_text('preserved')
        binding={'integration_binding':{}}
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_failed',return_value=(binding,self.stopped())),patch.object(lab,'evaluate',return_value={'passed':True}) as run,patch.object(lab.old.compatibility,'read_acquisition'),patch.object(lab.old.compatibility,'verify_images'):
            for flag in ([],['--with-model']):
                with patch('sys.argv',['required','--base',str(self.root)]+flag):
                    lab.main()
                    with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,2)
        self.assertEqual(previous.read_text(),'preserved')

if __name__=='__main__':unittest.main()
