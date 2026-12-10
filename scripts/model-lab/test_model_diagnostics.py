import copy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import qualify_model_diagnostics as lab
import qualify_native_diagnostics as integration
from diagnostic_native_episode import DiagnosticEpisode,DiagnosticTestTool
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME
import test_native_diagnostics as fixtures
import test_coding_episode as cfixtures
import test_fixed_test_tool as host
import test_episode_diagnostics as syntax


class ModelDiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.broken='export class FreshCache {}\n'+'\n'*62+'const x=1; let x=2;\n'
        outer=self
        class Controller(cfixtures.Controller):
            def __init__(self,base,work):
                super().__init__(work);self.diagnostic=work/'syntax-diagnostic.mjs'
                self.diagnostic.write_bytes((lab.ROOT/'syntax-diagnostic.mjs').read_bytes());self.runner=work/'cache-worker.mjs'
            def parse(self,label,gate,source):return syntax.DiagnosticsTests().parse(source)
        self.Controller=Controller;self.controller=Controller(self.root,self.root)
        self.tool=DiagnosticTestTool(self.controller,'a'*64)
        self.episode=DiagnosticEpisode(self.controller,self.tool,'agent',self.broken)
    def reply(self,choice):return {'choices':[choice],'usage':{'completion_tokens':100}}
    def process(self,packets,mode='success'):
        e=self.episode;real_popen=lab.sp.Popen
        def popen(args,**kwargs):
            if args[0]!='docker':return real_popen(args,**kwargs)
            packet=json.load(kwargs['stdin']);packets.append(packet);allowed=e.available()
            if READ in allowed:
                c=integration.native(READ,{'snapshot_id':e.sid},'read')
                c['message']['tool_calls']+=integration.native(NAME,{'snapshot_id':e.sid},'opening')['message']['tool_calls']
            elif SUBMIT in allowed:
                source=e.source if mode=='noop' else lab.old.task.REFERENCE
                c=integration.native(SUBMIT,{'parent_snapshot_id':e.sid,'source':source},'submit')
            elif NAME in allowed:c=integration.native(NAME,{'snapshot_id':e.sid},'test')
            else:
                answer={'snapshot_id':e.sid,'passed':True,'runtime_failure':False,'failed_groups':[]}
                c={'finish_reason':'stop','message':{'role':'assistant','content':json.dumps(answer)}}
            response=self.reply(c)
            if mode=='length':response['choices'][0]['finish_reason']='length'
            kwargs['stdout'].write(json.dumps(response).encode());kwargs['stdout'].flush()
            return SimpleNamespace(poll=lambda:0)
        return popen
    def test_live_transport_uses_shared_dispatch_and_forwards_bound_syntax_feedback(self):
        work=self.root/'live';work.mkdir();packets=[];report={}
        session=SimpleNamespace(guard=self.controller.check,wait=lambda *a:None)
        with patch.object(lab.sp,'Popen',side_effect=self.process(packets)),patch.object(lab.old,'effective_sampler') as sampler:
            lab.run_model(session,'client',self.episode,work,report)
        self.assertTrue(report['episode_completed']);self.assertTrue(report['development_passed'])
        self.assertEqual([p['max_tokens'] for p in packets],[768,3072,768,768]);self.assertEqual(sampler.call_count,4)
        feedback=json.loads(next(m['content'] for m in packets[1]['messages'] if m['role']=='tool' and 'syntax' in m['content']))
        self.assertEqual(feedback['result']['syntax']['line'],64)
        self.assertEqual(feedback['result']['syntax']['source_sha256'],lab.old.sha(self.broken.encode()))
        initial=json.dumps(packets[0]);self.assertNotIn(lab.old.task.REFERENCE,initial)
        for group in lab.old.final.GROUPS:self.assertNotIn(group,json.dumps(packets))
        self.assertNotIn('response_fixture',json.dumps(packets));self.assertNotIn('CODING_REASONING_GUIDE',initial)
        self.assertEqual(self.tool.parse_executions,2);self.assertEqual(self.tool.behavioral_executions,1)
    def test_unchanged_model_submission_records_actual_failure_phase_and_no_extra_call(self):
        work=self.root/'noop';work.mkdir();packets=[];report={}
        with patch.object(lab.sp,'Popen',side_effect=self.process(packets,'noop')),patch.object(lab.old,'effective_sampler'):
            with self.assertRaises(ValueError):lab.run_model(SimpleNamespace(guard=self.controller.check,wait=lambda *a:None),'client',self.episode,work,report)
        self.assertEqual(len(packets),2);self.assertEqual(self.episode.edits,0)
        self.assertEqual(report['failure'],{'phase':'validate_submission','turn':2,'submission':1,'code':'unchanged_source'})
    def test_truncated_response_cannot_submit_or_complete(self):
        work=self.root/'truncated';work.mkdir();packets=[];r={}
        with patch.object(lab.sp,'Popen',side_effect=self.process(packets,'length')),patch.object(lab.old,'effective_sampler'):
            with self.assertRaises(ValueError):lab.run_model(SimpleNamespace(guard=self.controller.check,wait=lambda *a:None),'client',self.episode,work,r)
        self.assertEqual(len(packets),1);self.assertEqual(self.episode.edits,0)
    def test_oversized_context_stops_before_transport_without_truncation(self):
        work=self.root/'oversized';work.mkdir();r={}
        with patch.object(lab,'packet_messages',return_value=[{'role':'user','content':'x'*48001}]),patch.object(lab.sp,'Popen') as network:
            with self.assertRaises(ValueError):lab.run_model(SimpleNamespace(guard=self.controller.check),'client',self.episode,work,r)
            network.assert_not_called()
        self.assertEqual(r['failure']['phase'],'model_request')
    def evaluate(self,private_pass=True,cleanup_fail=False,with_usage=True):
        outer=self
        class Controller(self.Controller):
            def verify_final(self,*args):return cfixtures.final_report(private_pass)
            def close(self):
                super().close()
                if cleanup_fail:raise ValueError('PRIVATE_CLEANUP_SENTINEL')
        work=self.root/'evaluate';work.mkdir()
        def run(session,client,e,work,r):
            e.dispatch(READ,{'snapshot_id':e.sid});e.dispatch(NAME,{'snapshot_id':e.sid})
            e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'source':lab.old.task.REFERENCE});e.dispatch(NAME,{'snapshot_id':e.sid})
            e.finish({'finish_reason':'stop','message':{'role':'assistant','content':json.dumps({'snapshot_id':e.sid,'passed':True,'runtime_failure':False,'failed_groups':[]})}})
            r.update(episode_completed=True,development_passed=True)
            directory=work/'turn-1';directory.mkdir();(directory/'request.json').write_text('{}')
            (directory/'response.json').write_text(json.dumps({'usage':{'completion_tokens':100}} if with_usage else {}))
        binding={'profile_sha256':'a'*64}
        with patch.object(lab,'Benchmark',Controller),patch.object(lab.integration.component,'bind_saved',return_value=(self.broken,{})),\
             patch.object(lab,'ready_engine',return_value='client'),patch.object(lab,'run_model',side_effect=run) as model,\
             patch.object(lab,'bind_integration',return_value=binding),patch.object(lab.old.acquisition,'guard'):
            r=lab.evaluate(self.root,work,binding)
        self.assertEqual(model.call_count,1);self.assertFalse(r['model_qualified']);self.assertFalse(r['candidate_qualified'])
        self.assertFalse(r['automatic_coding_enabled']);self.assertFalse(r['worker_connected'])
        self.assertNotIn('PRIVATE_CLEANUP_SENTINEL',json.dumps(r));return r
    def test_success_requires_usage_public_private_cleanup_and_keeps_qualification_open(self):
        r=self.evaluate();self.assertTrue(r['passed']);self.assertEqual(r['status'],'awaiting_review')
        self.assertEqual(r['model_requests_started'],1);self.assertEqual(r['submissions_started'],1)
    def test_independent_failure_blocks_without_additional_model_call(self):
        r=self.evaluate(False);self.assertFalse(r['passed']);self.assertTrue(r['development_passed']);self.assertEqual(r['status'],'blocked')
    def test_cleanup_failure_blocks_even_when_all_task_checks_pass(self):
        r=self.evaluate(cleanup_fail=True);self.assertFalse(r['passed']);self.assertEqual(r['failure']['phase'],'cleanup')
    def test_missing_model_usage_cannot_be_scored_as_actual_model_success(self):
        self.assertFalse(self.evaluate(with_usage=False)['passed'])
    def test_exact_integration_hash_checked_before_chain_or_model_reads(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.integration,'bind_diagnostics') as chain:
            with self.assertRaises(ValueError):lab.bind_integration(self.root)
            chain.assert_not_called()
    def integration_fixture(self):
        frozen=integration.snapshot();binding={};profile=lab.old.sha(json.dumps({'source':frozen,'diagnostic_binding':binding,'base_profile':{}},sort_keys=True).encode())
        r={'stage':'offline-native-diagnostic-integration-83','passed':True,'native_integration_fixture_passed':True,
            'models_evaluated':False,'model_requests_started':0,'controlled_native_turns':6,'controlled_submissions':2,'controlled_repairs':1,
            'actual_snapshot_executions':3,'actual_parse_executions':3,'actual_behavioral_executions':2,'owned_containers_cleaned':True,
            'model_qualified':False,'candidate_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,'production_services_changed':False,
            'source_sha256':frozen,'diagnostic_binding':binding,'profile_sha256':profile,'files':{},
            'unchanged_control':{'failure':{'phase':'validate_submission','turn':5,'submission':2,'code':'unchanged_source'}}}
        result=[{'passed':False,'failed_groups':['identity']},{'failure_code':'candidate_syntax_invalid','syntax':{'line':64,'source_sha256':lab.integration.component.SOURCE_SHA}},
            {'passed':True,'syntax':{'syntax_valid':True}}]
        blobs={'controlled-tool-history.json':json.dumps([{'tool':'run_acceptance','execution_performed':True,'result':{'result':v}} for v in result]).encode()}
        for n in range(1,7):blobs[f'fixture-turn-{n}/packet.json']=b'{}'
        final=cfixtures.final_report();r['controlled_independent_acceptance']=final;blobs['controlled-final-independent/host-verification.json']=json.dumps(final).encode()
        r['files']={n:lab.old.sha(v) for n,v in blobs.items()};blobs[lab.PATH]=json.dumps(r).encode()
        return blobs,profile
    def test_full_integration_lineage_and_native_artifacts_are_verified(self):
        blobs,profile=self.integration_fixture();original=lab.old.reuse.read_artifact
        def read(root,name):return blobs[name] if name in blobs else original(root,name)
        with patch.object(lab,'SHA',lab.old.sha(blobs[lab.PATH])),patch.object(lab,'PROFILE_SHA',profile),\
             patch.object(lab.old.reuse,'read_artifact',side_effect=read),patch.object(lab.integration,'bind_diagnostics',return_value={}),patch.object(lab.old,'bind_tool',return_value={}):
            self.assertEqual(lab.bind_integration(self.root)['profile_sha256'],profile)
            blobs['controlled-tool-history.json']+=b' '
            with self.assertRaises(ValueError):lab.bind_integration(self.root)
    def test_live_engine_keeps_pinned_resource_mount_network_and_context_profile(self):
        calls=[]
        def create(*args,**kwargs):calls.append((args,kwargs));return args[0]
        controller=SimpleNamespace(session=SimpleNamespace(guard=lambda:None,create=create))
        with patch.object(lab.old.compatibility,'verify_model',return_value=Path('/approved-model')),\
             patch.object(lab.old.compatibility,'memory_available',return_value=128*1024**3),\
             patch.object(lab.old.compatibility,'request',return_value={'status':200,'body':{'status':'ok'}}),\
             patch.object(lab.old.isolation,'docker',side_effect=lambda *a:json.dumps([{'State':{'Running':True}}]) if a[0]=='inspect' else ''):
            r={};self.assertEqual(lab.ready_engine(controller,self.root,r),'http')
        engine,http=calls
        self.assertEqual(engine[0][1],lab.old.isolation.ENGINE);self.assertEqual(engine[1]['memory'],96*1024**3)
        self.assertIsNone(engine[1]['cpus']);self.assertEqual(engine[1]['mounts'],{'/models':('/approved-model',False)})
        argv=engine[0][3];self.assertEqual(argv[argv.index('-t')+1],'16');self.assertEqual(argv[argv.index('-c')+1],'8192')
        self.assertEqual(http[1]['network'],'container:engine');self.assertEqual(http[1]['uid'],'65534:65534')
        self.assertEqual(r['engine_phase'],'ready')
    def test_marker_preserves_old_attempts_and_disallows_second_live_run(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        previous=self.root/'coder-tools/coder-81-once';previous.write_text('failed attempt preserved')
        with patch('sys.argv',['live','--base',str(self.root)]),patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_integration',return_value={}),\
             patch.object(lab.old.compatibility,'read_acquisition'),patch.object(lab.old.compatibility,'verify_images'),patch.object(lab,'evaluate',return_value={'passed':True}) as run:
            lab.main()
            with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(previous.read_text(),'failed attempt preserved')

if __name__=='__main__':unittest.main()
