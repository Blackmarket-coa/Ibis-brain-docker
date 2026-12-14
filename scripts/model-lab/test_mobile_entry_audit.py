import copy
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import audit_mobile_entry as lab
import test_mobile_compiler as fixture
from mobile_policy_fixture import launch
from reservation_verifier import Protocol

class MobileEntryAuditTests(unittest.TestCase):
    def setUp(self):
        f=fixture.MobileCompilerTests();f.setUp();self.addCleanup(f.doCleanups);self.root=f.root;self.Parent=f.Controller;self.initial=f.saved[1];outer=self
        class Controller(self.Parent):
            def __init__(self,base,work):super().__init__(base,work);self.observation_runs=0;self.observation_calls=0
            def verify_mobile(self,label,gate,private=False):
                if private:raise AssertionError('No private execution authorized')
                return super().verify_mobile(label,gate,False)
            def observe(self,label,gate):
                gate.current();gate.verify_copy();self.observation_runs+=1;files=lab.read_bundle(gate)
                with launch(gate.cache,lab.ROOT/'mobile-policy-worker.mjs') as process:
                    p=Protocol(process);out={}
                    for key,params in lab.probe_requests():self.observation_calls+=1;out[key]=lab.observation(key,p.call('run',**params))
                    process.stdin.close();outer.assertEqual(process.wait(timeout=10),0)
                gate.current();return {'source_sha256':lab.file_hashes(files),'bundle_sha256':lab.bundle_hash(files),'scope':'fixed-public-in-memory-observations','observations':out}
        self.Controller=Controller;self.controller=Controller(self.root,self.root)
    def saved(self):
        # Trusted controls derived from the reference, not reconstructed server model code.
        ref=lab.task.reference();helper=lab.task.POLICY.replace('  const flags=argv.filter(v=>v.startsWith("--"));',lab.FLAG_ANCHOR+'\n  const flags=argv.filter(v=>v==="--allow-same-build");')
        first={lab.task.ENTRY:ref[lab.task.ENTRY].replace('export { parseVersion, parseBuild } from "./version-policy.mjs"\n','').replace('  if (argv.length===0) { console.error("usage: set-version"); process.exit(2); }\n',''),lab.task.HELPER:helper}
        final={lab.task.ENTRY:ref[lab.task.ENTRY].replace(lab.GOOD_GUARD,lab.BAD_GUARD),lab.task.HELPER:helper}
        return [first,final]
    def test_counterfactuals_change_only_the_disclosed_file_and_preserve_original(self):
        source=self.saved()[1];before=copy.deepcopy(source);r=lab.diagnostic_derivatives(source)
        self.assertEqual(source,before);self.assertEqual(r['guard-only'][lab.task.HELPER],source[lab.task.HELPER]);self.assertEqual(r['flag-only'][lab.task.ENTRY],source[lab.task.ENTRY]);self.assertEqual(r['both'][lab.task.ENTRY],r['guard-only'][lab.task.ENTRY]);self.assertEqual(r['both'][lab.task.HELPER],r['flag-only'][lab.task.HELPER])
    def test_missing_or_ambiguous_transform_anchor_is_rejected(self):
        source=self.saved()[1]
        for bad in ({**source,lab.task.ENTRY:source[lab.task.ENTRY].replace(lab.BAD_GUARD,lab.GOOD_GUARD)},{**source,lab.task.HELPER:source[lab.task.HELPER]+'\n'+lab.FLAG_ANCHOR}):
            with self.assertRaises(ValueError):lab.diagnostic_derivatives(bad)
    def test_fixed_observations_show_import_exit_and_unknown_flag_acceptance(self):
        source=self.saved()[1];g=self.controller.gate('bad',source);r=self.controller.observe('bad-observations',g)['observations']
        self.assertEqual(r['import-wire'],{'returned':True,'status':2,'value':None,'project_reads':0,'project_writes':0});self.assertIsNone(r['valid-build']['value']);self.assertEqual(r['unknown-cli']['status'],0);self.assertEqual(r['unknown-cli']['project_writes'],2)
    def test_probe_summaries_do_not_copy_exception_or_log_text(self):
        raw={'returned':False,'status':0,'value':None,'files':{lab.task.GRADLE:'x',lab.task.PBX:'y'},'reads':[],'writes':[],'error':'SECRET_SENTINEL','logs':['SECRET_SENTINEL']}
        self.assertNotIn('SECRET_SENTINEL',json.dumps(lab.observation('unknown-args',raw)))
        for bad in ({**raw,'status':True},{**raw,'writes':['outside']},{**raw,'value':'unbounded'}):
            with self.assertRaises(ValueError):lab.observation('unknown-cli',bad)
    def job(self,kind='pass'):
        work=self.root/'audit';work.mkdir();parent=self.Controller
        class Controller(parent):
            def close(self):
                super().close()
                if kind=='cleanup':raise ValueError('PRIVATE_SENTINEL')
            def observe(self,label,gate):
                r=super().observe(label,gate)
                if kind=='observation' and label=='observe-saved-2':r['observations']['import-wire']['status']=0
                if kind=='hash' and label=='observe-saved-2':r['source_sha256'][lab.task.HELPER]='0'*64
                return r
        with patch.object(lab,'Benchmark',Controller),patch.object(lab,'bind_saved',side_effect=ValueError('changed') if kind=='guard' else None,return_value=(self.saved(),{})),patch.object(lab.old.acquisition,'guard'):
            r=lab.evaluate(self.root,work)
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(r));return r
    def test_public_factorial_and_observations_confirm_two_separate_causes(self):
        r=self.job();self.assertTrue(r['passed'],r.get('failure'));self.assertTrue(r['causal_diagnosis_verified']);self.assertEqual(r['actual_execution_counts'],{'syntax_runs':6,'modules_parsed':12,'public':6,'independent':0,'observation_runs':3,'observation_calls':12})
        expected={'reference':[],'saved-1':['cli_validation','wiring'],'saved-2':lab.FAILURES,'guard-only':['cli_validation'],'flag-only':lab.FAILURES,'both':[]}
        for key,groups in expected.items():self.assertEqual(r['results'][key]['public']['failed_groups'],groups)
        for k in ('models_evaluated','candidate_qualified','model_qualified','original_source_edited','historical_attempt_changed','derivatives_are_model_repairs','private_tests_run','automatic_coding_enabled','worker_connected','production_services_changed'):self.assertFalse(r[k])
        self.assertTrue(r['diagnostic_derivatives_created']);self.assertEqual(r['model_requests_started'],0)
    def test_cleanup_failure_blocks_causal_pass(self):self.assertFalse(self.job('cleanup')['passed'])
    def test_nonreproducing_observation_blocks_causal_pass(self):self.assertFalse(self.job('observation')['passed'])
    def test_stale_observation_source_hash_blocks_audit(self):self.assertFalse(self.job('hash')['passed'])
    def test_changed_historical_lineage_blocks_audit(self):self.assertFalse(self.job('guard')['passed'])
    def receipt_fixture(self):
        work=self.root/'prior';work.mkdir();outer=self;bundles=self.saved();parent=self.Parent;real=lab.previous.transport.sp.Popen
        class Controller(parent):
            def syntax(self,label,gate):
                r=super().syntax(label,gate);d=self.work/label;d.mkdir();(d/'syntax.json').write_text(json.dumps(r));return r
            def verify_mobile(self,label,gate,private=False):
                r=super().verify_mobile(label,gate,private);d=self.work/label;d.mkdir();(d/'host-verification.json').write_text(json.dumps(r));return r
        def model(session,client,e,work,report):
            def popen(args,**kw):
                if args[:3]!=['docker','exec','-i']:return real(args,**kw)
                request=json.load(kw['stdin']);allowed=e.available()
                if 'read_source' in allowed:name='read_source';arguments={'snapshot_id':e.sid}
                elif 'run_acceptance' in allowed:name='run_acceptance';arguments={'snapshot_id':e.sid}
                else:name='submit_candidate';arguments={'parent_snapshot_id':e.sid,'files':bundles[e.edits]}
                choice=lab.previous.previous.native(name,arguments,'turn-'+str(len(list(work.glob('turn-*/request.json')))))
                kw['stdout'].write(json.dumps({'choices':[choice],'usage':{'prompt_tokens':1000,'completion_tokens':100}}).encode());kw['stdout'].flush();return SimpleNamespace(poll=lambda:0)
            with patch.object(lab.previous.transport.sp,'Popen',side_effect=popen),patch.object(lab.old,'effective_sampler'):
                lab.previous.transport.run_model(SimpleNamespace(guard=session.guard,wait=lambda *a:None),client,e,work,report)
        with patch.object(lab.previous,'Benchmark',Controller),patch.object(lab.previous,'bind_compiler',return_value=(self.initial,{})),patch.object(lab.previous,'ready_engine',return_value='client'),patch.object(lab.previous,'run_model',side_effect=model),patch.object(lab.old.acquisition,'guard'):
            r=lab.previous.evaluate(self.root,work)
        self.assertFalse(r['passed']);self.assertTrue(r['episode_completed']);self.assertIsNone(r.get('error_type'));return work,r,(work/'manifest.json').read_bytes()
    def test_native_sources_compiler_reports_public_history_usage_and_diffs_are_bound(self):
        work,r,raw=self.receipt_fixture();reader=lab.old.reuse.read_artifact
        def read(root,name):return raw if name==lab.PATH else reader(work if root==(self.root/lab.PATH).parent else root,name)
        with patch.object(lab,'SHA',lab.old.sha(raw)),patch.object(lab,'PROFILE_SHA',r['profile_sha256']),patch.object(lab,'SOURCE_HASHES',[lab.file_hashes(b) for b in self.saved()]),patch.object(lab.previous,'bind_compiler',return_value=(self.initial,{})),patch.object(lab.old.reuse,'read_artifact',side_effect=read):
            source,binding=lab.bind_saved(self.root);self.assertEqual(source,self.saved());self.assertFalse(binding['historical_passed'])
            (work/'compiler-8/syntax.json').write_text('{}')
            with self.assertRaises(ValueError):lab.bind_saved(self.root)
    def test_bad_receipt_stops_before_nested_artifact_reads(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.previous,'bind_compiler') as prior:
            with self.assertRaises(ValueError):lab.bind_saved(self.root)
            prior.assert_not_called()
    def test_strict_bool_and_private_cleanup_claims_are_checked(self):
        work,r,raw=self.receipt_fixture();reader=lab.old.reuse.read_artifact;box=[raw]
        def read(root,name):return box[0] if name==lab.PATH else reader(work if root==(self.root/lab.PATH).parent else root,name)
        with patch.object(lab,'PROFILE_SHA',r['profile_sha256']),patch.object(lab,'SOURCE_HASHES',[lab.file_hashes(b) for b in self.saved()]),patch.object(lab.previous,'bind_compiler',return_value=(self.initial,{})),patch.object(lab.old.reuse,'read_artifact',side_effect=read):
            for key,value in (('passed',0),('models_evaluated',1),('owned_containers_cleaned',False),('independent_acceptance_passed',True)):
                box[0]=json.dumps({**r,key:value}).encode()
                with patch.object(lab,'SHA',lab.old.sha(box[0])):
                    with self.assertRaises(ValueError):lab.bind_saved(self.root)
    def test_second_native_source_mismatch_is_rejected(self):
        work,r,raw=self.receipt_fixture();p=work/'turn-5/response.json';response=json.loads(p.read_text());response['choices'][0]['message']['tool_calls'][0]['function']['arguments']='{}';p.write_text(json.dumps(response));r['files']['turn-5/response.json']=lab.old.sha(p.read_bytes());raw=json.dumps(r).encode();reader=lab.old.reuse.read_artifact
        def read(root,name):return raw if name==lab.PATH else reader(work if root==(self.root/lab.PATH).parent else root,name)
        with patch.object(lab,'SHA',lab.old.sha(raw)),patch.object(lab,'PROFILE_SHA',r['profile_sha256']),patch.object(lab,'SOURCE_HASHES',[lab.file_hashes(b) for b in self.saved()]),patch.object(lab.previous,'bind_compiler',return_value=(self.initial,{})),patch.object(lab.old.reuse,'read_artifact',side_effect=read):
            with self.assertRaises(ValueError):lab.bind_saved(self.root)
    def test_new_marker_preserves_failed_generation_budget(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        prior=self.root/'coder-tools/coder-104-once';prior.write_text('preserved')
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_saved',return_value=(self.saved(),{})),patch.object(lab,'evaluate',return_value={'passed':True}) as run:
            with patch('sys.argv',['audit','--base',str(self.root)]):
                lab.main()
                with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(prior.read_text(),'preserved')

if __name__=='__main__':unittest.main()
