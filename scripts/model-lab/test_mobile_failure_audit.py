import copy
import difflib
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import audit_mobile_failure as lab
import test_mobile_policy as fixture
from mobile_policy_fixture import launch
from reservation_verifier import Protocol

class MobileFailureAuditTests(unittest.TestCase):
    def setUp(self):
        f=fixture.MobilePolicyTests();f.setUp();self.addCleanup(f.doCleanups);self.root=f.root;outer=self
        class Controller(f.Controller):
            def __init__(self,base,work):
                super().__init__(base,work);self.syntax_worker=work/'mobile-syntax-worker.mjs';self.syntax_worker.write_bytes((lab.ROOT/'mobile-syntax-worker.mjs').read_bytes());self.syntax_runs=0;self.modules_parsed=0
            def syntax(self,label,gate):
                gate.current();gate.verify_copy();self.syntax_runs+=1;files=lab.read_bundle(gate)
                with launch(gate.cache,lab.ROOT/'mobile-syntax-worker.mjs') as process:
                    r=lab.syntax_reply(Protocol(process).call('syntax'),files);process.stdin.close();outer.assertEqual(process.wait(timeout=10),0)
                self.modules_parsed+=2;gate.current();return r
            def verify_mobile(self,label,gate,private=False):
                if private:raise AssertionError('No private execution authorized')
                try:return super().verify_mobile(label,gate,private)
                except (ValueError,AssertionError) as e:return {'passed':False,'runtime_error_type':type(e).__name__}
        self.Controller=Controller;self.controller=Controller(self.root,self.root)
    def saved(self):
        # Trusted synthetic stand-ins for unit tests, never alleged to be the actual saved model sources.
        first=lab.task.reference();first[lab.task.ENTRY]=first[lab.task.ENTRY].replace('export { parseVersion, parseBuild } from "./version-policy.mjs"\n','').replace('  if (argv.length===0) { console.error("usage: set-version"); process.exit(2); }\n','')
        second={**first,lab.task.HELPER:first[lab.task.HELPER]+'\nexport { parseVersion, parseBuild, parseArgs };\n'}
        return [first,second]
    def parse(self,files,label='parse'):
        gate=self.controller.gate(label,files);return self.controller.syntax(label+'-compile',gate)
    def test_real_compiler_distinguishes_duplicate_export_and_other_syntax(self):
        r=self.parse(self.saved()[1]);self.assertTrue(r['files'][lab.task.ENTRY]['syntax_valid']);d=r['files'][lab.task.HELPER]
        self.assertEqual(d['category'],'duplicate_export');self.assertIn(d['identifier'],('parseArgs','parseBuild','parseVersion'))
        r=self.parse({**lab.task.reference(),lab.task.HELPER:'export function {'},'other');self.assertEqual(r['files'][lab.task.HELPER]['category'],'syntax_error')
    def test_compiler_never_evaluates_loops_imports_or_spoofed_exception_names(self):
        files={lab.task.ENTRY:'while(true){}; throw {name:"SyntaxError",message:"Duplicate export of fake"};',lab.task.HELPER:'import "node:fs"; throw new Error("must never run");'}
        r=self.parse(files);self.assertTrue(all(d['syntax_valid'] for d in r['files'].values()));self.assertEqual(r['scope'],'parse-only-no-link-or-evaluation')
    def test_compiler_is_one_shot_and_rejects_arbitrary_operations(self):
        gate=self.controller.gate('single',lab.task.reference())
        with launch(gate.cache,lab.ROOT/'mobile-syntax-worker.mjs') as process:
            p=Protocol(process);p.call('syntax');p.call('syntax',expect_error=True);process.stdin.close();self.assertEqual(process.wait(timeout=10),0)
        with launch(gate.cache,lab.ROOT/'mobile-syntax-worker.mjs') as process:
            Protocol(process).call('execute',expect_error=True);process.stdin.close();self.assertEqual(process.wait(timeout=10),0)
    def test_invalid_compiler_frames_cannot_grant_parse_success(self):
        files=lab.task.reference();good={'files':{p:{'syntax_valid':True,'category':'none','identifier':None} for p in lab.PATHS},'scope':'parse-only-no-link-or-evaluation'}
        r=lab.syntax_reply(good,files);self.assertEqual(r['bundle_sha256'],lab.bundle_hash(files))
        for change in (lambda r:r['files'].pop(lab.task.HELPER),lambda r:r['files'][lab.task.ENTRY].update(syntax_valid=1),lambda r:r['files'][lab.task.HELPER].update(identifier='fake'),lambda r:r.update(scope='evaluated')):
            bad=copy.deepcopy(good);change(bad)
            with self.assertRaises(ValueError):lab.syntax_reply(bad,files)
    def job(self,kind='pass'):
        work=self.root/'audit';work.mkdir();parent=self.Controller
        class Controller(parent):
            def close(self):
                super().close()
                if kind=='cleanup':raise ValueError('PRIVATE_SENTINEL')
            def syntax(self,label,gate):
                r=super().syntax(label,gate)
                if kind=='parse' and label=='parse-saved-2':r['files'][lab.task.HELPER].update(syntax_valid=True,category='none',identifier=None)
                return r
            def verify_mobile(self,label,gate,private=False):
                r=super().verify_mobile(label,gate,private)
                if kind=='replay' and label=='bundle-test-5':r['groups'][0]['passed']=True;r['passed']=True
                return r
        with patch.object(lab,'Benchmark',Controller),patch.object(lab,'bind_saved',side_effect=ValueError('changed') if kind=='guard' else None,return_value=(self.saved(),{})),patch.object(lab.old.acquisition,'guard'):
            r=lab.evaluate(self.root,work)
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(r));return r
    def test_real_compiler_and_public_oracles_reproduce_two_distinct_failures(self):
        r=self.job();self.assertTrue(r['passed'],r.get('failure'));self.assertTrue(r['audit_completed']);self.assertTrue(r['diagnostic_verified'])
        self.assertEqual(r['actual_execution_counts'],{'syntax_runs':6,'modules_parsed':12,'public':6,'independent':0})
        self.assertEqual(r['results']['saved-1']['public']['failed_groups'],['cli_validation','wiring']);self.assertEqual(r['results']['saved-2']['public']['kind'],'runtime_failure')
        for key in ('models_evaluated','candidate_qualified','model_qualified','source_edited','historical_attempt_changed','private_tests_run','automatic_coding_enabled','worker_connected','production_services_changed'):self.assertFalse(r[key])
        self.assertEqual(r['model_requests_started'],0)
    def test_cleanup_failure_blocks_diagnostic_pass(self):self.assertFalse(self.job('cleanup')['passed'])
    def test_nonreproducing_parser_is_not_a_diagnostic_pass(self):self.assertFalse(self.job('parse')['passed'])
    def test_nonreproducing_behavior_is_not_a_diagnostic_pass(self):self.assertFalse(self.job('replay')['passed'])
    def test_changed_prior_lineage_blocks_audit(self):self.assertFalse(self.job('guard')['passed'])
    def fixture(self):
        bundles=self.saved();binding={};files=lab.previous.snapshot();profile=lab.old.sha(json.dumps({'files':files,'qualified_bundle_integration':binding},sort_keys=True).encode());blobs={}
        r={'stage':'native-mobile-bundle-model-trial-101','passed':False,'integration_controls_passed':True,'episode_completed':True,
          'first_submission_development_passed':False,'development_passed':False,'independent_acceptance_passed':False,'models_evaluated':True,
          'model_requests_started':6,'model_responses_with_usage':6,'submissions_started':2,'repairs_used':1,'owned_containers_cleaned':True,'status':'blocked',
          'model_final_requested':False,'model_qualified':False,'candidate_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
          'production_services_changed':False,'repository_files_edited':False,'real_native_files_modified':False,'source_sha256':files,
          'qualified_bundle_integration':binding,'profile_sha256':profile,'actual_model_execution_counts':{'snapshots':3,'parses':0,'behavioral':3,'independent':0},
          'controlled_execution_counts':{'snapshots':5,'parses':0,'behavioral':5,'independent':2},'submissions':[],'development_reports':[]}
        def put(n,v):blobs[n]=(v if isinstance(v,str) else json.dumps(v)).encode()
        history=[{'tool':'run_acceptance','result':{'result':{'passed':False}}}]
        for i,turn in ((1,3),(2,5)):
            source=bundles[i-1];sid=str(i)*64;parent='0'*64 if i==1 else '1'*64;hashes=lab.file_hashes(source)
            sub={'snapshot_id':sid,'parent_snapshot_id':parent,'source_sha256':hashes,'bundle_sha256':lab.bundle_hash(source)};r['submissions'].append(sub)
            result={**sub,'profile_sha256':profile,'passed':False,'kind':'behavioral' if i==1 else 'runtime_failure','failed_groups':['cli_validation','wiring'] if i==1 else []}
            if i==2:result['failure_code']='candidate_runtime_failed'
            r['development_reports'].append({'submission':i,'snapshot_id':sid,'result':result});history.append({'tool':'run_acceptance','execution_performed':True,'result':{'result':result}})
            for p in lab.PATHS:put(f'actual-agent-revision-{i}/source/'+p,source[p])
            host={'passed':False,'runtime_exit':0,'assertions':1,'groups':[{'name':g,'passed':g not in ('cli_validation','wiring')} for g in sorted(lab.task.GROUPS)]} if i==1 else {'passed':False,'runtime_error_type':'ValueError'}
            put(f'bundle-test-{i+6}/host-verification.json',host)
        for turn in range(1,7):
            args={'parent_snapshot_id':r['submissions'][0 if turn==3 else 1]['parent_snapshot_id'],'files':bundles[0 if turn==3 else 1]}
            choice={'finish_reason':'tool_calls','message':{'tool_calls':[{'function':{'name':'submit_candidate','arguments':json.dumps(args)}}]}}
            response={'choices':[choice],'usage':{'prompt_tokens':1000,'completion_tokens':100}}
            put(f'turn-{turn}/request.json',{'max_tokens':3072});put(f'turn-{turn}/response.json',response);put(f'turn-{turn}/verified-usage.json',lab.previous.verify_usage(response,3072))
        r['final_source_sha256']=lab.file_hashes(bundles[1]);r['final_bundle_sha256']=lab.bundle_hash(bundles[1]);r['final_snapshot_id']='2'*64;r['terminal_receipt']={'origin':'host-derived-bundle-terminal-v1','profile_sha256':profile,'submissions':2,'snapshot_id':'2'*64,'source_sha256':lab.file_hashes(bundles[1]),'bundle_sha256':lab.bundle_hash(bundles[1]),'runtime_failure':True,'development_passed':False,'acceptance_finalized':False,'independent_passed':None,'status':'blocked'}
        put('host-terminal.json',r['terminal_receipt']);put('tool-history.json',history)
        put('candidate.patch',''.join(''.join(difflib.unified_diff(lab.task.baseline()[p].splitlines(True),bundles[1][p].splitlines(True),fromfile='/dev/null' if p==lab.task.HELPER else 'a/'+p,tofile='b/'+p)) for p in lab.PATHS))
        r['files']={n:lab.old.sha(v) for n,v in blobs.items()};put(lab.PATH,r);return bundles,r,blobs,profile
    def test_exact_native_applied_bundles_reports_usage_history_and_patch_are_bound(self):
        bundles,r,blobs,profile=self.fixture();reader=lab.old.reuse.read_artifact
        def read(root,name):return blobs[name] if name in blobs else reader(root,name)
        with patch.object(lab,'SHA',lab.old.sha(blobs[lab.PATH])),patch.object(lab,'PROFILE_SHA',profile),patch.object(lab,'SOURCE_HASHES',[lab.file_hashes(b) for b in bundles]),patch.object(lab.previous,'bind_integration',return_value={}),patch.object(lab.old.reuse,'read_artifact',side_effect=read):
            self.assertEqual(lab.bind_saved(self.root)[0],bundles)
            blobs['actual-agent-revision-2/source/'+lab.task.HELPER]+=b' '
            with self.assertRaises(ValueError):lab.bind_saved(self.root)
    def test_bad_receipt_stops_before_prior_lineage_read(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.previous,'bind_integration') as prior:
            with self.assertRaises(ValueError):lab.bind_saved(self.root)
            prior.assert_not_called()
    def test_bool_flags_cannot_be_integer_or_claim_cleanup_or_private_success(self):
        bundles,r,blobs,profile=self.fixture();reader=lab.old.reuse.read_artifact
        def read(root,name):return blobs[name] if name in blobs else reader(root,name)
        with patch.object(lab,'PROFILE_SHA',profile),patch.object(lab,'SOURCE_HASHES',[lab.file_hashes(b) for b in bundles]),patch.object(lab.previous,'bind_integration',return_value={}),patch.object(lab.old.reuse,'read_artifact',side_effect=read):
            for key,value in (('passed',0),('owned_containers_cleaned',False),('models_evaluated',1),('independent_acceptance_passed',True)):
                blobs[lab.PATH]=json.dumps({**r,key:value}).encode()
                with patch.object(lab,'SHA',lab.old.sha(blobs[lab.PATH])):
                    with self.assertRaises(ValueError):lab.bind_saved(self.root)
    def test_native_response_and_applied_source_mismatch_is_rejected(self):
        bundles,r,blobs,profile=self.fixture();response=json.loads(blobs['turn-5/response.json']);response['choices'][0]['message']['tool_calls'][0]['function']['arguments']='{}';blobs['turn-5/response.json']=json.dumps(response).encode();r['files']['turn-5/response.json']=lab.old.sha(blobs['turn-5/response.json']);blobs[lab.PATH]=json.dumps(r).encode();reader=lab.old.reuse.read_artifact
        def read(root,name):return blobs[name] if name in blobs else reader(root,name)
        with patch.object(lab,'SHA',lab.old.sha(blobs[lab.PATH])),patch.object(lab,'PROFILE_SHA',profile),patch.object(lab,'SOURCE_HASHES',[lab.file_hashes(b) for b in bundles]),patch.object(lab.previous,'bind_integration',return_value={}),patch.object(lab.old.reuse,'read_artifact',side_effect=read):
            with self.assertRaises(ValueError):lab.bind_saved(self.root)
    def test_durable_marker_never_removes_or_repeats_101(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        prior=self.root/'coder-tools/coder-101-once';prior.write_text('preserved')
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_saved',return_value=(self.saved(),{})),patch.object(lab,'evaluate',return_value={'passed':True}) as run:
            with patch('sys.argv',['audit','--base',str(self.root)]):
                lab.main()
                with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(prior.read_text(),'preserved')

if __name__=='__main__':unittest.main()
