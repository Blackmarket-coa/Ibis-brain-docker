import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch
from episode_diagnostics import Trace
import qualify_mobile_source_diagnosis_fixed as lab
import qualify_mobile_source_diagnosis as historical
import test_mobile_source_diagnosis as fixture

class CorrectedSourceDiagnosisTests(unittest.TestCase):
    def setUp(self):
        f=fixture.SourceDiagnosisTests();f.setUp();self.addCleanup(f.doCleanups);self.f=f;self.root=f.root;self.saved=f.saved;self.Controller=f.Controller
    def startup(self,module=lab,kind='warm'):
        created=[];ops=[];report={}
        def create(tag,image,args,command,**options):
            created.append({'tag':tag,'image':image,'args':args,'command':command,**options});return tag+'-id'
        session=SimpleNamespace(guard=Mock(),create=create)
        def docker(*args,**kwargs):
            ops.append(args)
            return json.dumps([{'State':{'Running':kind!='exit'}}]) if args[0]=='inspect' else ''
        health=[{'status':503},{'status':200,'body':{'status':'ok'}}] if kind=='warm' else [{'status':503}] if kind=='timeout' else [{'status':200,'body':{'status':'ok'}}]
        def invoke():return module.ready_engine(SimpleNamespace(session=session),self.root,report)
        clock=[0,601] if kind=='timeout' else [0,1] if kind=='warm' else [0]
        with patch.object(module.old.compatibility,'verify_model',return_value=self.root/'models'),patch.object(module.old.compatibility,'memory_available',return_value=300*1024**3),patch.object(module.old.acquisition,'artifacts',return_value=[{'name':'pinned-part.gguf'}]),patch.object(module.old.isolation,'docker',side_effect=docker),patch.object(module.old.compatibility,'request',side_effect=health) as request:
            if module is historical:
                with patch.object(historical,'Trace',Trace,create=True):
                    with self.assertRaisesRegex(NameError,'time'):invoke()
                self.assertEqual(request.call_count,0)
            else:
                with patch.object(module.time,'monotonic',side_effect=clock),patch.object(module.time,'sleep') as sleep:
                    if kind=='timeout':
                        with self.assertRaises(TimeoutError):invoke()
                        self.assertEqual(request.call_count,1)
                    elif kind=='exit':
                        with self.assertRaises(ValueError):invoke()
                        self.assertEqual(request.call_count,0)
                    else:
                        self.assertEqual(invoke(),'http-id');self.assertEqual(report['engine_phase'],'ready');self.assertEqual(request.call_count,len(health));self.assertEqual(sleep.call_count,1 if kind=='warm' else 0)
        return created,report,ops
    def test_original_trace_name_error_is_reproduced_before_any_engine_operation(self):
        with patch.object(historical.old.compatibility,'verify_model') as verify:
            with self.assertRaisesRegex(NameError,'Trace'):historical.ready_engine(SimpleNamespace(session=SimpleNamespace()),self.root,{})
            verify.assert_not_called()
    def test_original_latent_time_name_error_is_also_reproduced_without_docker(self):self.startup(historical)
    def test_real_corrected_startup_runs_warm_health_loop_and_keeps_pinned_resources(self):
        created,r,ops=self.startup();self.assertEqual(len(created),2);engine,client=created
        self.assertEqual(engine['image'],lab.old.isolation.ENGINE);self.assertEqual(engine['memory'],96*1024**3)
        for flag,value in (('-t','16'),('-c','8192'),('-np','1')):self.assertEqual(engine['command'][engine['command'].index(flag)+1],value)
        self.assertEqual(engine['mounts'],{'/models':(str(self.root/'models'),False)});self.assertEqual(client['network'],'container:engine-id')
        self.assertEqual([x for x in ops if x[0]=='start'],[('start','engine-id'),('start','http-id')]);self.assertNotIn('model_requests_started',r)
    def test_real_corrected_startup_enforces_health_deadline(self):self.startup(kind='timeout')
    def test_real_corrected_startup_rejects_exited_engine(self):self.startup(kind='exit')
    def prediction_job(self,kind='correct'):
        with patch.object(fixture,'lab',lab):return self.f.job(kind)
    def test_corrected_evaluator_runs_two_report_cases_with_existing_oracles(self):
        r,_,_=self.prediction_job();self.assertTrue(r['passed'],r.get('error_type'));self.assertTrue(r['startup_imports_corrected']);self.assertEqual(r['model_requests_started'],2)
    def test_wrong_predictions_remain_wrong_after_startup_fix(self):self.assertFalse(self.prediction_job('always-corrected')[0]['passed'])
    def test_truncated_reports_still_receive_no_retry(self):
        r,_,_=self.prediction_job('length');self.assertFalse(r['passed']);self.assertEqual(r['model_requests_started'],2)
    def test_sampler_failure_remains_host_failure_and_stops_after_one_request(self):
        r,_,_=self.prediction_job('sampler');self.assertFalse(r['passed']);self.assertEqual(r['model_requests_started'],1);self.assertEqual(r['error_type'],'ValueError')
    def test_cleanup_failure_still_blocks_acceptance(self):self.assertFalse(self.prediction_job('cleanup')[0]['passed'])
    def test_direct_startup_and_real_oracles_then_mocked_reports_work_together(self):
        work=self.root/'integration';work.mkdir();parent=self.Controller;outer=self;real=lab.sp.Popen;created=[];packets=[]
        class Controller(parent):
            def __init__(self,*args):
                super().__init__(*args);self.session.wait=lambda *a:None
                def create(tag,image,args,command,**options):created.append((tag,image,command,options));return tag+'-id'
                self.session.create=create
        def popen(args,**kw):
            if args[:3]!=['docker','exec','-i']:return real(args,**kw)
            request=json.load(kw['stdin']);packets.append(request);state=json.loads(request['messages'][1]['content'].split('CURRENT SOURCE (data):\n')[1]);index=len(packets)-1
            files,markers,_,expected=outer.f.source_case(index);answer=lab.fixture_answer(files,state['snapshot_id'],markers,expected)
            kw['stdout'].write(json.dumps(outer.f.response(answer)).encode());kw['stdout'].flush();return SimpleNamespace(poll=lambda:0)
        def docker(*args,**kwargs):return json.dumps([{'State':{'Running':True}}]) if args[0]=='inspect' else ''
        with patch.object(lab,'Benchmark',Controller),patch.object(lab,'bind_saved',return_value=(self.saved,{})),patch.object(lab.old.acquisition,'guard'),patch.object(lab.old.compatibility,'verify_model',return_value=self.root/'models'),patch.object(lab.old.compatibility,'memory_available',return_value=300*1024**3),patch.object(lab.old.acquisition,'artifacts',return_value=[{'name':'pinned-part.gguf'}]),patch.object(lab.old.isolation,'docker',side_effect=docker),patch.object(lab.old.compatibility,'request',return_value={'status':200,'body':{'status':'ok'}}),patch.object(lab.old,'effective_sampler'),patch.object(lab.sp,'Popen',side_effect=popen):
            r=lab.evaluate(self.root,work)
        self.assertTrue(r['passed'],r.get('error_type'));self.assertEqual(r['engine_phase'],'ready');self.assertEqual(len(created),2);self.assertEqual(len(packets),2);self.assertEqual(r['actual_execution_counts'],{'syntax_runs':2,'modules_parsed':4,'observation_runs':2,'observation_calls':8,'public':0,'independent':0})
    def failed_fixture(self):
        work=self.root/'failed';work.mkdir();parent=self.Controller
        class Controller(parent):
            def syntax(self,label,gate):
                r=super().syntax(label,gate);d=self.work/label;d.mkdir();(d/'syntax.json').write_text(json.dumps(r));return r
            def observe(self,label,gate):
                r=super().observe(label,gate);d=self.work/label;d.mkdir();(d/'observations.json').write_text(json.dumps(r));return r
        # Run the historical startup itself: it must fail before verify_model or any HTTP call.
        with patch.object(historical,'Benchmark',Controller),patch.object(historical,'bind_saved',return_value=(self.saved,{})),patch.object(lab.old.acquisition,'guard'),patch.object(lab.old.compatibility,'verify_model') as verify:
            r=historical.evaluate(self.root,work)
            verify.assert_not_called()
        self.assertEqual(r['error_type'],'NameError');self.assertEqual(r['model_requests_started'],0);return work,r
    def bound(self,work,r):
        raw=json.dumps(r).encode();reader=lab.old.reuse.read_artifact
        def read(base,name):return raw if name==lab.PATH else reader(work if base==(self.root/lab.PATH).parent else base,name)
        with patch.object(lab,'SHA',lab.old.sha(raw)),patch.object(historical,'bind_saved',return_value=(self.saved,{})),patch.object(lab.old.reuse,'read_artifact',side_effect=read):return lab.bind_saved(self.root)
    def test_exact_failed_host_receipt_sources_and_oracles_bind_without_model_grade(self):
        work,r=self.failed_fixture();saved,b=self.bound(work,r);self.assertEqual(saved,self.saved);self.assertFalse(b['prior_prediction_quality_assessed']);self.assertEqual(b['prior_model_requests'],0)
        (work/'oracle-case-b/observations.json').write_text('{}')
        with self.assertRaises(ValueError):self.bound(work,r)
    def test_actual_model_work_cannot_be_relabelled_as_this_startup_failure(self):
        work,r=self.failed_fixture()
        for key,value in (('model_requests_started',1),('models_evaluated',True),('error_type','ValueError'),('owned_containers_cleaned',False),('protocol_controls_passed',1)):
            with self.assertRaises(ValueError):self.bound(work,{**r,key:value})
    def test_failed_attempt_cannot_be_regraded_from_placeholder_zero_metrics(self):
        work,r=self.failed_fixture();r['cases']['case-a']['answer']={'fabricated':True}
        with self.assertRaises(ValueError):self.bound(work,r)
    def test_bad_receipt_hash_stops_before_nested_reads(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(historical,'bind_saved') as old:
            with self.assertRaises(ValueError):lab.bind_saved(self.root)
            old.assert_not_called()
    def test_new_marker_preserves_original_zero_inference_failure(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        prior=self.root/'coder-tools/coder-111-once';prior.write_text('preserved')
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_saved',return_value=(self.saved,{})),patch.object(lab.old.compatibility,'read_acquisition'),patch.object(lab.old.compatibility,'verify_images'),patch.object(lab,'evaluate',return_value={'passed':True}) as run,patch('sys.argv',['fixed','--base',str(self.root)]):
            lab.main()
            with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(prior.read_text(),'preserved')

if __name__=='__main__':unittest.main()
