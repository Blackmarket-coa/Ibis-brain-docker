import copy
import json
from pathlib import Path
import shutil
import subprocess as sp
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import qualify_coding_episode as lab
from coding_episode import Episode,READ,SUBMIT
from fixed_test_tool import FixedTestTool
from source_gate import SourceGate
from reservation_verifier import Protocol
from test_fixed_test_tool import host


def final_report(passed=True):
    return {'passed':passed,'runtime_exit':0,'assertions':100,'groups':[{'name':n,'passed':passed} for n in sorted(lab.final.GROUPS)]}


class Controller:
    def __init__(self,root):
        self.work=root;self.gates=[];self.scan_hook=None;self.executions=0;self.closed=False
        self.session=SimpleNamespace(source_guard=self.check,guard=self.check)
    def check(self):
        for gate in self.gates:gate.current();gate.verify_copy()
    def gate(self,label,files):
        work=self.work/label;source=work/'source';source.mkdir(parents=True)
        for n,t in files.items():(source/n).write_text(t)
        policy=work/'scope.json';policy.write_text(json.dumps({'scope_id':label,'revision':'r1','active':True,
            'encrypted':False,'kind':'source_code','files':{n:lab.sha(t.encode()) for n,t in files.items()}}))
        def scan(root):
            if self.scan_hook:return self.scan_hook(label,root)
            return {'exit_code':0,'findings':[]}
        gate=SourceGate(source,policy,work,{'fixture':'offline'},scan,None);self.gates.append(gate);return gate
    def verify_snapshot(self,label,gate):
        self.executions+=1;source=(gate.cache/lab.task.NAME).read_text()
        return host() if source==lab.task.REFERENCE else host({'identity'})
    def verify_final(self,label,gate):return final_report()
    def close(self):
        self.closed=True
        for gate in self.gates:gate.close()


class EpisodeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name).resolve()
        self.controller=Controller(self.root)
        self.tool=FixedTestTool(self.controller.verify_snapshot,self.controller.check,'a'*64)
        self.episode=Episode(self.controller,self.tool,'agent',lab.task.BASELINE)
    def prepare(self):
        e=self.episode;e.dispatch(READ,{'snapshot_id':e.sid});e.dispatch(lab.backend.NAME,{'snapshot_id':e.sid})
    def test_initial_phase_requires_both_source_and_executed_test_before_submission(self):
        e=self.episode;self.assertEqual(set(e.available()),{READ,lab.backend.NAME})
        with self.assertRaises(ValueError):e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'source':lab.task.REFERENCE})
        e.dispatch(lab.backend.NAME,{'snapshot_id':e.sid});self.assertEqual(e.available(),[READ])
        e.dispatch(READ,{'snapshot_id':e.sid});self.assertEqual(e.available(),[SUBMIT])
        self.assertEqual(self.controller.executions,1)
    def test_schema_does_not_offer_paths_or_tests_and_source_cap_is_explicit(self):
        self.prepare();schema=self.episode.tools()[0]['function']['parameters']
        self.assertEqual(set(schema['properties']),{'parent_snapshot_id','source'})
        self.assertEqual(schema['properties']['source']['maxLength'],4000);self.assertFalse(schema['additionalProperties'])
    def test_invalid_stale_outside_path_oversize_forbidden_api_and_noop_do_not_publish(self):
        self.prepare();e=self.episode;parent=e.sid;before=len(self.controller.gates)
        for args in ({'parent_snapshot_id':'0'*64,'source':lab.task.REFERENCE},
            {'parent_snapshot_id':parent,'source':lab.task.REFERENCE,'filename':'../other'},
            {'parent_snapshot_id':parent,'source':'x'*4001},{'parent_snapshot_id':parent,'source':'process.exit()'},
            {'parent_snapshot_id':parent,'source':lab.task.BASELINE}):
            with self.assertRaises(ValueError):e.dispatch(SUBMIT,args)
            self.assertEqual(e.sid,parent);self.assertEqual(len(self.controller.gates),before)
    def test_successful_submit_is_immutable_and_old_snapshot_cannot_stand_for_current_tests(self):
        self.prepare();e=self.episode;old=e.sid;gate=e.gate
        e.dispatch(SUBMIT,{'parent_snapshot_id':old,'source':lab.task.REFERENCE})
        self.assertNotEqual(e.sid,old);self.assertEqual((gate.root/lab.task.NAME).read_text(),lab.task.BASELINE)
        self.assertEqual(e.available(),[lab.backend.NAME])
        with self.assertRaises(ValueError):e.dispatch(lab.backend.NAME,{'snapshot_id':old})
        e.dispatch(lab.backend.NAME,{'snapshot_id':e.sid});self.assertEqual(e.available(),[])
        self.assertEqual(e.edits,1)
        with self.assertRaises(ValueError):e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'source':lab.task.BASELINE})
    def test_two_failed_submissions_exhaust_budget_without_third_repair(self):
        self.prepare();e=self.episode
        for i in range(2):
            e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'source':lab.task.BASELINE+'\n// revision '+str(i)})
            e.dispatch(lab.backend.NAME,{'snapshot_id':e.sid})
        self.assertEqual(e.available(),[]);self.assertEqual(e.edits,2)
        with self.assertRaises(ValueError):e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'source':lab.task.REFERENCE})
        answer={'snapshot_id':e.sid,'passed':False,'runtime_failure':False,'failed_groups':['identity']}
        result,_=e.finish({'finish_reason':'stop','message':{'role':'assistant','content':json.dumps(answer)}})
        self.assertEqual(result,answer)
    def test_secret_scan_denial_does_not_publish_child_or_replace_parent(self):
        self.prepare();e=self.episode;old=e.sid
        self.controller.scan_hook=lambda label,root:{'exit_code':1,'findings':[{}]}
        with self.assertRaises(ValueError):e.dispatch(SUBMIT,{'parent_snapshot_id':old,'source':lab.task.REFERENCE})
        self.assertEqual(e.sid,old);self.assertEqual(e.submissions,[])
        self.assertEqual(len(self.tool.registered),1)
    def test_parent_withdrawal_during_child_scan_stops_publication_and_discards_copies(self):
        self.prepare();e=self.episode;parent=e.gate;old=e.sid
        def withdraw(label,root):
            policy=json.loads(parent.policy_file.read_text());policy['active']=False;parent.policy_file.write_text(json.dumps(policy))
            return {'exit_code':0,'findings':[]}
        self.controller.scan_hook=withdraw
        with self.assertRaises(ValueError):e.dispatch(SUBMIT,{'parent_snapshot_id':old,'source':lab.task.REFERENCE})
        self.assertEqual(e.sid,old);self.assertEqual(e.submissions,[])
        self.assertTrue(all(g.cache is None for g in self.controller.gates))
    def node_final(self,source):
        if not shutil.which('node'):self.skipTest('Node required for independent acceptance controls')
        folder=Path(tempfile.mkdtemp(dir=self.root));(folder/lab.task.NAME).write_text(source)
        process=sp.Popen(['node','--max-old-space-size=64','--experimental-vm-modules',str(lab.ROOT/'cache-worker.mjs'),str(folder)],
            stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.DEVNULL,bufsize=0)
        try:
            result=lab.FinalVerifier(Protocol(process)).run();process.stdin.close();self.assertEqual(process.wait(timeout=10),0)
            result['runtime_exit']=0;return result
        finally:
            if process.poll() is None:process.kill();process.wait(timeout=5)
            process.stdout.close()
            if not process.stdin.closed:process.stdin.close()
    def test_independent_actual_node_reference_and_intended_mutations(self):
        self.assertTrue(lab.final.complete(self.node_final(lab.task.REFERENCE)))
        folding=lab.task.REFERENCE.replace('return JSON.stringify([owner, name]);','return JSON.stringify([owner.toLowerCase(), name]);')
        for source,group in ((folding,'identity_compositions'),(lab.task.MUTATIONS['old-cleanup'],'late_failure_after_success')):
            r=self.node_final(source);self.assertFalse(lab.final.complete(r));self.assertFalse(next(g['passed'] for g in r['groups'] if g['name']==group))
    def test_native_read_test_submit_test_final_with_actual_state_and_no_private_feedback(self):
        e=self.episode;work=self.root/'turns';work.mkdir();packets=[]
        def native(name,args,identifier):return {'finish_reason':'tool_calls','message':{'role':'assistant','content':'',
            'tool_calls':[{'type':'function','id':identifier,'function':{'name':name,'arguments':json.dumps(args)}}]}}
        def popen(args,**kwargs):
            packets.append(json.load(kwargs['stdin']));allowed=e.available()
            if READ in allowed:
                c=native(READ,{'snapshot_id':e.sid},'read')
                c['message']['tool_calls'].append(native(lab.backend.NAME,{'snapshot_id':e.sid},'test-old')['message']['tool_calls'][0])
            elif SUBMIT in allowed:c=native(SUBMIT,{'parent_snapshot_id':e.sid,'source':lab.task.REFERENCE},'submit')
            elif lab.backend.NAME in allowed:c=native(lab.backend.NAME,{'snapshot_id':e.sid},'test-new')
            else:
                value={'snapshot_id':e.sid,'passed':True,'runtime_failure':False,'failed_groups':[]}
                c={'finish_reason':'stop','message':{'role':'assistant','content':'```json\n'+json.dumps(value)+'\n```'}}
            kwargs['stdout'].write(json.dumps({'choices':[c],'usage':{'completion_tokens':100}}).encode());kwargs['stdout'].flush()
            return SimpleNamespace(poll=lambda:0)
        report={};session=SimpleNamespace(guard=self.controller.check,wait=lambda *a:None)
        with patch.object(lab.sp,'Popen',side_effect=popen),patch.object(lab,'effective_sampler'):
            lab.run_episode(session,'client',e,work,report)
        self.assertTrue(report['episode_completed']);self.assertTrue(report['development_passed']);self.assertEqual(e.edits,1)
        self.assertEqual(len(packets),4);self.assertEqual([p['max_tokens'] for p in packets],[768,3072,768,768])
        text=json.dumps(packets)
        for name in lab.final.GROUPS:self.assertNotIn(name,text)
        self.assertNotIn('CODING_REASONING_GUIDE',text)
    def test_final_without_mandatory_tools_or_with_wrong_verdict_rejects(self):
        e=self.episode
        with self.assertRaises(ValueError):e.finish({'finish_reason':'stop','message':{'role':'assistant','content':'{}'}})
        self.prepare();e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'source':lab.task.REFERENCE});e.dispatch(lab.backend.NAME,{'snapshot_id':e.sid})
        value={'snapshot_id':e.sid,'passed':False,'runtime_failure':False,'failed_groups':[]}
        with self.assertRaises(ValueError):e.finish({'finish_reason':'stop','message':{'role':'assistant','content':json.dumps(value)}})
    def test_qualified_tool_root_hash_checked_before_other_reads(self):
        root=self.root/Path(lab.PATH).parent;root.mkdir(parents=True);(root/'manifest.json').write_text('{}')
        with patch.object(lab.backend,'bind_navigation') as other:
            with self.assertRaises(ValueError):lab.bind_tool(self.root)
        other.assert_not_called()
    def tool_fixture(self):
        root=self.root/Path(lab.PATH).parent;root.mkdir(parents=True)
        fingerprint=lab.backend.snapshot();digest=lab.sha(json.dumps(fingerprint,sort_keys=True).encode())
        r={'stage':'fixed-test-execution-78-79','passed':True,'component_qualified':True,'native_test_tool_passed':True,
            'models_evaluated':True,'actual_test_executions':10,'model_requests_started':6,'owned_containers_cleaned':True,
            'model_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,'production_services_changed':False,
            'source_sha256':fingerprint,'profile_sha256':digest,'navigation_binding':{},'results':[],'files':{}}
        for label in ('reference','nul-key','runtime'):
            sid=lab.sha(label.encode());truth={'passed':label=='reference','kind':'runtime_failure' if label=='runtime' else 'behavioral',
                'failed_groups':['identity'] if label=='nul-key' else []}
            history=[{'execution_performed':True,'result':truth}]
            answer={'snapshot_id':sid,'passed':truth['passed'],'runtime_failure':label=='runtime','failed_groups':truth['failed_groups']}
            r['results'].append({'label':label,'snapshot_id':sid,'answer':answer,'tool_history':history})
            name='model-'+label+'/tool-history.json';p=root/name;p.parent.mkdir();p.write_text(json.dumps(history));r['files'][name]=lab.sha(p.read_bytes())
        p=root/'manifest.json';p.write_text(json.dumps(r));return p,r
    def test_complete_qualified_tool_receipt_and_native_execution_history_are_bound(self):
        p,r=self.tool_fixture()
        with patch.object(lab,'SHA',lab.sha(p.read_bytes())),patch.object(lab.backend,'bind_navigation',return_value={}),patch.object(lab,'starting_source',return_value=(lab.task.BASELINE,{})):
            self.assertEqual(lab.bind_tool(self.root)['profile_sha256'],r['profile_sha256'])
            (p.parent/'model-runtime/tool-history.json').write_text('[]')
            with self.assertRaises(ValueError):lab.bind_tool(self.root)
    def test_independent_failure_blocks_task_without_any_extra_model_repair(self):
        work=self.root/'job';work.mkdir();controller=Controller(work);controller.verify_final=lambda *a:final_report(False)
        def run(session,client,e,work,r):
            e.dispatch(READ,{'snapshot_id':e.sid});e.dispatch(lab.backend.NAME,{'snapshot_id':e.sid})
            e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'source':lab.task.REFERENCE});e.dispatch(lab.backend.NAME,{'snapshot_id':e.sid})
            r.update(episode_completed=True,development_passed=True)
            d=work/'turn-0';d.mkdir();(d/'request.json').write_text('{}');(d/'response.json').write_text(json.dumps({'usage':{'completion_tokens':1}}))
        with patch.object(lab,'EpisodeBenchmark',return_value=controller),patch.object(lab,'controls',side_effect=lambda c,t,r:r.update(submit_gateway_qualified=True)), \
             patch.object(lab,'ready_engine',return_value='engine'),patch.object(lab,'run_episode',side_effect=run) as model, \
             patch.object(lab.acquisition,'guard'),patch.object(lab,'bind_tool',return_value={}),patch.object(lab,'starting_source',return_value=(lab.task.BASELINE,{})):
            r=lab.evaluate(self.root,work,{'profile_sha256':'a'*64},True)
        self.assertFalse(r['passed']);self.assertTrue(r['development_passed']);self.assertFalse(r['independent_acceptance_passed'])
        self.assertEqual(model.call_count,1);self.assertEqual(r['status'],'blocked');self.assertFalse(r['model_qualified'])
    def test_new_marker_does_not_reset_qualified_tool_or_old_failed_attempts(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        old=self.root/'coder-tools/coder-79-once';old.write_text('qualified tool')
        with patch('sys.argv',['episode','--base',str(self.root),'--with-model']),patch.object(lab.acquisition,'guard'), \
             patch.object(lab,'bind_tool',return_value={}),patch.object(lab.compatibility,'read_acquisition'),patch.object(lab.compatibility,'verify_images'), \
             patch.object(lab,'evaluate',return_value={'passed':True}) as run:
            lab.main()
            with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(old.read_text(),'qualified tool')


    def test_combined_gateway_controls_use_private_node_checks_without_model_requests(self):
        self.controller.verify_final=lambda label,gate:self.node_final((gate.cache/lab.task.NAME).read_text())
        report={};lab.controls(self.controller,self.tool,report)
        self.assertTrue(report['submit_gateway_qualified'])
        self.assertTrue(lab.final.complete(report['private_controls']['reference']))
        self.assertFalse(lab.final.complete(report['private_controls']['case-folding']))
        self.assertFalse(lab.final.complete(report['private_controls']['old-cleanup']))

    def test_both_dynamic_output_caps_preserve_the_qualified_sampler(self):
        for cap in (768,3072):
            params={**lab.prior.previous.sampling(),'n_predict':cap,'samplers':
                ['penalties','dry','top_n_sigma','top_k','typ_p','top_p','min_p','xtc','temperature']}
            data=[{'id':0,'is_processing':False,'params':params}];directory=self.root/str(cap);directory.mkdir()
            with patch.object(lab.sp,'run',return_value=SimpleNamespace(stdout=json.dumps(data).encode())):
                result=lab.effective_sampler(SimpleNamespace(guard=lambda:None),'client',directory,cap)
            self.assertEqual(result['n_predict'],cap)
            self.assertEqual(json.loads((directory/'sampling-slots.json').read_text()),data)


    def test_starting_candidate_is_exact_bound_failed_source_not_a_reference_substitution(self):
        root=self.root/Path(lab.START_PATH).parent;root.mkdir(parents=True)
        source=lab.task.REFERENCE.replace('return JSON.stringify([owner, name]);',"return owner + ':' + name;")
        response={'choices':[{'finish_reason':'stop','message':{'role':'assistant','content':json.dumps({'files':{lab.task.NAME:source}})}}]}
        files={}
        for name,data in [('edits-baseline/'+lab.task.NAME,source.encode()),('author-baseline/response.json',json.dumps(response).encode())]:
            p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);files[name]=lab.sha(data)
        result=host({'identity'});r={'attempts':[{'arm':'baseline','verification':result}],'files':files}
        p=root/'manifest.json';p.write_text(json.dumps(r))
        with patch.object(lab,'START_SHA',lab.sha(p.read_bytes())):
            current,binding=lab.starting_source(self.root)
            self.assertEqual(current,source);self.assertEqual(binding['historical_development_groups_passed'],7)
            (root/'edits-baseline'/lab.task.NAME).write_text(lab.task.REFERENCE)
            with self.assertRaises(ValueError):lab.starting_source(self.root)


if __name__=='__main__':unittest.main()
