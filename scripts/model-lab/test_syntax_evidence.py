import copy
import json
from pathlib import Path
import subprocess as sp
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import qualify_syntax_evidence as lab
from syntax_evidence import evidence_reply
import test_coding_episode as gates


class SyntaxEvidenceTests(unittest.TestCase):
    def parse(self,source):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'fresh-cache.mjs';path.write_text(source)
            worker=(lab.ROOT/'syntax-evidence.mjs').read_text().replace("'/candidate/fresh-cache.mjs'",json.dumps(str(path)))
            p=sp.run(['node','--experimental-vm-modules','--input-type=module','-e',worker],capture_output=True,timeout=5)
            self.assertEqual(p.returncode,0,p.stderr);return evidence_reply(p.stdout,source)
    def broken(self,name='pendingsMap',line=64):
        return 'export class FreshCache {}\n'+'\n'*(line-2)+f'const {name}=1; let {name}=2;\n'
    def test_real_parser_identifier_and_exact_source_window(self):
        source='export class FreshCache {\n refresh() {\n const pendingsMap=1;\n let pendingsMap=2;\n }\n}\n'
        r=self.parse(source);self.assertEqual(r['category'],'duplicate_binding');self.assertEqual(r['identifier'],'pendingsMap');self.assertEqual(r['line'],4)
        lines=source.split('\n')
        self.assertEqual(r['context'],[{'line':n,'text':lines[n-1]} for n in range(2,7)])
        self.assertEqual(r['source_sha256'],lab.old.sha(source.encode()));self.assertEqual(r['context_scope'],'untrusted-approved-source-lines')
        self.assertNotIn('stack',r);self.assertNotIn('message',r)
    def test_name_is_parser_derived_not_hardcoded_to_expected_model_prose(self):
        r=self.parse(self.broken('actualName'));self.assertEqual(r['identifier'],'actualName');self.assertNotEqual(r['identifier'],'innerPromise')
    def test_valid_throw_loop_and_spoofed_errors_never_execute(self):
        for source in ('while(true) {}','throw new Error("RAW_ERROR_SENTINEL")','new MissingAPI()','console.log("SyntaxError injected");'):
            r=self.parse(source);self.assertTrue(r['syntax_valid']);self.assertIsNone(r['identifier']);self.assertEqual(r['context'],[])
            self.assertNotIn('RAW_ERROR_SENTINEL',json.dumps(r))
    def test_nonduplicate_syntax_error_has_location_and_no_guessed_name(self):
        r=self.parse('export class FreshCache {\n');self.assertEqual(r['category'],'syntax_error');self.assertEqual(r['line'],2);self.assertIsNone(r['identifier'])
    def test_long_unicode_lines_are_omitted_not_forged_or_silently_truncated(self):
        source='//'+('漢'*100)+'\nconst x=1; let x=2;\n'
        r=self.parse(source);self.assertTrue(r['context_has_omissions']);self.assertEqual(r['context'][0],{'line':1,'omitted':True})
        self.assertEqual(r['context'][1]['text'],'const x=1; let x=2;')
    def test_malformed_duplicate_forged_identifier_and_extra_excerpts_reject(self):
        source='const x=1; let x=2;';good={'syntax_valid':False,'category':'duplicate_binding','line':1,'identifier':'x'}
        variants=[{**good,'identifier':'../secret'},{**good,'identifier':'not_in_source'},{**good,'identifier':True},
            {**good,'context':[{'text':'forged'}]},{**good,'line':99},{**good,'syntax_valid':True},{**good,'category':'syntax_error'}]
        for r in variants:
            with self.assertRaises(ValueError):evidence_reply(json.dumps(r).encode(),source)
        for raw in (b'X'*1025,b'{"syntax_valid":true,"syntax_valid":false}'):
            with self.assertRaises(ValueError):evidence_reply(raw,source)
    def fixture(self):
        sources=[self.broken(),self.broken('firstName'),self.broken(line=65)];hashes=[lab.old.sha(s.encode()) for s in sources]
        prior={};r={'stage':'snapshot-bound-native-continuation-87-88','passed':False,'snapshot_schema_controls_passed':True,'episode_completed':False,
            'models_evaluated':True,'model_requests_started':7,'model_responses_with_usage':7,'submissions_started':2,'repairs_used':1,
            'actual_snapshot_executions':3,'actual_parse_executions':3,'actual_behavioral_executions':0,'owned_containers_cleaned':True,'error_type':'ValueError',
            'source_sha256':lab.previous.snapshot(),'failed_attempt_binding':prior,'failure':{'phase':'development_tests','turn':7,'submission':2,'code':'phase_failed'},
            'submissions':[],'development_reports':[],'files':{},'final_source_sha256':hashes[-1],'final_snapshot_id':'c'*64}
        blobs={};parents=['a'*64,'b'*64];children=['b'*64,'c'*64]
        for i,turn in enumerate((3,5),1):
            args={'parent_snapshot_id':parents[i-1],'source':sources[i]}
            choice={'finish_reason':'tool_calls','message':{'tool_calls':[{'function':{'name':'submit_candidate','arguments':json.dumps(args)}}]}}
            blobs[f'turn-{turn}/response.json']=json.dumps({'choices':[choice]}).encode();blobs[f'actual-agent-revision-{i}/source/fresh-cache.mjs']=sources[i].encode()
            r['submissions'].append({'parent_snapshot_id':parents[i-1],'snapshot_id':children[i-1],'source_sha256':hashes[i]})
            result={'snapshot_id':children[i-1],'passed':False,'failure_code':'candidate_syntax_invalid','syntax':{'category':'duplicate_binding','source_sha256':hashes[i],'line':64 if i==1 else 65}}
            r['development_reports'].append({'submission':i,'result':result})
        blobs['turn-7/response.json']=json.dumps({'choices':[{'finish_reason':'length','message':{'content':'<tool_call>NOT_NATIVE</tool_call>'}}]}).encode()
        r['files']={n:lab.old.sha(v) for n,v in blobs.items()};blobs[lab.PATH]=json.dumps(r).encode();return sources,hashes,blobs
    def test_saved_native_source_matches_actual_applied_versions_and_receipt(self):
        sources,hashes,blobs=self.fixture();reader=lab.old.reuse.read_artifact
        def read(root,name):return blobs[name] if name in blobs else reader(root,name)
        with patch.object(lab,'SHA',lab.old.sha(blobs[lab.PATH])),patch.object(lab,'HASHES',hashes),patch.object(lab.previous,'bind_failed',return_value=({},{})),\
             patch.object(lab.component,'bind_saved',return_value=(sources[0],{})),patch.object(lab.old.reuse,'read_artifact',side_effect=read):
            actual,binding=lab.bind_saved(Path('/base'));self.assertEqual(actual,sources);self.assertFalse(binding['final_text_applied'])
            blobs['actual-agent-revision-2/source/fresh-cache.mjs']+=b' '
            with self.assertRaises(ValueError):lab.bind_saved(Path('/base'))
    def test_bad_root_hash_blocks_before_reading_other_historical_artifacts(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.previous,'bind_failed') as prior:
            with self.assertRaises(ValueError):lab.bind_saved(Path('/base'))
            prior.assert_not_called()
    def run_offline(self,cleanup_fail=False):
        outer=self;sources=[self.broken(),self.broken('firstName'),self.broken(line=65)]
        class Controller(gates.Controller):
            def __init__(self,base,work):
                super().__init__(work);self.evidence_worker=work/'syntax-evidence.mjs';self.evidence_worker.write_bytes((lab.ROOT/'syntax-evidence.mjs').read_bytes())
            def parse_evidence(self,label,gate,source):gate.current();gate.verify_copy();return outer.parse(source)
            def close(self):
                super().close()
                if cleanup_fail:raise ValueError('PRIVATE_ERROR_SENTINEL')
        with tempfile.TemporaryDirectory() as directory,patch.object(lab,'Benchmark',Controller),patch.object(lab,'bind_saved',return_value=(sources,{})),\
             patch.object(lab.old.acquisition,'guard'),patch.object(lab.previous,'ready_engine',side_effect=AssertionError('No model')):
            r=lab.evaluate(Path(directory),Path(directory))
        self.assertFalse(r['models_evaluated']);self.assertEqual(r['model_requests_started'],0);self.assertEqual(r['actual_parse_executions'],6)
        self.assertFalse(r['candidate_qualified']);self.assertNotIn('PRIVATE_ERROR_SENTINEL',json.dumps(r));return r
    def test_complete_offline_replay_uses_actual_node_and_never_loads_model(self):
        r=self.run_offline();self.assertTrue(r['passed']);self.assertEqual(r['results'][1]['diagnostic']['identifier'],'firstName')
        self.assertEqual(r['results'][2]['diagnostic']['identifier'],'pendingsMap')
    def test_cleanup_failure_invalidates_successful_diagnostics(self):
        r=self.run_offline(True);self.assertFalse(r['passed']);self.assertFalse(r['owned_containers_cleaned'])
    def test_parser_container_receives_only_readonly_source_and_trusted_worker(self):
        events=[]
        class Session:
            def guard(self):events.append('guard')
            def create(self,*args,**kwargs):events.append((args,kwargs));return 'owned'
            def wait(self,p,timeout):self.timeout=timeout
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);controller=object.__new__(lab.Benchmark);controller.work=root;controller.evidence_worker=root/'evidence.mjs';controller.session=Session()
            gate=SimpleNamespace(cache=root/'approved',current=lambda:events.append('current'),verify_copy=lambda:events.append('copy'))
            class Process:
                def __init__(self,*args,**kwargs):kwargs['stdout'].write(b'{"syntax_valid":true,"category":"none","line":null,"identifier":null}')
                def poll(self):return 0
            with patch.object(lab.sp,'Popen',Process),patch.object(lab.old.isolation,'docker',side_effect=lambda *a:json.dumps([{'State':{'Running':False,'ExitCode':0,'OOMKilled':False}}]) if a[0]=='inspect' else ''):
                self.assertTrue(controller.parse_evidence('case',gate,'export class FreshCache {}')['syntax_valid'])
            args,kwargs=next(e for e in events if isinstance(e,tuple))
            self.assertEqual(set(kwargs['mounts']),{'/candidate','/evidence.mjs'});self.assertTrue(all(not v[1] for v in kwargs['mounts'].values()))
            self.assertEqual(kwargs['memory'],256*1024**2);self.assertEqual(kwargs['cpus'],1);self.assertEqual(events.count('current'),2)
    def test_new_marker_preserves_failed_episode_and_disallows_repeat(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for n in ('models','coder-tools','fbm-coder-19'):(root/n).mkdir()
            previous=root/'coder-tools/coder-88-once';previous.write_text('preserved')
            with patch('sys.argv',['evidence','--base',str(root)]),patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_saved',return_value=([],{})),patch.object(lab,'evaluate',return_value={'passed':True}) as run:
                lab.main()
                with self.assertRaises(FileExistsError):lab.main()
                self.assertEqual(run.call_count,1)
            self.assertEqual(previous.read_text(),'preserved')

if __name__=='__main__':unittest.main()
