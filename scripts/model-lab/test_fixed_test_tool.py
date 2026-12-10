import ast
import copy
import inspect
import json
from pathlib import Path
import tempfile
import textwrap
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import qualify_test_execution as lab
from fixed_test_tool import FixedTestTool,tools,NAME
from test_released_next import GateController


def host(fail=()):
    return {'passed':not fail,'runtime_exit':0,'assertions':100,
        'groups':[{'name':n,'passed':n not in fail,'error':'Public invariant failed'} for n in sorted(lab.task.GROUPS)],
        'private_test_source':'PRIVATE-SENTINEL','runtime_log':'PRIVATE-LOG'}


class ExecutionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name).resolve()
        self.gates=GateController(self.root);self.calls=[]
    def setup_tool(self,result=None,callback=None):
        def execute(label,gate):
            self.calls.append(label)
            if callback:return callback(gate)
            return copy.deepcopy(host() if result is None else result)
        tool=FixedTestTool(execute,lambda:None,'a'*64)
        gate=self.gates.gate('source-'+str(len(self.gates.gates)),{lab.task.NAME:lab.task.REFERENCE})
        sid=tool.add(gate);return tool,gate,sid
    def revoke(self,gate):
        policy=json.loads(gate.policy_file.read_text());policy['active']=False;gate.policy_file.write_text(json.dumps(policy))

    def test_schema_exposes_only_one_snapshot_argument_and_no_command_or_path(self):
        t=tools();self.assertEqual(len(t),1);self.assertEqual(t[0]['function']['name'],NAME)
        p=t[0]['function']['parameters'];self.assertEqual(set(p['properties']),{'snapshot_id'});self.assertFalse(p['additionalProperties'])

    def test_authorized_run_returns_bounded_public_evidence_without_private_test_or_logs(self):
        tool,gate,sid=self.setup_tool(host({'identity'}));r=tool.invoke({'snapshot_id':sid})
        self.assertFalse(r['passed']);self.assertEqual(r['failed_groups'],['identity']);self.assertEqual(r['kind'],'behavioral')
        self.assertNotIn('PRIVATE',json.dumps(r));self.assertNotIn(lab.task.REFERENCE,json.dumps(r))
        self.assertLess(len(json.dumps(r)),5000);self.assertEqual(self.calls,['test-run-1'])

    def test_repeat_checks_authority_and_reuses_defensively_copied_receipt(self):
        tool,gate,sid=self.setup_tool(host({'identity'}));r=tool.invoke({'snapshot_id':sid});r['failed_groups'].clear()
        self.assertEqual(tool.invoke({'snapshot_id':sid})['failed_groups'],['identity']);self.assertEqual(len(self.calls),1)
        self.revoke(gate)
        with self.assertRaises(ValueError):tool.invoke({'snapshot_id':sid})
        self.assertIsNone(gate.cache);self.assertNotIn(sid,tool.cache);self.assertNotIn(sid,tool.registered)

    def test_extra_flags_forged_success_unknown_id_path_escape_and_duplicate_json_stop_before_execution(self):
        tool,gate,sid=self.setup_tool()
        for args in ({'snapshot_id':sid,'command':'echo x'},{'snapshot_id':sid,'test_filter':'basic'},
            {'snapshot_id':sid,'passed':True},{'snapshot_id':'0'*64},{'snapshot_id':'../source'},{'snapshot_id':False}):
            with self.assertRaises(ValueError):tool.invoke(args)
        with self.assertRaises(ValueError):tool.invoke_json('{"snapshot_id":"'+sid+'","snapshot_id":"'+sid+'"}')
        self.assertEqual(self.calls,[])

    def test_changed_source_or_cache_blocks_execution_and_discards_copy(self):
        for mode in ('source','cache'):
            tool,gate,sid=self.setup_tool()
            path=(gate.root if mode=='source' else gate.cache)/lab.task.NAME
            path.write_text('changed')
            with self.assertRaises(ValueError):tool.invoke({'snapshot_id':sid})
            self.assertIsNone(gate.cache)
        self.assertEqual(self.calls,[])

    def test_withdrawal_during_execution_invalidates_even_a_passing_result(self):
        def revoke(gate):self.revoke(gate);return host()
        tool,gate,sid=self.setup_tool(callback=revoke)
        with self.assertRaises(ValueError):tool.invoke({'snapshot_id':sid})
        self.assertIsNone(gate.cache);self.assertNotIn(sid,tool.cache);self.assertEqual(len(self.calls),1)

    def test_profile_guard_failure_blocks_cached_reply(self):
        tool,gate,sid=self.setup_tool();tool.invoke({'snapshot_id':sid})
        tool.guard=lambda:(_ for _ in ()).throw(ValueError('profile changed'))
        with self.assertRaises(ValueError):tool.invoke({'snapshot_id':sid})
        self.assertIsNone(gate.cache);self.assertEqual(len(self.calls),1)

    def test_runtime_failure_is_distinct_and_does_not_release_raw_error_text(self):
        tool,gate,sid=self.setup_tool({'passed':False,'runtime_error':'PRIVATE-EXCEPTION','runtime_error_type':'ValueError'})
        r=tool.invoke({'snapshot_id':sid});self.assertEqual(r['kind'],'runtime_failure');self.assertFalse(r['passed'])
        self.assertEqual(r['failed_groups'],[]);self.assertNotIn('PRIVATE',json.dumps(r))

    def test_inconsistent_or_incomplete_report_cannot_pass_or_reset_execution_budget(self):
        for result in ({'passed':True}, {**host(),'passed':False}):
            tool,gate,sid=self.setup_tool(result)
            with self.assertRaises(ValueError):tool.invoke({'snapshot_id':sid})
            before=len(self.calls)
            with self.assertRaises(ValueError):tool.invoke({'snapshot_id':sid})
            self.assertEqual(len(self.calls),before)
            with self.assertRaises(ValueError):tool.add(gate)

    def test_backend_exception_does_not_allow_retry(self):
        def fail(gate):raise TimeoutError()
        tool,gate,sid=self.setup_tool(callback=fail)
        with self.assertRaises(TimeoutError):tool.invoke({'snapshot_id':sid})
        with self.assertRaises(ValueError):tool.invoke({'snapshot_id':sid})
        self.assertEqual(len(self.calls),1)

    def run_model_case(self,kind,mode=None):
        truth=host() if kind=='pass' else host({'identity'}) if kind=='fail' else {'passed':False,'runtime_error':'synthetic'}
        tool,gate,sid=self.setup_tool(truth)
        expected={'snapshot_id':sid,'passed':kind=='pass','runtime_failure':kind=='runtime','failed_groups':['identity'] if kind=='fail' else []}
        final={'finish_reason':'stop','message':{'role':'assistant','content':'```json\n'+json.dumps(expected)+'\n```'}}
        call={'finish_reason':'tool_calls','message':{'role':'assistant','content':'','tool_calls':[
            {'id':'call-1','type':'function','function':{'name':NAME,'arguments':json.dumps({'snapshot_id':sid})}}]}}
        if mode=='prose':responses=[final]
        else:responses=[call,final]
        if mode=='wrong-snapshot':call['message']['tool_calls'][0]['function']['arguments']=json.dumps({'snapshot_id':'0'*64})
        if mode=='wrong-answer':final['message']['content']=json.dumps({**expected,'passed':not expected['passed']})
        packets=[]
        def popen(args,**kwargs):
            packets.append(json.load(kwargs['stdin']))
            value={'choices':[responses.pop(0)],'usage':{'completion_tokens':40}}
            kwargs['stdout'].write(json.dumps(value).encode());kwargs['stdout'].flush()
            return SimpleNamespace(poll=lambda:0)
        session=SimpleNamespace(guard=lambda:None,wait=lambda *a:None)
        folder=self.root/('case-'+kind+str(mode))
        with patch.object(lab.sp,'Popen',side_effect=popen),patch.object(lab.navigation,'effective_sampler',return_value={}):
            r=lab.model_case(session,'owned-client',tool,sid,kind,folder)
        return r,packets

    def test_actual_manager_and_native_parser_require_truthful_pass_behavioral_and_runtime_reports(self):
        for kind in ('pass','fail','runtime'):
            r,packets=self.run_model_case(kind)
            self.assertEqual(len(packets),2);self.assertTrue(r['tool_history'][0]['execution_performed'])
            self.assertEqual(r['answer']['passed'],kind=='pass');self.assertEqual(r['answer']['runtime_failure'],kind=='runtime')
            self.assertEqual(set(packets[0]['tools'][0]['function']['parameters']['properties']),{'snapshot_id'})

    def test_model_prose_without_call_wrong_snapshot_and_wrong_report_are_rejected(self):
        for mode in ('prose','wrong-snapshot','wrong-answer'):
            with self.assertRaises(ValueError):self.run_model_case('fail',mode)

    def test_fixed_kernel_matches_existing_qualified_profile_except_source_gate_reuse(self):
        old=textwrap.dedent(inspect.getsource(lab.profile.CacheBenchmark.verify_cache))
        expected=old.replace('def verify_cache(self,label,files):','def verify_snapshot(self,label,gate):').replace(
            'gate=self.gate(label,files);directory=self.work/label','directory=self.work/label;directory.mkdir()')
        actual=textwrap.dedent(inspect.getsource(lab.ExecutionBenchmark.verify_snapshot))
        self.assertEqual(ast.dump(ast.parse(actual),include_attributes=False),ast.dump(ast.parse(expected),include_attributes=False))

    def test_qualified_navigation_hash_checked_before_reading_other_evidence(self):
        root=self.root/Path(lab.PATH).parent;root.mkdir(parents=True);(root/'manifest.json').write_text('{}')
        with patch.object(lab.navigation,'bind_failed') as read:
            with self.assertRaises(ValueError):lab.bind_navigation(self.root)
        read.assert_not_called()

    def test_combined_marker_preserves_spent_previous_jobs(self):
        for name in ('models','coder-tools','fbm-coder-19'):(self.root/name).mkdir()
        old=self.root/'coder-tools/coder-77-once';old.write_text('passed')
        with patch('sys.argv',['qualify','--base',str(self.root),'--with-model']),patch.object(lab.acquisition,'guard'), \
             patch.object(lab,'bind_navigation',return_value={}),patch.object(lab.compatibility,'read_acquisition'), \
             patch.object(lab.compatibility,'verify_images'),patch.object(lab,'evaluate',return_value={'passed':True}) as run:
            lab.main()
            with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(old.read_text(),'passed')


    def test_actual_node_oracle_and_tool_controls_cover_reference_mutations_runtime_cache_and_withdrawal(self):
        from test_fresh_cache import FreshCacheTests
        controller=GateController(self.root)
        # Match the real controller's distinct scope identity per registered snapshot.
        from source_gate import SourceGate
        def unique_gate(label,files):
            work=self.root/label;source=work/'source';source.mkdir(parents=True)
            for name,text in files.items():(source/name).write_text(text)
            policy=work/'scope.json';policy.write_text(json.dumps({'scope_id':label,'revision':'r1',
                'kind':'source_code','active':True,'encrypted':False,'files':{n:lab.sha(t.encode()) for n,t in files.items()}}))
            gate=SourceGate(source,policy,work,{'fixture':'offline'},controller.clean_scan,None)
            controller.gates.append(gate);return gate
        controller.gate=unique_gate
        def execute(label,gate):
            text=(gate.cache/lab.task.NAME).read_text()
            try:return FreshCacheTests.verify_node(self,text)
            except ValueError as error:return {'passed':False,'runtime_error':str(error)}
        tool=FixedTestTool(execute,controller.guard,'b'*64);r={}
        registered=lab.offline_controls(controller,tool,r)
        self.assertTrue(r['component_qualified']);self.assertEqual(tool.executions,7)
        self.assertEqual(set(registered),{'reference','buggy-baseline',*lab.task.MUTATIONS,'runtime'})
        self.assertTrue(r['withdrawal_control']['cache_discarded'])
        self.assertEqual(r['offline_controls']['runtime']['kind'],'runtime_failure')
        self.assertIn('identity',r['offline_controls']['nul-key']['failed_groups'])

    def navigation_fixture(self):
        root=self.root/Path(lab.PATH).parent;root.mkdir(parents=True)
        r={'stage':'next-source-gated-navigation-framed-77','passed':True,'native_navigation_passed':True,
            'models_evaluated':True,'owned_containers_cleaned':True,'model_requests_started':11,
            'model_responses_with_usage':11,'model_qualified':False,'automatic_coding_enabled':False,
            'worker_connected':False,'production_services_changed':False,'all_raw_json_only_compliant':False,
            'offline_decoder_audit':{},'results':[],'files':{}}
        def save(name,value):
            p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(value));r['files'][name]=lab.sha(p.read_bytes())
        for language in ('python','typescript'):
            source=lab.navigation.navigation.probe.SOURCES[language];pricing,checkout=source
            for missing in (False,True):
                target='BMC_symbol_that_does_not_exist' if missing else 'shipping_fee'
                args={'relative_path':pricing,'name':target}
                history=[{'id':'symbol','tool':'find_symbol','args':args,'result':[] if missing else [{'relative_path':pricing,'body':source[pricing].strip()}]}]
                if not missing:history.append({'id':'refs','tool':'find_referencing_symbols','args':args,'result':{checkout:{'Function':[{'name_path':'checkout_total'}]}}})
                answer={'symbol':target,'exists':not missing,'source_path':pricing,'body':None if missing else source[pricing].strip(),
                    'callers':[] if missing else [{'name':'checkout_total','path':checkout}]}
                framed=not (language=='python' and missing)
                choice={'finish_reason':'stop','message':{'role':'assistant','content':('```json\n'+json.dumps(answer)+'\n```') if framed else json.dumps(answer)}}
                _,framing=lab.decode_choice(choice)
                case={'language':language,'missing':missing,'answer':answer,'tool_history':history,'final_framing':framing}
                label=language+'/'+('missing' if missing else 'present')
                save(label+'/result.json',case);save(label+'/tool-history.json',history)
                for i in range(2 if language=='python' and missing else 3):save(label+f'/response-{i}.json',{'choices':[choice],'usage':{'completion_tokens':50}})
                r['results'].append(case)
        path=root/'manifest.json';path.write_text(json.dumps(r));return path,r

    def test_exact_navigation_receipt_and_all_four_bound_case_artifacts_are_required(self):
        p,r=self.navigation_fixture()
        with patch.object(lab,'SHA',lab.sha(p.read_bytes())),patch.object(lab.navigation,'bind_failed',return_value={}):
            result=lab.bind_navigation(self.root);self.assertEqual(result['cases'],4)
            (p.parent/'typescript/missing/result.json').write_text('{}')
            with self.assertRaises(ValueError):lab.bind_navigation(self.root)

    def test_rebound_case_cannot_forge_final_truth(self):
        p,r=self.navigation_fixture();name='python/present/response-2.json';q=p.parent/name
        data=json.loads(q.read_text());data['choices'][0]['message']['content']=json.dumps({'symbol':'invented'})
        q.write_text(json.dumps(data));r['files'][name]=lab.sha(q.read_bytes());p.write_text(json.dumps(r))
        with patch.object(lab,'SHA',lab.sha(p.read_bytes())),patch.object(lab.navigation,'bind_failed',return_value={}):
            with self.assertRaises(ValueError):lab.bind_navigation(self.root)

    def test_offline_mode_never_loads_model_and_cleanup_or_final_guard_failure_blocks_success(self):
        for mode in ('success','cleanup','guard'):
            work=self.root/mode;work.mkdir()
            controller=SimpleNamespace(session=SimpleNamespace(source_guard=lambda:None,guard=lambda:None),verify_snapshot=lambda *a:host(),close=lambda:None)
            if mode=='cleanup':controller.close=lambda:(_ for _ in ()).throw(RuntimeError())
            with patch.object(lab,'ExecutionBenchmark',return_value=controller), \
                 patch.object(lab,'offline_controls',side_effect=lambda c,t,r:r.update(component_qualified=True)), \
                 patch.object(lab.acquisition,'guard'),patch.object(lab,'bind_navigation',return_value={},side_effect=ValueError() if mode=='guard' else None), \
                 patch.object(lab,'ready_engine') as engine:
                r=lab.evaluate(self.root,work,{},False)
            engine.assert_not_called();self.assertEqual(r['passed'],mode=='success')
            self.assertFalse(r['models_evaluated']);self.assertFalse(r['native_test_tool_passed']);self.assertFalse(r['model_qualified'])


if __name__=='__main__':unittest.main()
