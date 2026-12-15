import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch
import qualify_mobile_source_baseline as lab
import qualify_mobile_source_diagnosis_fixed as fixed
import test_mobile_source_diagnosis as fixture

class CachedBaselineTests(unittest.TestCase):
    def setUp(self):
        f=fixture.SourceDiagnosisTests();f.setUp();self.addCleanup(f.doCleanups);self.f=f;self.root=f.root
    def job(self,kind='correct'):
        with patch.object(fixture,'lab',lab):return self.f.job(kind)
    def test_same_two_real_execution_oracles_and_mocked_transport_reports(self):
        r,_,packets=self.job();self.assertTrue(r['passed'],r.get('error_type'));self.assertTrue(r['comparison_completed'])
        self.assertEqual(r['baseline_model_sha256'],lab.old.isolation.MODEL_SHA)
        self.assertEqual(r['actual_execution_counts'],{'syntax_runs':2,'modules_parsed':4,'observation_runs':2,'observation_calls':8,'public':0,'independent':0})
        self.assertTrue(r['sealed_next_failure_preserved']);self.assertFalse(r['reviewer_qualified']);self.assertEqual(len(packets),2)
    def test_model_swap_does_not_relax_wrong_predictions(self):self.assertFalse(self.job('always-corrected')[0]['passed'])
    def test_citation_failure_still_rejected_without_retry(self):self.assertEqual(self.job('quote')[0]['metrics']['protocol_valid_cases'],1)
    def test_truncation_still_rejected_without_retry(self):self.assertEqual(self.job('length')[0]['metrics']['protocol_valid_cases'],0)
    def test_sampler_failure_still_stops_after_first_request(self):self.assertEqual(self.job('sampler')[0]['model_requests_started'],1)
    def test_cleanup_failure_still_blocks(self):self.assertFalse(self.job('cleanup')[0]['passed'])
    def test_final_lineage_failure_still_blocks(self):self.assertFalse(self.job('guard')[0]['passed'])
    def test_existing_digest_is_checked_and_changed_or_symlinked_weights_rejected(self):
        (self.root/'models').mkdir();model=self.root/'models'/lab.MODEL_NAME;model.write_bytes(b'GGUF-test');guard=Mock()
        with patch.object(lab.old.isolation,'MODEL_SHA',lab.old.sha(b'GGUF-test')):self.assertEqual(lab.verify_baseline(self.root,guard),model)
        self.assertGreater(guard.call_count,0)
        with self.assertRaises(ValueError):lab.verify_baseline(self.root,guard)
        model.unlink();target=self.root/'target';target.write_bytes(b'GGUF-test');model.symlink_to(target)
        with self.assertRaises(ValueError):lab.verify_baseline(self.root,guard)
    def startup(self,kind='warm'):
        model=self.root/'model';model.write_text('weights');created=[];r={}
        def create(tag,image,args,command,**options):created.append((tag,image,args,command,options));return tag
        session=SimpleNamespace(guard=Mock(),create=create)
        def docker(*args):return json.dumps([{'State':{'Running':kind!='exit'}}]) if args[0]=='inspect' else ''
        health=[{'status':503},{'status':200,'body':{'status':'ok'}}] if kind=='warm' else [{'status':503}]
        with patch.object(lab,'verify_baseline',return_value=model),patch.object(lab.old.compatibility,'memory_available',return_value=300*1024**3),patch.object(lab.old.isolation,'docker',side_effect=docker),patch.object(lab.old.compatibility,'request',side_effect=health),patch.object(lab.time,'monotonic',side_effect=[0,601] if kind=='timeout' else [0,1]),patch.object(lab.time,'sleep'):
            if kind=='warm':self.assertEqual(lab.ready_engine(SimpleNamespace(session=session),self.root,r),'http')
            else:
                with self.assertRaises(TimeoutError if kind=='timeout' else ValueError):lab.ready_engine(SimpleNamespace(session=session),self.root,r)
        return created,r
    def test_direct_baseline_startup_uses_same_resources_and_pinned_runtime(self):
        created,r=self.startup();engine=created[0];self.assertEqual(engine[1],lab.old.isolation.ENGINE);self.assertEqual(engine[4]['memory'],96*1024**3)
        for flag,value in (('-t','16'),('-c','8192'),('-np','1'),('-b','128'),('-ub','128')):self.assertEqual(engine[3][engine[3].index(flag)+1],value)
        self.assertEqual(engine[3][1],'/model.gguf');self.assertEqual(r['engine_phase'],'ready')
    def test_real_startup_health_timeout(self):self.startup('timeout')
    def test_real_startup_engine_exit(self):self.startup('exit')
    def integrated(self,mutate=False):
        model=self.root/'model';model.write_text('weights')
        work=self.root/'integration';work.mkdir();parent=self.f.Controller;outer=self;real=lab.sp.Popen;created=[];packets=[]
        class Controller(parent):
            def __init__(self,*args):
                super().__init__(*args);self.session.wait=lambda *a:None
                def create(tag,image,args,command,**options):created.append((tag,image,command,options));return tag+'-id'
                self.session.create=create
            def close(self):
                super().close()
                if mutate:model.write_text("changed weights")
        def popen(args,**kw):
            if args[:3]!=['docker','exec','-i']:return real(args,**kw)
            request=json.load(kw['stdin']);packets.append(request);state=json.loads(request['messages'][1]['content'].split('CURRENT SOURCE (data):\n')[1]);index=len(packets)-1
            files,markers,_,expected=outer.f.source_case(index);answer=lab.fixture_answer(files,state['snapshot_id'],markers,expected)
            kw['stdout'].write(json.dumps(outer.f.response(answer)).encode());kw['stdout'].flush();return SimpleNamespace(poll=lambda:0)
        def docker(*args,**kwargs):return json.dumps([{'State':{'Running':True}}]) if args[0]=='inspect' else ''
        with patch.object(lab,'Benchmark',Controller),patch.object(lab,'bind_saved',return_value=(self.f.saved,{})),patch.object(lab.old.acquisition,'guard'),patch.object(lab,'verify_baseline',return_value=model),patch.object(lab.old.compatibility,'memory_available',return_value=300*1024**3),patch.object(lab.old.isolation,'docker',side_effect=docker),patch.object(lab.old.compatibility,'request',return_value={'status':200,'body':{'status':'ok'}}),patch.object(lab.old,'effective_sampler'),patch.object(lab.sp,'Popen',side_effect=popen):
            r=lab.evaluate(self.root,work)
        self.assertEqual(r['passed'],not mutate);self.assertEqual(r['comparison_completed'],not mutate);self.assertEqual(r['engine_phase'],'ready');self.assertEqual(len(created),2);self.assertEqual(len(packets),2);self.assertEqual(r['actual_execution_counts'],{'syntax_runs':2,'modules_parsed':4,'observation_runs':2,'observation_calls':8,'public':0,'independent':0})
        if mutate:self.assertEqual(r['guard_error_type'],'ValueError')
    def test_direct_startup_and_real_oracles_then_mocked_reports_work_together(self):self.integrated()
    def test_changed_model_blocks_finalization_even_after_correct_reports(self):self.integrated(True)
    def sealed(self):
        parent=self.f.Controller
        class Controller(parent):
            def syntax(self,label,gate):
                r=super().syntax(label,gate);d=self.work/label;d.mkdir();(d/'syntax.json').write_text(json.dumps(r));return r
            def observe(self,label,gate):
                r=super().observe(label,gate);d=self.work/label;d.mkdir();(d/'observations.json').write_text(json.dumps(r));return r
        self.f.Controller=Controller
        with patch.object(fixture,'lab',fixed):r,_,_=self.f.job('length')
        r['engine_phase']='ready';work=self.root/'job'
        # Fixture transport normally writes usage through the production request_once.
        return work,r
    def bound(self,work,r):
        raw=json.dumps(r).encode();reader=lab.old.reuse.read_artifact
        def read(base,name):return raw if name==lab.PATH else reader(work if base==(self.root/lab.PATH).parent else base,name)
        with patch.object(lab,'SHA',lab.old.sha(raw)),patch.object(fixed,'bind_saved',return_value=(self.f.saved,{})),patch.object(lab.old.reuse,'read_artifact',side_effect=read):return lab.bind_saved(self.root)
    def test_sealed_next_invalid_reports_sources_requests_and_execution_evidence_bind(self):
        work,r=self.sealed();saved,b=self.bound(work,r);self.assertEqual(saved,self.f.saved);self.assertEqual(b['prior_model_requests'],2)
        (work/'model-case-a/response.json').write_text('{}')
        with self.assertRaises(ValueError):self.bound(work,r)
    def test_regraded_or_incomplete_previous_result_cannot_bind(self):
        work,r=self.sealed()
        for key,value in (('passed',True),('model_requests_started',1),('engine_phase',None),('models_evaluated',False),('owned_containers_cleaned',False)):
            with self.assertRaises(ValueError):self.bound(work,{**r,key:value})
    def test_bad_receipt_digest_stops_before_prior_chain(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(fixed,'bind_saved') as prior:
            with self.assertRaises(ValueError):lab.bind_saved(self.root)
            prior.assert_not_called()
    def test_new_once_marker_preserves_previous_marker(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        prior=self.root/'coder-tools/coder-112-once';prior.write_text('preserved')
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_saved',return_value=(self.f.saved,{})),patch.object(lab.old.compatibility,'read_acquisition'),patch.object(lab.old.compatibility,'verify_images'),patch.object(lab,'evaluate',return_value={'passed':True}) as run,patch('sys.argv',['baseline','--base',str(self.root)]):
            lab.main()
            with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(prior.read_text(),'preserved')

if __name__=='__main__':unittest.main()
