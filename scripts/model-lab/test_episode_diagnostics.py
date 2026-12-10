import hashlib
import json
from pathlib import Path
import subprocess as sp
import tempfile
import unittest
from unittest.mock import patch
import episode_diagnostics as d
import qualify_episode_diagnostics as lab

class DiagnosticsTests(unittest.TestCase):
    def parse(self,source):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'fresh-cache.mjs';path.write_text(source)
            worker=(lab.ROOT/'syntax-diagnostic.mjs').read_text().replace("'/candidate/fresh-cache.mjs'",json.dumps(str(path)))
            result=sp.run(['node','--experimental-vm-modules','--input-type=module','-e',worker],capture_output=True,timeout=5)
            self.assertEqual(result.returncode,0,result.stderr)
            return d.syntax_reply(result.stdout,source)
    def test_real_parser_duplicate_binding_without_error_text(self):
        source='export class FreshCache {\n async refresh() { const pending=1; let pending=2; } }'
        r=self.parse(source);self.assertEqual(r['category'],'duplicate_binding');self.assertFalse(r['syntax_valid'])
        self.assertEqual(r['source_sha256'],hashlib.sha256(source.encode()).hexdigest())
        self.assertNotIn('pending',json.dumps(r));self.assertNotIn('stack',r);self.assertEqual(r['line'],2)
    def test_valid_source_does_not_execute_throw_loop_or_emit_spoofed_logs(self):
        for text in ('while(true) {}','throw new Error("SENSITIVE_SENTINEL")','new MissingAPI()',
                     'console.log("SECRET_SENTINEL");','export class FreshCache {}'):
            r=self.parse(text);self.assertTrue(r['syntax_valid']);self.assertNotIn('SENTINEL',json.dumps(r))
    def test_unexpected_token_uses_fixed_category(self):
        self.assertEqual(self.parse('export class {')['category'],'syntax_error')
    def test_reject_untrusted_schema_overlong_duplicate_or_forged_line(self):
        for raw in (b'X'*513,b'{}',b'{"syntax_valid":true,"syntax_valid":true,"category":"none","line":null}',
            b'{"syntax_valid":true,"category":"syntax_error","line":null}',
            b'{"syntax_valid":false,"category":"syntax_error","line":true}',
            b'{"syntax_valid":false,"category":"syntax_error","line":200}',
            b'{"syntax_valid":false,"category":"SyntaxError: SECRET","line":null}',
            b'{"syntax_valid":true,"category":"none","line":null,"stack":"secret"}'):
            with self.assertRaises(ValueError):d.syntax_reply(raw,'one line')
    def test_runtime_categories_use_observed_state_not_exit_guessing(self):
        self.assertEqual(d.runtime_category(exit_code=137),'nonzero_exit')
        self.assertEqual(d.runtime_category(oom_killed=True,exit_code=137),'container_oom')
        self.assertEqual(d.runtime_category(timed_out=True),'host_deadline')
        self.assertEqual(d.runtime_category(exit_code=-9),'terminated_by_signal')
        self.assertEqual(d.runtime_category(),'runtime_unavailable')
        self.assertEqual(d.runtime_category(exit_code=0),'clean_exit_not_test_pass')
        with self.assertRaises(ValueError):d.runtime_category(exit_code=True)
    def test_phase_records_first_failure_without_exception_text(self):
        r={};t=d.Trace(r)
        with self.assertRaises(ValueError):
            with t.phase('development_tests',turn=4,submission=1):raise ValueError('SECRET_SENTINEL')
        with self.assertRaises(ValueError):
            with t.phase('cleanup'):raise ValueError('ANOTHER_SECRET')
        self.assertEqual(r['failure'],{'phase':'development_tests','turn':4,'submission':1,'code':'phase_failed'})
        self.assertNotIn('SECRET',json.dumps(r))
    def test_unchanged_submission_has_explicit_phase_and_reason(self):
        r={}
        with self.assertRaises(d.DiagnosticStop):
            with d.Trace(r).phase('validate_submission',turn=5,submission=2):d.require_changed('same','same')
        self.assertEqual(r['failure']['code'],'unchanged_source');self.assertEqual(r['failure']['turn'],5)
        d.require_changed('old','new')
    def test_unknown_phase_and_boolean_counter_rejected(self):
        for name,turn in [('raw error injected',1),('model_request',True)]:
            with self.assertRaises(ValueError):
                with d.Trace({}).phase(name,turn=turn):pass
    def fixture(self):
        source='export class FreshCache { refresh() { const x=1; let x=2; } }'
        blobs={}
        for n in (2,4):
            choice={'finish_reason':'tool_calls','message':{'tool_calls':[{'function':{'name':'submit_candidate','arguments':json.dumps({'parent_snapshot_id':'a'*64,'source':source})}}]}}
            blobs[f'turn-{n}/response.json']=json.dumps({'choices':[choice]}).encode()
        blobs['test-run-5/runtime.log']=b'SyntaxError private log'
        blobs['test-run-5/host-verification.json']=json.dumps({'passed':False,'runtime_error':'Candidate runtime exited'}).encode()
        receipt={'stage':'bounded-native-coding-80-81','passed':False,'submit_gateway_qualified':True,'episode_completed':False,
            'models_evaluated':True,'owned_containers_cleaned':True,'submissions_started':1,'repairs_used':0,'model_requests_started':5,
            'error_type':'ValueError','source_sha256':lab.old.snapshot(),'files':{k:lab.old.sha(v) for k,v in blobs.items()}}
        raw=json.dumps(receipt).encode();blobs['manifest.json']=raw
        return source,raw,blobs
    def test_saved_source_bound_to_both_native_responses_and_inventory(self):
        source,raw,blobs=self.fixture()
        fingerprint=lab.old.snapshot()
        with patch.object(lab.old,'snapshot',return_value=fingerprint),patch.object(lab,'RECEIPT_SHA',lab.old.sha(raw)),patch.object(lab,'SOURCE_SHA',lab.old.sha(source.encode())),\
             patch.object(lab.old.reuse,'read_artifact',side_effect=lambda root,name:blobs['manifest.json' if name==lab.RECEIPT else name]):
            self.assertEqual(lab.bind_saved(Path('/base'))[0],source)
            blobs['turn-4/response.json']+=b' '
            with self.assertRaises(ValueError):lab.bind_saved(Path('/base'))
    def run_offline(self, cleanup_fails=False):
        from test_coding_episode import Controller
        outer=self
        class LocalBenchmark(Controller):
            def __init__(self,base,work):
                super().__init__(work)
                self.diagnostic=work/'syntax-diagnostic.mjs'
                self.diagnostic.write_bytes((lab.ROOT/'syntax-diagnostic.mjs').read_bytes())
            def parse(self,label,gate,source):return outer.parse(source)
            def close(self):
                super().close()
                if cleanup_fails:raise ValueError('CLEANUP_SENTINEL')
        source='export class FreshCache { refresh() { const x=1; let x=2; } }'
        with tempfile.TemporaryDirectory() as directory, patch.object(lab,'Benchmark',LocalBenchmark), \
             patch.object(lab,'bind_saved',return_value=(source,{'fixture':True})), \
             patch.object(lab.old.acquisition,'guard'),patch.object(lab.old,'ready_engine',side_effect=AssertionError('No inference allowed')):
            report=lab.evaluate(Path(directory),Path(directory))
            self.assertFalse(report['models_evaluated']);self.assertEqual(report['model_requests_started'],0)
            self.assertEqual(report['actual_parse_executions'],6)
            self.assertFalse(report['candidate_qualified'])
            self.assertNotIn('SENTINEL',json.dumps(report))
            return report
    def test_complete_offline_bundle_real_node_no_inference_or_candidate_repair(self):
        r=self.run_offline();self.assertTrue(r['passed']);self.assertTrue(r['owned_containers_cleaned'])
        self.assertEqual(r['unchanged_submission_control']['failure']['code'],'unchanged_source')
    def test_cleanup_failure_invalidates_offline_qualification(self):
        r=self.run_offline(True);self.assertFalse(r['passed']);self.assertEqual(r['failure']['phase'],'cleanup')
    def test_docker_parse_mounts_only_approved_source_and_parser(self):
        from types import SimpleNamespace
        events=[]
        class Session:
            def guard(self):events.append('guard')
            def create(self,*args,**kwargs):
                events.append((args,kwargs));return 'owned'
            def wait(self,process,timeout):
                self.timeout=timeout
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'probe.stdout').write_bytes(b'{"syntax_valid":true,"category":"none","line":null}')
            b=object.__new__(lab.Benchmark);b.work=root;b.diagnostic=root/'syntax-diagnostic.mjs';b.session=Session()
            gate=SimpleNamespace(cache=root/'approved',current=lambda:events.append('current'),verify_copy=lambda:events.append('copy'))
            class Process:
                def __init__(self,*args,**kwargs):kwargs['stdout'].write(b'{"syntax_valid":true,"category":"none","line":null}')
                def poll(self):return 0
            with patch.object(lab.sp,'Popen',Process),patch.object(lab.old.isolation,'docker',side_effect=lambda *args:json.dumps([{'State':{'Running':False,'ExitCode':0,'OOMKilled':False}}]) if args[0]=='inspect' else ''):
                self.assertTrue(b.parse('probe',gate,'source')['syntax_valid'])
            creation=next(e for e in events if isinstance(e,tuple));args,kwargs=creation
            self.assertEqual(set(kwargs['mounts']),{'/candidate','/diagnostic.mjs'})
            self.assertEqual(kwargs['cpus'],1);self.assertEqual(b.session.timeout,20)
            self.assertEqual(events.count('current'),2);self.assertEqual(events.count('copy'),2)

if __name__=='__main__':unittest.main()
