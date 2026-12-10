import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import audit_navigation_answer as lab
from navigation_answer import decode_choice


def choice(value,framed=False):
    raw=json.dumps(value)
    return {'finish_reason':'stop','message':{'role':'assistant','content':('```json\n'+raw+'\n```') if framed else raw}}


class AnswerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name).resolve()
        source=lab.prior.navigation.probe.SOURCES['python']
        self.answer={'symbol':'shipping_fee','exists':True,'source_path':'pricing.py','body':source['pricing.py'].strip(),
            'callers':[{'name':'checkout_total','path':'checkout.py'}]}

    def test_plain_and_single_fence_preserve_values_and_original_choice(self):
        for framed in (False,True):
            c=choice(self.answer,framed);before=copy.deepcopy(c)
            normalized,profile=decode_choice(c)
            self.assertEqual(json.loads(normalized['message']['content']),self.answer)
            self.assertEqual(c,before);self.assertEqual(profile['framed'],framed)
            self.assertEqual(profile['raw_json_only_compliant'],not framed)

    def test_escaped_newlines_unicode_and_backticks_inside_strings_are_data(self):
        value={'body':'é\n    \t"quoted" \\ and ``` plus 🚀'}
        normalized,_=decode_choice(choice(value,True))
        self.assertEqual(json.loads(normalized['message']['content']),value)

    def test_prose_extra_fences_wrong_label_and_trailing_data_are_rejected(self):
        for raw in ['answer: {}','```\n{}\n```','```JSON\n{}\n```','```json extra\n{}\n```',
                    '```json\n{}\n``` trailing','```json\n{}\n```\n```json\n{}\n```','{} {}','```json\n{}']:
            c=choice({});c['message']['content']=raw
            with self.subTest(raw=raw),self.assertRaises((ValueError,json.JSONDecodeError)):decode_choice(c)

    def test_duplicate_fields_nonobjects_constants_and_oversize_are_rejected(self):
        for raw in ['{"exists":true,"exists":false}','{"x":{"a":1,"a":2}}','[]','null','{"x":NaN}','x'*4001]:
            c=choice({});c['message']['content']=raw
            with self.assertRaises(ValueError):decode_choice(c)

    def test_tool_turns_wrong_role_and_truncation_cannot_be_decoded_as_final(self):
        for modify in ('tool','role','length'):
            c=choice(self.answer,True)
            if modify=='tool':c['message']['tool_calls']=[{}]
            elif modify=='role':c['message']['role']='user'
            else:c['finish_reason']='length'
            with self.assertRaises(ValueError):decode_choice(c)

    def fixture(self):
        root=self.root/Path(lab.PATH).parent;root.mkdir(parents=True)
        r={'stage':'next-source-gated-navigation-75','passed':False,'active_phase':'python-present',
            'native_navigation_passed':False,'models_evaluated':True,'model_requests_started':3,
            'model_responses_with_usage':3,'owned_containers_cleaned':True,'error_type':'JSONDecodeError',
            'model_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
            'production_services_changed':False,'results':[],'failed_comparison':{},'files':{}}
        def save(name,data):
            p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);r['files'][name]=lab.sha(data)
        source=lab.prior.navigation.probe.SOURCES['python']
        policy={'scope_id':'scope','revision':'r1','active':True,'encrypted':False,'kind':'source_code',
            'files':{n:lab.sha(t.encode()) for n,t in source.items()}}
        policy_raw=json.dumps(policy).encode()
        binding={'scope_id':'scope','revision':'r1','policy_sha256':lab.sha(policy_raw),'files':policy['files'],
            'tools':{},'scan':{'exit_code':0,'findings':[]}}
        binding['binding_sha256']=lab.sha(json.dumps(binding,sort_keys=True,separators=(',',':')).encode())
        r['source_authority']={'bindings':{'python':binding}}
        save('source-authority/python-scope.json',policy_raw)
        save('source-authority/python-scan-receipt.json',json.dumps(binding).encode())
        for n,t in source.items():save('source-authority/source-python/'+n,t.encode())
        args={'relative_path':'pricing.py','name':'shipping_fee'}
        history=[{'id':'a','tool':'find_symbol','args':args,'result':[{'relative_path':'pricing.py','body':self.answer['body']}]},
            {'id':'b','tool':'search_source','args':{'query':'shipping_fee'},'result':{
                **{k:binding[k] for k in ('scope_id','revision','policy_sha256','binding_sha256')},
                'matches':[{'path':'pricing.py','line':1,'text':source['pricing.py'].splitlines(keepends=True)[0]}]}},
            {'id':'c','tool':'find_referencing_symbols','args':args,'result':{'checkout.py':{'Function':[{'name_path':'checkout_total'}]}}}]
        save('python/present/tool-history.json',json.dumps(history).encode())
        messages=[{'role':'system','content':'Use approved evidence.'},{'role':'user','content':'Find shipping_fee in pricing.py.'}]
        choices=[]
        for selected in (history[:2],history[2:]):
            choices.append({'finish_reason':'tool_calls','message':{'role':'assistant','content':'','tool_calls':[
                {'type':'function','id':h['id'],'function':{'name':h['tool'],'arguments':json.dumps(h['args'])}} for h in selected]}})
        choices.append(choice(self.answer,True))
        for i,c in enumerate(choices):
            packet={'model':'Qwen-Coder-Tools','tool_choice':'auto','max_tokens':768,'stream':False,'cache_prompt':False,
                'tools':lab.prior.navigation.tools(True),**lab.prior.prior.previous.sampling(),'messages':list(messages)}
            save(f'python/present/request-{i}.json',json.dumps(packet).encode())
            save(f'python/present/response-{i}.json',json.dumps({'choices':[c],'usage':{'completion_tokens':50}}).encode())
            params={**lab.prior.prior.previous.sampling(),'n_predict':768,'samplers':
                ['penalties','dry','top_n_sigma','top_k','typ_p','top_p','min_p','xtc','temperature']}
            save(f'python/present/slot-{i}/sampling-slots.json',json.dumps([{'id':0,'is_processing':False,'params':params}]).encode())
            if i<2:
                messages.append(c['message'])
                for h in (history[:2] if i==0 else history[2:]):
                    messages.append({'role':'tool','tool_call_id':h['id'],'content':json.dumps(h['result'])})
        path=root/'manifest.json';path.write_text(json.dumps(r));return path,r

    def test_exact_saved_case_reproduces_failure_then_passes_unchanged_evidence_checker(self):
        p,r=self.fixture()
        with patch.object(lab,'SHA',lab.sha(p.read_bytes())),patch.object(lab.prior,'bind_failed',return_value={}):
            result=lab.inspect_saved(self.root)
            self.assertEqual(result['answer'],self.answer);self.assertEqual(result['actual_native_calls'],3)
            self.assertTrue(result['saved_python_present_passed']);self.assertFalse(result['framing']['raw_json_only_compliant'])
            (p.parent/'python/present/tool-history.json').write_text('[]')
            with self.assertRaises(ValueError):lab.inspect_saved(self.root)

    def test_rebound_fixture_cannot_hide_invented_body_or_search_excerpt_or_wrong_context(self):
        for mode in ('body','search','context'):
            old=self.root;self.root=old/mode;self.root.mkdir();p,r=self.fixture()
            if mode=='body':
                name='python/present/response-2.json';q=p.parent/name;data=json.loads(q.read_text())
                data['choices'][0]=choice({**self.answer,'body':'invented'},True)
            elif mode=='search':
                name='python/present/tool-history.json';q=p.parent/name;data=json.loads(q.read_text())
                data[1]['result']['matches'][0]['text']='forged shipping_fee\n'
            else:
                name='python/present/request-2.json';q=p.parent/name;data=json.loads(q.read_text());data['messages']=data['messages'][:2]
            q.write_text(json.dumps(data));r['files'][name]=lab.sha(q.read_bytes());p.write_text(json.dumps(r))
            with patch.object(lab,'SHA',lab.sha(p.read_bytes())),patch.object(lab.prior,'bind_failed',return_value={}):
                with self.assertRaises(ValueError):lab.inspect_saved(self.root)
            self.root=old

    def test_new_profile_never_accepts_extra_answer_fields_or_missing_native_evidence(self):
        for answer in ({**self.answer,'approved':True},{**self.answer,'exists':1}):
            normalized,_=decode_choice(choice(answer,True))
            with self.assertRaises(ValueError):lab.prior.navigation.verify_answer(normalized,[],'python',False)
        normalized,_=decode_choice(choice(self.answer,True))
        with self.assertRaisesRegex(ValueError,'no actual'):lab.prior.navigation.verify_answer(normalized,[],'python',False)

    def test_raw_receipt_hash_is_required_before_other_reads(self):
        p,r=self.fixture()
        with self.assertRaises(ValueError):lab.inspect_saved(self.root)

    def test_no_model_or_container_and_spent_original_attempt_is_preserved(self):
        for name in ('models','coder-tools','fbm-coder-19'):(self.root/name).mkdir()
        old=self.root/'coder-tools/coder-75-once';old.write_text('failed original')
        with patch('sys.argv',['audit','--base',str(self.root)]),patch.object(lab.acquisition,'guard'), \
             patch.object(lab,'inspect_saved',return_value={'saved_python_present_passed':True}), \
             patch.object(lab.prior,'ready_engine') as engine,patch.object(lab.prior.isolation,'docker') as docker:
            lab.main()
            with self.assertRaises(FileExistsError):lab.main()
        engine.assert_not_called();docker.assert_not_called();self.assertEqual(old.read_text(),'failed original')
        evidence=next((self.root/'coder-tools').glob('navigation-framing.*'))
        r=json.loads((evidence/'manifest.json').read_text());self.assertTrue(r['passed'])
        self.assertEqual(r['model_generations'],0);self.assertFalse(r['native_navigation_qualified'])


    def test_corrected_native_loop_keeps_requests_and_tool_validation_unchanged(self):
        import inspect
        import qualify_framed_navigation as corrected
        original=inspect.getsource(lab.prior.evaluate_case)
        expected=original.replace('            answer = navigation.verify_answer(choice, history, language, missing,sources)',
            '            decoded, framing = decode_choice(choice)\n            answer = navigation.verify_answer(decoded, history, language, missing,sources)')
        expected=expected.replace('"usage": data.get("usage"), "timings": data.get("timings")}',
            '"usage": data.get("usage"), "timings": data.get("timings"), "final_framing": framing}')
        self.assertEqual(inspect.getsource(corrected.evaluate_case),expected)
        self.assertEqual(inspect.getsource(corrected.cases),inspect.getsource(lab.prior.cases))
        self.assertIs(corrected.bind_failed,lab.inspect_saved)
        self.assertIs(corrected.effective_sampler,lab.prior.effective_sampler)
        self.assertEqual(inspect.getsource(corrected.ready_engine),inspect.getsource(lab.prior.ready_engine).replace('CODER-75','CODER-77'))

    def test_combined_job_stops_before_model_environment_or_marker_if_offline_audit_fails(self):
        import qualify_framed_navigation as corrected
        with patch('sys.argv',['qualify','--base',str(self.root)]),patch.object(corrected.acquisition,'guard'), \
             patch.object(corrected,'bind_failed',side_effect=ValueError('unverified')), \
             patch.object(corrected,'environment') as environment,patch.object(corrected,'evaluate') as evaluate:
            with self.assertRaises(ValueError):corrected.main()
        environment.assert_not_called();evaluate.assert_not_called()
        self.assertFalse((self.root/'coder-tools/coder-77-once').exists())

    def test_corrected_trial_uses_new_marker_and_does_not_reset_original(self):
        import qualify_framed_navigation as corrected
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        old=self.root/'coder-tools/coder-75-once';old.write_text('failed framing')
        with patch('sys.argv',['qualify','--base',str(self.root)]),patch.object(corrected.acquisition,'guard'), \
             patch.object(corrected,'bind_failed',return_value={}),patch.object(corrected,'environment',return_value=(self.root,{},'digest')), \
             patch.object(corrected.compatibility,'read_acquisition'),patch.object(corrected.compatibility,'verify_images'), \
             patch.object(corrected,'evaluate',return_value={'passed':True}) as evaluate:
            corrected.main()
            with self.assertRaises(FileExistsError):corrected.main()
            self.assertEqual(evaluate.call_count,1)
        self.assertEqual(old.read_text(),'failed framing')


    def test_corrected_native_loop_accepts_fenced_final_only_after_real_evidence_validators(self):
        import qualify_framed_navigation as corrected
        from types import SimpleNamespace
        p,r=self.fixture();root=p.parent
        responses=[json.loads((root/f'python/present/response-{i}.json').read_text()) for i in range(3)]
        history=json.loads((root/'python/present/tool-history.json').read_text());packets=[]
        def popen(args,**kwargs):
            packets.append(json.load(kwargs['stdin']))
            kwargs['stdout'].write(json.dumps(responses.pop(0)).encode());kwargs['stdout'].flush()
            return SimpleNamespace(poll=lambda:0)
        session=SimpleNamespace(guard=lambda:None,wait=lambda *a:None,send=lambda nav,p:{'id':p['id'],
            'result':next(h['result'] for h in history if h['id']==p['id'])})
        binding=r['source_authority']['bindings']['python'];policy=json.loads((root/'source-authority/python-scope.json').read_text())
        authority=SimpleNamespace(sources=corrected.navigation.probe.SOURCES,check=lambda:None,
            gates={'python':SimpleNamespace(receipt=binding,policy=policy,policy_sha=binding['policy_sha256'])})
        authority.retrieve=lambda *a:history[1]['result']
        authority.verify_history=lambda h,l,t,m:corrected.gated_navigation.SourceAuthority.verify_history(authority,h,l,t,m)
        folder=self.root/'new-case';folder.mkdir()
        with patch.object(corrected.sp,'Popen',side_effect=popen),patch.object(corrected,'effective_sampler',return_value={'n_predict':768}):
            result=corrected.evaluate_case(session,'client','navigator','python',False,folder,authority)
        self.assertEqual(result['answer'],self.answer);self.assertEqual(len(packets),3)
        self.assertTrue(result['final_framing']['framed']);self.assertFalse(result['final_framing']['raw_json_only_compliant'])
        self.assertEqual(result['tool_history'],history)


if __name__=='__main__':unittest.main()
