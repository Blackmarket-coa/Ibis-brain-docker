import copy
import json
from pathlib import Path
import subprocess as sp
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import qualify_plan_native as lab
from plan_native_episode import PlanEpisode,PlanTool,syntax,independent,candidate
from host_terminal import terminal_receipt
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME
import test_fresh_plan as fixture


class PlanNativeTests(unittest.TestCase):
    def setUp(self):
        f=fixture.FreshPlanTests();f.setUp();self.addCleanup(f.doCleanups);self.f=f;self.root=f.root;outer=self
        class Controller(f.Controller):
            def __init__(self,base,work):
                super().__init__(base,work);self.plan_parser=work/'plan-syntax.mjs';self.plan_parser.write_bytes((lab.ROOT/'plan-syntax.mjs').read_bytes())
            def parse_plan(self,label,gate,source):
                gate.current();gate.verify_copy();return outer.parse(source)
        self.Controller=Controller;self.controller=Controller(self.root,self.root);self.tool=PlanTool(self.controller,'a'*64)
    def parse(self,source):
        with tempfile.TemporaryDirectory(dir=self.root) as folder:
            path=Path(folder)/lab.task.NAME;path.write_text(source)
            worker=(lab.ROOT/'plan-syntax.mjs').read_text().replace("'/candidate/fresh-plan.mjs'",json.dumps(str(path)))
            p=sp.run(['node','--experimental-vm-modules','--input-type=module','-e',worker],capture_output=True,timeout=5)
            self.assertEqual(p.returncode,0,p.stderr);return syntax(p.stdout,source)
    def episode(self):return PlanEpisode(self.controller,self.tool,'agent',lab.task.BASELINE)
    def prepare(self,e):e.dispatch(READ,{'snapshot_id':e.sid});e.dispatch(NAME,{'snapshot_id':e.sid})
    def submit(self,e,source):e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'source':source});e.dispatch(NAME,{'snapshot_id':e.sid})
    def test_fixed_filename_scope_and_schemas_do_not_inherit_cache_authority(self):
        e=self.episode();packet=json.dumps(e.tools());self.assertIn('fresh-plan.mjs',packet);self.assertNotIn('fresh-cache.mjs',packet)
        wrong=self.controller.gate('wrong-file',{'fresh-cache.mjs':lab.task.BASELINE})
        with self.assertRaises(ValueError):self.tool.add(wrong)
        self.prepare(e);schema=e.tools()[0]['function']['parameters'];self.assertEqual(schema['properties']['parent_snapshot_id']['enum'],[e.sid])
        self.assertEqual(set(schema['properties']),{'parent_snapshot_id','source'})
    def test_reference_native_submission_and_private_check_pass(self):
        e=self.episode();self.prepare(e);self.assertFalse(e.last['passed']);self.assertEqual(e.last['kind'],'behavioral')
        self.submit(e,lab.task.REFERENCE);r=terminal_receipt(e);final,private=independent(self.controller,e,r,'private')
        self.assertTrue(final['independent_passed']);self.assertTrue(lab.task.complete(private,True));self.assertEqual(e.edits,1)
        self.assertEqual(self.tool.behavioral_executions,2)
    def test_real_parser_source_window_uses_planner_path_and_never_evaluates_source(self):
        r=self.parse('const x=1; let x=2;');self.assertEqual(r['identifier'],'x');self.assertEqual(r['path'],lab.task.NAME)
        for source in ('while(true){}','throw new Error("SENTINEL")'):
            r=self.parse(source);self.assertTrue(r['syntax_valid']);self.assertEqual(r['context'],[])
    def test_invalid_syntax_skips_behavior_and_does_not_spend_extra_generation(self):
        e=self.episode();self.prepare(e);before=self.tool.behavioral_executions
        self.submit(e,'export function planTasks( {');self.assertEqual(self.tool.behavioral_executions,before)
        self.assertEqual(e.last['failure_code'],'candidate_syntax_invalid');self.assertEqual(e.available(),[SUBMIT])
    def test_two_tested_failures_terminate_truthfully_without_private_acceptance(self):
        e=self.episode();self.prepare(e)
        for i in range(2):self.submit(e,lab.task.BASELINE+'\n// revision '+str(i))
        r=terminal_receipt(e);final,private=independent(self.controller,e,r,'private')
        self.assertFalse(final['development_passed']);self.assertIsNone(private);self.assertEqual(e.available(),[])
    def test_stale_noop_extra_path_and_forbidden_api_submissions_do_not_publish(self):
        e=self.episode();self.prepare(e);sid=e.sid
        for args in ({'parent_snapshot_id':'0'*64,'source':lab.task.REFERENCE},{'parent_snapshot_id':sid,'source':e.source},
                     {'parent_snapshot_id':sid,'source':lab.task.REFERENCE,'filename':'../other'},
                     {'parent_snapshot_id':sid,'source':'process.exit()'},{'parent_snapshot_id':sid,'source':'x'*4001}):
            with self.assertRaises(ValueError):e.dispatch(SUBMIT,args)
            self.assertEqual(e.sid,sid);self.assertEqual(e.edits,0)
    def test_child_secret_denial_preserves_parent_and_submission_count(self):
        e=self.episode();self.prepare(e);sid=e.sid;self.controller.scan_hook=lambda *a:{'exit_code':1,'findings':[{}]}
        with self.assertRaises(ValueError):e.dispatch(SUBMIT,{'parent_snapshot_id':sid,'source':lab.task.REFERENCE})
        self.assertEqual(e.sid,sid);self.assertEqual(e.edits,0)
    def test_cache_is_defensive_and_spent_missing_cache_cannot_repeat_execution(self):
        e=self.episode();self.prepare(e);before=self.tool.executions
        r=self.tool.invoke({'snapshot_id':e.sid});r['syntax']['path']='FORGED';self.assertEqual(self.tool.invoke({'snapshot_id':e.sid})['syntax']['path'],lab.task.NAME)
        del self.tool.cache[e.sid]
        with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
        self.assertEqual(self.tool.executions,before)
    def test_withdrawal_discards_cached_context(self):
        e=self.episode();self.prepare(e);p=json.loads(e.gate.policy_file.read_text());p['active']=False;e.gate.policy_file.write_text(json.dumps(p))
        with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
        self.assertNotIn(e.sid,self.tool.cache);self.assertIsNone(e.gate.cache)
    def test_forged_parser_metadata_cannot_be_cached_or_retried(self):
        e=self.episode();original=self.controller.parse_plan
        def forged(*a):
            r=original(*a);r['source_sha256']='0'*64;return r
        with patch.object(self.controller,'parse_plan',side_effect=forged):
            with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
        self.assertNotIn(e.sid,self.tool.cache)
        with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
    def test_revocation_during_private_check_blocks_host_terminal_release(self):
        e=self.episode();self.prepare(e);self.submit(e,lab.task.REFERENCE);r=terminal_receipt(e);original=self.controller.verify_plan
        def revoke(label,gate,private=False):
            result=original(label,gate,private);p=json.loads(gate.policy_file.read_text());p['active']=False;gate.policy_file.write_text(json.dumps(p));return result
        with patch.object(self.controller,'verify_plan',side_effect=revoke):
            with self.assertRaises(ValueError):independent(self.controller,e,r,'private')
    def test_new_parser_changes_only_the_fixed_registered_filename(self):
        expected=(lab.ROOT/'syntax-evidence.mjs').read_text().replace('/candidate/fresh-cache.mjs','/candidate/fresh-plan.mjs')
        self.assertEqual((lab.ROOT/'plan-syntax.mjs').read_text(),expected)
    def test_controlled_native_one_edit_and_syntax_repair_use_actual_node_oracles(self):
        r=lab.controls(self.controller,self.tool,self.root);self.assertTrue(r['passed'])
        self.assertEqual((self.tool.executions,self.tool.parse_executions,self.tool.behavioral_executions),(5,5,4))
        self.assertEqual(self.controller.counts['independent'],2);self.assertEqual(r['cases']['syntax-repair']['submissions'],2)
    def transport(self,e,packets,mode='pass'):
        real=lab.sp.Popen
        def popen(args,**kwargs):
            if args[0]!='docker':return real(args,**kwargs)
            p=json.load(kwargs['stdin']);packets.append(p);allowed=e.available();ident=str(len(packets))
            if mode=='text':c={'finish_reason':'stop','message':{'role':'assistant','content':'<tool_call>submit_candidate</tool_call>'}}
            elif READ in allowed:
                c=lab.native(READ,{'snapshot_id':e.sid},'read-'+ident)
                c['message']['tool_calls']+=lab.native(NAME,{'snapshot_id':e.sid},'test-'+ident)['message']['tool_calls']
            elif SUBMIT in allowed:
                source=lab.task.BASELINE+'\n// first failed edit' if mode=='repair' and not e.edits else lab.task.REFERENCE
                c=lab.native(SUBMIT,{'parent_snapshot_id':e.sid,'source':source},'submit-'+ident)
            else:c=lab.native(NAME,{'snapshot_id':e.sid},'test-'+ident)
            kwargs['stdout'].write(json.dumps({'choices':[c],'usage':{'completion_tokens':100}}).encode());kwargs['stdout'].flush();return SimpleNamespace(poll=lambda:0)
        return popen
    def test_live_transport_stops_after_test_without_final_echo_and_keeps_private_context_out(self):
        e=self.episode();packets=[];work=self.root/'transport';work.mkdir();r={}
        with patch.object(lab.sp,'Popen',side_effect=self.transport(e,packets)),patch.object(lab.old,'effective_sampler'):
            lab.run_model(SimpleNamespace(guard=self.controller.check,wait=lambda *a:None),'client',e,work,r)
        self.assertEqual([p['max_tokens'] for p in packets],[768,3072,768]);self.assertTrue(r['development_passed'])
        self.assertTrue(all(lab.task.REFERENCE not in m.get('content','') for m in packets[0]['messages']));self.assertFalse(r['model_final_requested'])
        for group in lab.task.PRIVATE_GROUPS:self.assertNotIn(group,json.dumps(packets))
        self.assertNotIn('fresh-cache.mjs',json.dumps(packets))
    def test_live_transport_allows_only_one_test_informed_repair(self):
        e=self.episode();packets=[];work=self.root/'transport';work.mkdir();r={}
        with patch.object(lab.sp,'Popen',side_effect=self.transport(e,packets,'repair')),patch.object(lab.old,'effective_sampler'):
            lab.run_model(SimpleNamespace(guard=self.controller.check,wait=lambda *a:None),'client',e,work,r)
        self.assertEqual(len(packets),5);self.assertEqual(e.edits,2);self.assertTrue(r['development_passed']);self.assertFalse(e.development_reports[0]['result']['passed'])
    def test_premature_text_is_rejected_before_source_release_or_edits(self):
        e=self.episode();packets=[];work=self.root/'transport';work.mkdir()
        with patch.object(lab.sp,'Popen',side_effect=self.transport(e,packets,'text')),patch.object(lab.old,'effective_sampler'):
            with self.assertRaises(ValueError):lab.run_model(SimpleNamespace(guard=self.controller.check,wait=lambda *a:None),'client',e,work,{})
        self.assertEqual(len(packets),1);self.assertFalse(e.read);self.assertEqual(e.edits,0)
    def job(self,kind='pass'):
        work=self.root/'job';work.mkdir();outer=self
        class Controller(self.Controller):
            def close(self):
                super().close()
                if kind=='cleanup':raise ValueError('PRIVATE_CLEANUP_SENTINEL')
            def verify_plan(self,label,gate,private=False):
                r=super().verify_plan(label,gate,private)
                if kind=='private' and label=='final-independent':r['passed']=False;r['groups'][0]['passed']=False
                return r
        def model(session,client,e,work,r):
            outer.prepare(e)
            if kind=='repair':outer.submit(e,lab.task.BASELINE+'\n// first failure')
            outer.submit(e,lab.task.REFERENCE);receipt=terminal_receipt(e);r.update(episode_completed=True,development_passed=True,terminal_receipt=receipt)
            d=work/'turn-1';d.mkdir();(d/'request.json').write_text('{}');(d/'response.json').write_text(json.dumps({} if kind=='usage' else {'usage':{'completion_tokens':100}}))
        controls=lab.controls if kind!='controls' else lambda *a:(_ for _ in ()).throw(ValueError('bad control'))
        with patch.object(lab,'Benchmark',Controller),patch.object(lab,'controls',side_effect=controls),patch.object(lab,'run_model',side_effect=model) as model_call,patch.object(lab,'ready_engine',return_value='client') as engine,patch.object(lab,'bind_planner',side_effect=ValueError('changed') if kind=='guard' else None,return_value={}),patch.object(lab.old.acquisition,'guard'):
            r=lab.evaluate(self.root,work,{})
        for key in ('model_qualified','candidate_qualified','automatic_coding_enabled','worker_connected','production_services_changed','model_final_reporting_qualified','known_assisted_continuation','previous_model_attempt_on_this_task'):self.assertFalse(r[key])
        self.assertNotIn('PRIVATE_CLEANUP_SENTINEL',json.dumps(r));return r,engine.call_count,model_call.call_count
    def test_actual_counts_and_first_submission_result_are_separate_from_fixtures(self):
        r,e,m=self.job();self.assertTrue(r['passed']);self.assertTrue(r['first_submission_development_passed'])
        self.assertEqual(r['controlled_execution_counts'],{'snapshots':5,'parses':5,'behavioral':4,'independent':2})
        self.assertEqual(r['actual_model_execution_counts'],{'snapshots':2,'parses':2,'behavioral':2,'independent':1})
        self.assertTrue(r['terminal_receipt']['acceptance_finalized']);self.assertEqual(r['status'],'awaiting_review')
    def test_repaired_success_preserves_failed_first_submission(self):
        r,_,_=self.job('repair');self.assertTrue(r['passed']);self.assertFalse(r['first_submission_development_passed']);self.assertEqual(r['repairs_used'],1)
    def test_private_failure_blocks_finalization(self):
        r,_,_=self.job('private');self.assertFalse(r['passed']);self.assertFalse(r['terminal_receipt']['acceptance_finalized'])
    def test_cleanup_failure_blocks_finalization(self):
        r,_,_=self.job('cleanup');self.assertFalse(r['passed']);self.assertEqual(r['terminal_receipt']['status'],'blocked')
    def test_guard_failure_blocks_finalization(self):self.assertFalse(self.job('guard')[0]['passed'])
    def test_missing_genuine_usage_blocks_trial(self):self.assertFalse(self.job('usage')[0]['passed'])
    def test_failed_controls_stop_before_model_load(self):
        r,e,m=self.job('controls');self.assertFalse(r['passed']);self.assertEqual((e,m),(0,0))
    def test_bad_receipt_hash_stops_before_prior_reads(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.previous,'bind_previous') as prior:
            with self.assertRaises(ValueError):lab.bind_planner(self.root)
            prior.assert_not_called()
    def planner_fixture(self):
        frozen=lab.previous.snapshot();binding={};profile=lab.old.sha(json.dumps({'files':frozen,'previous_episode_binding':binding},sort_keys=True).encode())
        r={'stage':'fresh-dependency-planner-controls-95','passed':True,'component_qualified':True,'models_evaluated':False,
            'model_requests_started':0,'model_generations':0,'source_edited':False,'historical_attempt_changed':False,
            'model_qualified':False,'candidate_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
            'production_services_changed':False,'owned_containers_cleaned':True,'status':'offline_task_controls_only','source_sha256':frozen,
            'previous_episode_binding':binding,'profile_sha256':profile,'task_contract_sha256':lab.old.sha(lab.task.CONTRACT.encode()),'baseline_sha256':lab.old.sha(lab.task.BASELINE.encode()),
            'actual_execution_counts':{'public':7,'independent':7},'controls':{'public':{},'independent':{},'intended_mutations_rejected':True}}
        blobs={}
        for private,field,prefix in ((False,'public','public'),(True,'independent','private')):
            for label in ('reference','baseline',*lab.task.MUTATIONS):
                groups=lab.task.PRIVATE_GROUPS if private else lab.task.GROUPS;report={'passed':label=='reference','runtime_exit':0,'assertions':10,'groups':[{'name':n,'passed':label=='reference'} for n in sorted(groups)]}
                r['controls'][field][label]=report;blobs[f'{prefix}-{label}/host-verification.json']=json.dumps(report).encode()
        r['files']={n:lab.old.sha(v) for n,v in blobs.items()};blobs[lab.PATH]=json.dumps(r).encode();return blobs
    def test_all_fourteen_qualified_reports_are_hash_bound(self):
        blobs=self.planner_fixture();reader=lab.old.reuse.read_artifact
        with patch.object(lab,'SHA',lab.old.sha(blobs[lab.PATH])),patch.object(lab.previous,'bind_previous',return_value={}),patch.object(lab.old.reuse,'read_artifact',side_effect=lambda root,n:blobs[n] if n in blobs else reader(root,n)):
            r=lab.bind_planner(self.root);self.assertEqual(r['task_contract_sha256'],lab.old.sha(lab.task.CONTRACT.encode()))
            blobs['private-reference/host-verification.json']+=b' '
            with self.assertRaises(ValueError):lab.bind_planner(self.root)
    def test_durable_marker_preserves_95_and_does_not_repeat_trial(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        prior=self.root/'coder-tools/coder-95-once';prior.write_text('preserved')
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_planner',return_value={}),patch.object(lab.old.compatibility,'read_acquisition'),patch.object(lab.old.compatibility,'verify_images'),patch.object(lab,'evaluate',return_value={'passed':True}) as run:
            with patch('sys.argv',['trial','--base',str(self.root)]):
                lab.main()
                with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(prior.read_text(),'preserved')

if __name__=='__main__':unittest.main()
