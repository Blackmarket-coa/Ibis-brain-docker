import copy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import qualify_evidence_episode as lab
from evidence_test_tool import EvidenceTestTool
from snapshot_bound_episode import SnapshotBoundEpisode
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME
import test_native_diagnostics as native
import test_syntax_evidence as syntax
import test_model_diagnostics as transport


class EvidenceEpisodeTests(unittest.TestCase):
    def setUp(self):
        f=native.IntegrationTests();f.setUp();self.addCleanup(f.doCleanups);self.fixture=f;self.root=f.root;outer=self
        self.initial=f.broken.replace('const pendingsMap=1; let pendingsMap=2;', 'const pendingsMap=1; let pendingsMap=2; // source data')
        class Controller(f.Controller):
            def __init__(self,base,work):
                super().__init__(base,work);self.evidence_worker=work/'syntax-evidence.mjs';self.evidence_worker.write_bytes((lab.ROOT/'syntax-evidence.mjs').read_bytes())
            def parse_evidence(self,label,gate,source):
                gate.current();gate.verify_copy();return syntax.SyntaxEvidenceTests().parse(source)
        self.Controller=Controller;self.controller=Controller(self.root,self.root);self.tool=EvidenceTestTool(self.controller,'a'*64)
    def episode(self):return SnapshotBoundEpisode(self.controller,self.tool,'rich-agent',self.initial)
    def test_native_test_result_contains_exact_identifier_source_window_and_hash(self):
        e=self.episode();r=e.dispatch(NAME,{'snapshot_id':e.sid})['result']
        self.assertEqual(r['syntax']['identifier'],'pendingsMap');self.assertEqual(r['syntax']['line'],64)
        self.assertEqual(r['syntax']['source_sha256'],lab.old.sha(self.initial.encode()))
        self.assertTrue(any('let pendingsMap' in row.get('text','') for row in r['syntax']['context']))
        self.assertFalse(r['passed']);self.assertEqual(self.tool.behavioral_executions,0)
    def test_cached_nested_context_is_defensive_and_parse_is_not_repeated(self):
        e=self.episode();a=self.tool.invoke({'snapshot_id':e.sid});a['syntax']['context'][0]['text']='FORGED'
        b=self.tool.invoke({'snapshot_id':e.sid});self.assertNotIn('FORGED',json.dumps(b));self.assertEqual(self.tool.parse_executions,1)
    def test_forged_context_cannot_pass_host_reconstruction_or_be_cached(self):
        e=self.episode();original=self.controller.parse_evidence
        def forged(*args):
            r=original(*args);r['context'][0]['text']='FORGED';return r
        with patch.object(self.controller,'parse_evidence',side_effect=forged):
            with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
        self.assertNotIn(e.sid,self.tool.cache)
        with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
    def test_source_revocation_after_parse_blocks_diagnostic_release(self):
        e=self.episode();original=self.controller.parse_evidence
        def withdrawn(*args):
            r=original(*args);p=json.loads(e.gate.policy_file.read_text());p['active']=False;e.gate.policy_file.write_text(json.dumps(p));return r
        with patch.object(self.controller,'parse_evidence',side_effect=withdrawn):
            with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
        self.assertNotIn(e.sid,self.tool.cache);self.assertIsNone(e.gate.cache)
    def test_controlled_native_integration_real_node_with_private_check(self):
        r=lab.controls(self.controller,self.tool,self.root,self.initial)
        self.assertTrue(r['passed']);self.assertFalse(r['models_evaluated']);self.assertEqual(r['native_turns'],4)
        self.assertEqual(self.tool.parse_executions,2);self.assertEqual(self.tool.behavioral_executions,1)
    def test_actual_transport_forwards_context_with_no_fixture_reference_or_private_feedback(self):
        f=transport.ModelDiagnosticTests();f.setUp();self.addCleanup(f.doCleanups)
        f.controller=self.controller;f.episode=self.episode();work=self.root/'transport';work.mkdir();packets=[];r={}
        with patch.object(lab.previous.sp,'Popen',side_effect=f.process(packets)),patch.object(lab.old,'effective_sampler'):
            lab.previous.run_model(SimpleNamespace(guard=self.controller.check,wait=lambda *a:None),'client',f.episode,work,r)
        self.assertTrue(r['development_passed']);self.assertTrue(r['episode_completed'])
        feedback=[json.loads(m['content']) for m in packets[1]['messages'] if m['role']=='tool' and '"syntax"' in m['content']][0]
        self.assertEqual(feedback['result']['syntax']['identifier'],'pendingsMap');self.assertEqual(feedback['result']['syntax']['line'],64)
        self.assertNotIn('response_fixture',json.dumps(packets));self.assertNotIn(lab.old.task.REFERENCE,json.dumps(packets[0]))
        for group in lab.old.final.GROUPS:self.assertNotIn(group,json.dumps(packets))
    def run_job(self,with_model,private_pass=True,cleanup_fail=False,control_fail=False,usage=True):
        work=self.root/'job';work.mkdir();outer=self
        class Controller(self.Controller):
            def close(self):
                super().close()
                if cleanup_fail:raise ValueError('PRIVATE_ERROR')
            def verify_final(self,label,gate):
                r=super().verify_final(label,gate)
                if label=='final-independent' and not private_pass:r['groups'][0]['passed']=False;r['passed']=False
                return r
        def model(session,client,e,work,r):
            e.dispatch(READ,{'snapshot_id':e.sid});e.dispatch(NAME,{'snapshot_id':e.sid})
            e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'source':lab.old.task.REFERENCE});e.dispatch(NAME,{'snapshot_id':e.sid})
            r.update(episode_completed=True,development_passed=True)
            d=work/'turn-1';d.mkdir();(d/'request.json').write_text('{}');(d/'response.json').write_text(json.dumps({'usage':{'completion_tokens':100}} if usage else {}))
        controls=lab.controls
        if control_fail:controls=lambda *args:(_ for _ in ()).throw(ValueError('control failed'))
        binding={}
        with patch.object(lab,'Benchmark',Controller),patch.object(lab,'controls',side_effect=controls),patch.object(lab,'bind_evidence',return_value=(self.initial,binding)),\
             patch.object(lab.old.acquisition,'guard'),patch.object(lab,'ready_engine',return_value='client') as engine,patch.object(lab.previous,'run_model',side_effect=model) as run:
            r=lab.evaluate(self.root,work,binding,self.initial,with_model)
        return r,engine.call_count,run.call_count
    def test_offline_controls_never_load_engine_or_use_model(self):
        r,engines,models=self.run_job(False);self.assertTrue(r['passed']);self.assertEqual((engines,models),(0,0));self.assertFalse(r['models_evaluated'])
        self.assertEqual(r['controlled_execution_counts'],{'snapshots':2,'parses':2,'behavioral':1})
    def test_actual_execution_counts_are_separate_and_initial_model_test_is_fresh(self):
        r,engines,models=self.run_job(True);self.assertTrue(r['passed']);self.assertEqual((engines,models),(1,1))
        self.assertEqual(r['actual_model_execution_counts'],{'snapshots':2,'parses':2,'behavioral':1})
        self.assertEqual(r['total_execution_counts'],{'snapshots':4,'parses':4,'behavioral':2});self.assertEqual(r['status'],'awaiting_review')
        self.assertFalse(r['model_qualified']);self.assertFalse(r['automatic_coding_enabled'])
    def test_failed_controls_prevent_model_loading(self):
        r,e,m=self.run_job(True,control_fail=True);self.assertFalse(r['passed']);self.assertEqual((e,m),(0,0))
    def test_private_failure_blocks_without_another_generation(self):
        r,e,m=self.run_job(True,private_pass=False);self.assertFalse(r['passed']);self.assertEqual(m,1);self.assertTrue(r['development_passed'])
    def test_cleanup_failure_invalidates_task_success(self):
        r,e,m=self.run_job(True,cleanup_fail=True);self.assertFalse(r['passed']);self.assertFalse(r['owned_containers_cleaned']);self.assertNotIn('PRIVATE_ERROR',json.dumps(r))
    def test_missing_genuine_usage_cannot_qualify_model_trial(self):
        r,e,m=self.run_job(True,usage=False);self.assertFalse(r['passed']);self.assertFalse(r['models_evaluated'])
    def receipt_fixture(self):
        sources=[self.initial,self.initial+'\n',self.initial+'\n\n'];history={};r={'stage':'offline-syntax-evidence-89','passed':True,'diagnostic_evidence_qualified':True,
            'models_evaluated':False,'model_requests_started':0,'actual_parse_executions':6,'owned_containers_cleaned':True,'candidate_qualified':False,
            'model_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,'production_services_changed':False,'historical_attempt_changed':False,
            'source_sha256':lab.evidence.snapshot(),'historical_binding':history,'results':[],'files':{}}
        cases=[('initial',sources[0]),('submission-1',sources[1]),('submission-2',sources[2]),('reference',lab.old.task.REFERENCE),('syntax-other','export class FreshCache {\n'),('never-evaluate','throw new Error("RAW_ERROR_SENTINEL"); while(true) {}')]
        blobs={}
        for label,source in cases:
            diag=syntax.SyntaxEvidenceTests().parse(source);raw=json.dumps({k:diag[k] for k in ('syntax_valid','category','line','identifier')}).encode()
            name=label+'-parse.stdout';blobs[name]=raw;r['files'][name]=lab.old.sha(raw);r['results'].append({'label':label,'diagnostic':diag})
        blobs[lab.PATH]=json.dumps(r).encode();return sources,blobs
    def test_qualified_evidence_stdout_and_full_source_context_are_bound(self):
        sources,blobs=self.receipt_fixture();reader=lab.old.reuse.read_artifact
        def read(root,name):return blobs[name] if name in blobs else reader(root,name)
        with patch.object(lab,'SHA',lab.old.sha(blobs[lab.PATH])),patch.object(lab.evidence,'bind_saved',return_value=(sources,{})),patch.object(lab.old.reuse,'read_artifact',side_effect=read):
            initial,binding=lab.bind_evidence(self.root);self.assertEqual(initial,self.initial)
            blobs['initial-parse.stdout']+=b' '
            with self.assertRaises(ValueError):lab.bind_evidence(self.root)
    def test_bad_root_hash_blocks_before_other_historical_reads(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.evidence,'bind_saved') as earlier:
            with self.assertRaises(ValueError):lab.bind_evidence(self.root)
            earlier.assert_not_called()
    def test_90_91_markers_preserve_old_budgets_and_prevent_repeat(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        old=self.root/'coder-tools/coder-89-once';old.write_text('preserved')
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_evidence',return_value=(self.initial,{})),patch.object(lab,'evaluate',return_value={'passed':True}) as run,\
             patch.object(lab.old.compatibility,'read_acquisition'),patch.object(lab.old.compatibility,'verify_images'):
            for flag in ([],['--with-model']):
                with patch('sys.argv',['evidence','--base',str(self.root)]+flag):
                    lab.main()
                    with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,2)
        self.assertEqual(old.read_text(),'preserved')

if __name__=='__main__':unittest.main()
