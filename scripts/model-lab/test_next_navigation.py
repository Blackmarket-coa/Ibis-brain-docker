import copy
import inspect
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import qualify_next_navigation as lab


class NavigationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name).resolve()

    def slots(self):
        params={**lab.prior.previous.sampling(),'n_predict':768,'samplers':
            ['penalties','dry','top_n_sigma','top_k','typ_p','top_p','min_p','xtc','temperature']}
        return [{'id':0,'is_processing':False,'params':params}]

    def test_native_profile_enforces_real_768_token_budget_and_same_sampler_without_mutating_input(self):
        data=self.slots();before=copy.deepcopy(data)
        result=lab.verify_sampler(data);self.assertEqual(result['n_predict'],768);self.assertEqual(data,before)
        for key,value in [('n_predict',3072),('temperature',0),('top_k',20)]:
            bad=self.slots();bad[0]['params'][key]=value
            with self.assertRaises(ValueError):lab.verify_sampler(bad)

    def simulated_case(self,language,missing,mode=None):
        source=lab.navigation.probe.SOURCES[language];pricing,checkout=source
        target='BMC_symbol_that_does_not_exist' if missing else 'shipping_fee'
        answer={'symbol':target,'exists':not missing,'source_path':pricing,'body':None if missing else source[pricing].strip(),
            'callers':[] if missing else [{'name':'checkout_total','path':checkout}]}
        args={'relative_path':pricing,'name':target}
        tools=[('find_symbol',args),('search_source',{'query':target})]
        if not missing:tools.append(('find_referencing_symbols',args))
        native={'choices':[{'finish_reason':'tool_calls','message':{'role':'assistant','content':'','tool_calls':[
            {'id':str(i),'type':'function','function':{'name':name,'arguments':json.dumps(a)}} for i,(name,a) in enumerate(tools)]}}],
            'usage':{'completion_tokens':40}}
        final={'choices':[{'finish_reason':'stop','message':{'role':'assistant','content':json.dumps(answer)}}],
            'usage':{'completion_tokens':50}}
        if mode=='prose-only':native=final
        if mode=='markup':native['choices'][0]={'finish_reason':'stop','message':{'role':'assistant','content':'<tool_call>find_symbol</tool_call>'}}
        if mode=='path':native['choices'][0]['message']['tool_calls'][0]['function']['arguments']=json.dumps({**args,'relative_path':'../secret'})
        if mode=='wrong-body':answer['body']='invented';final['choices'][0]['message']['content']=json.dumps(answer)
        if mode=='exhaust':
            responses=[]
            for i in range(6):
                value=copy.deepcopy(native)
                value['choices'][0]['message']['tool_calls']=[{'id':'overview-'+str(i),'type':'function','function':{
                    'name':'get_symbols_overview','arguments':json.dumps({'relative_path':pricing})}}]
                responses.append(value)
        else:responses=[native,final]
        calls=[];retrieved=[];guard_calls=[]
        def send(navigator,p):
            if p['tool']=='find_symbol':result=[] if missing else [{'body':source[pricing].strip(),'relative_path':pricing}]
            elif p['tool']=='get_symbols_overview':result=[]
            else:result={checkout:{'Function':[{'name_path':'checkout_total'}]}}
            return {'id':p['id'],'result':result}
        session=SimpleNamespace(guard=lambda:guard_calls.append(True),wait=lambda *a:None,send=send)
        binding={'binding_sha256':'binding'};policy={'revision':'r1','scope_id':'scope'}
        gate=SimpleNamespace(receipt=binding,policy=policy,policy_sha='policy')
        authority=SimpleNamespace(sources=lab.navigation.probe.SOURCES,gates={language:gate},check=lambda:None)
        def retrieve(lang,query):
            retrieved.append((lang,query))
            return {**binding,**policy,'policy_sha256':'policy','matches':[] if missing else [{'path':pricing,'text':source[pricing]}]}
        authority.retrieve=retrieve
        authority.verify_history=lambda history,lang,target,absent:lab.gated_navigation.SourceAuthority.verify_history(authority,history,lang,target,absent)
        def popen(argv,**kwargs):
            calls.append(json.load(kwargs['stdin']))
            kwargs['stdout'].write(json.dumps(responses.pop(0)).encode());kwargs['stdout'].flush()
            return SimpleNamespace(poll=lambda:0)
        folder=self.root/(language+str(missing)+(mode or 'ok'));folder.mkdir()
        with patch.object(lab.sp,'Popen',side_effect=popen),patch.object(lab,'effective_sampler',return_value={'n_predict':768}):
            result=lab.evaluate_case(session,'owned-client','owned-nav',language,missing,folder,authority)
        return result,calls,retrieved,guard_calls

    def test_actual_native_protocol_and_grounded_search_verification_pass_all_four_fixture_cases(self):
        for language in ('python','typescript'):
            for missing in (False,True):
                result,packets,retrieved,guards=self.simulated_case(language,missing)
                self.assertEqual(len(packets),2);self.assertTrue(guards)
                self.assertEqual(len(result['tool_history']),2 if missing else 3)
                self.assertEqual(len(retrieved),1)
                for p in packets:
                    self.assertEqual(p['max_tokens'],768);self.assertEqual(p['temperature'],1)
                    self.assertEqual(p['top_k'],40);self.assertFalse(p['cache_prompt'])
                    self.assertNotIn('guidance',json.dumps(p).lower())

    def test_correct_prose_text_markup_path_escape_and_invented_body_do_not_pass(self):
        for mode in ('prose-only','markup','path','wrong-body'):
            with self.subTest(mode=mode),self.assertRaises((ValueError,json.JSONDecodeError)):
                self.simulated_case('python',False,mode)

    def test_six_unique_tool_turns_without_final_answer_exhaust_protocol_budget(self):
        with self.assertRaisesRegex(ValueError,'bounded tool budget'):
            self.simulated_case('python',False,'exhaust')
        folder=self.root/'pythonFalseexhaust'
        self.assertEqual(len(list(folder.glob('request-*.json'))),6)

    def test_known_tool_evidence_and_authority_validators_are_reused(self):
        source=inspect.getsource(lab.evaluate_case)
        for call in ('navigation.verify_answer','navigation.tool_calls','source_authority.verify_history','session.send'):
            self.assertIn(call,source)
        self.assertIn('len(history) >= 8',source)
        self.assertIn('for turn in range(6',source)
        self.assertNotIn('guide',source.lower())

    def test_engine_transaction_unchanged_apart_from_labels(self):
        expected=inspect.getsource(lab.comparison.ready_engine).replace('CODER-74','CODER-75').replace(
            'two fresh-context cache comparison completions','bounded source-gated native navigation')
        self.assertEqual(inspect.getsource(lab.ready_engine),expected)

    def test_preexisting_serena_path_cannot_be_silently_replaced(self):
        with patch.object(lab.isolation,'qualified_environment',return_value=(self.root/'other',{})):
            with self.assertRaises(ValueError):lab.environment(self.root)

    def test_failed_comparison_root_hash_is_checked_before_any_model_or_artifact_read(self):
        root=self.root/Path(lab.FAILED_PATH).parent;root.mkdir(parents=True);(root/'manifest.json').write_text('{}')
        with patch.object(lab.comparison,'bind_audit') as prior:
            with self.assertRaises(ValueError):lab.bind_failed(self.root)
        prior.assert_not_called()

    def test_cleanup_or_final_guard_failure_blocks_otherwise_successful_navigation(self):
        for mode in ('success','cleanup','guard'):
            work=self.root/mode;work.mkdir()
            controller=SimpleNamespace(session=SimpleNamespace(source_guard=lambda:None),close=lambda:None)
            if mode=='cleanup':controller.close=lambda:(_ for _ in ()).throw(RuntimeError())
            authority=SimpleNamespace(receipt=lambda:{},check=lambda:None,close=lambda:None)
            def cases(c,client,m,a,r):
                r['native_navigation_passed']=True
                folder=work/'python/present';folder.mkdir(parents=True)
                (folder/'request-0.json').write_text('{}');(folder/'response-0.json').write_text(json.dumps({'usage':{'completion_tokens':1}}))
            serena={'path':str(self.root),'manifest':{},'sha256':'digest'}
            with patch.object(lab,'NavigationBenchmark',return_value=controller),patch.object(lab.gated_navigation,'SourceAuthority',return_value=authority), \
                 patch.object(lab,'ready_engine',return_value='owned'),patch.object(lab,'cases',side_effect=cases), \
                 patch.object(lab.acquisition,'guard'),patch.object(lab.compatibility,'read_acquisition'), \
                 patch.object(lab,'bind_failed',return_value={},side_effect=ValueError() if mode=='guard' else None), \
                 patch.object(lab,'environment',return_value=(self.root,{},'digest')):
                r=lab.evaluate(self.root,work,{},serena)
            self.assertEqual(r['passed'],mode=='success');self.assertFalse(r['model_qualified']);self.assertFalse(r['automatic_coding_enabled'])
            self.assertEqual(r['model_requests_started'],1)

    def test_durable_navigation_marker_preserves_spent_comparison_budget(self):
        for name in ('models','coder-tools','fbm-coder-19'):(self.root/name).mkdir()
        old=self.root/'coder-tools/coder-74-once';old.write_text('spent')
        with patch('sys.argv',['nav','--base',str(self.root)]),patch.object(lab.acquisition,'guard'), \
             patch.object(lab,'bind_failed',return_value={}),patch.object(lab,'environment',return_value=(self.root,{},'digest')), \
             patch.object(lab.compatibility,'read_acquisition'),patch.object(lab.compatibility,'verify_images'), \
             patch.object(lab,'evaluate',return_value={'passed':True}) as run:
            lab.main()
            with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(old.read_text(),'spent')


    def failed_fixture(self):
        root=self.root/Path(lab.FAILED_PATH).parent;root.mkdir(parents=True)
        r={'stage':'fresh-cache-comparison-74','passed':False,'comparison_completed':True,
            'baseline_task_passed':False,'guided_task_passed':False,'models_evaluated':True,
            'owned_containers_cleaned':True,'author_generations_started':2,'max_author_generations':2,
            'max_repairs':0,'max_reviews':0,'model_qualified':False,'automatic_coding_enabled':False,
            'production_services_changed':False,'audit_binding':{},'attempts':[],'files':{}}
        def save(name,data):
            p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);r['files'][name]=lab.sha(data)
        expected={'baseline':{'identity'},'guided':{'identity','invalidate_pending','late_cleanup','repeated_invalidation'}}
        for arm,failed in expected.items():
            result={'passed':False,'runtime_exit':0,'assertions':100,'groups':[
                {'name':n,'passed':n not in failed} for n in sorted(lab.comparison.task.GROUPS)]}
            save('candidate-'+arm+'/host-verification.json',json.dumps(result).encode())
            source=lab.comparison.task.BASELINE
            response={'choices':[{'finish_reason':'stop','message':{'role':'assistant',
                'content':json.dumps({'files':{lab.comparison.task.NAME:source}})}}],'usage':{'completion_tokens':1}}
            raw=json.dumps(response).encode();save('author-'+arm+'/response.json',raw)
            request=json.dumps(lab.comparison.packet(arm)).encode();save('author-'+arm+'/request.json',request)
            save('edits-'+arm+'/'+lab.comparison.task.NAME,source.encode())
            slots=self.slots();slots[0]['params']['n_predict']=3072
            save('author-'+arm+'/sampling-slots.json',json.dumps(slots).encode())
            r['attempts'].append({'arm':arm,'verification':result,'author':{'response_sha256':lab.sha(raw),'request_sha256':lab.sha(request)}})
        path=root/'manifest.json';path.write_text(json.dumps(r));return path,r

    def test_failed_comparison_binding_accepts_only_matching_source_transport_reports_and_sampler(self):
        p,r=self.failed_fixture()
        with patch.object(lab,'FAILED_SHA',lab.sha(p.read_bytes())),patch.object(lab.comparison,'bind_audit',return_value={}):
            binding=lab.bind_failed(self.root);self.assertFalse(binding['guided_default_adopted'])
            q=p.parent/'edits-guided'/lab.comparison.task.NAME;q.write_text('changed')
            with self.assertRaises(ValueError):lab.bind_failed(self.root)

    def test_rebound_fixture_cannot_hide_a_changed_sampler(self):
        p,r=self.failed_fixture();name='author-guided/sampling-slots.json';q=p.parent/name
        data=json.loads(q.read_text());data[0]['params']['temperature']=0;q.write_text(json.dumps(data))
        r['files'][name]=lab.sha(q.read_bytes());p.write_text(json.dumps(r))
        with patch.object(lab,'FAILED_SHA',lab.sha(p.read_bytes())),patch.object(lab.comparison,'bind_audit',return_value={}):
            with self.assertRaises(ValueError):lab.bind_failed(self.root)


if __name__=='__main__':unittest.main()
