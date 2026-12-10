import copy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import diagnostic_native_episode as native
import qualify_native_diagnostics as lab
from episode_diagnostics import DiagnosticStop
import test_coding_episode as cfixture
import test_episode_diagnostics as dfixture
import test_fresh_cache as ffixture


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.broken='export class FreshCache {}\n'+'\n'*62+'const pendingsMap=1; let pendingsMap=2;\n'
        self.initial=lab.old.task.REFERENCE.replace('return JSON.stringify([owner, name]);',"return owner + ':' + name;")
        outer=self
        class ActualNodeController(cfixture.Controller):
            def __init__(self,base,work):
                super().__init__(work);self.diagnostic=work/'syntax-diagnostic.mjs'
                self.diagnostic.write_bytes((lab.ROOT/'syntax-diagnostic.mjs').read_bytes());self.runner=work/'cache-worker.mjs'
            def parse(self,label,gate,source):
                gate.current();gate.verify_copy();return dfixture.DiagnosticsTests().parse(source)
            def verify_snapshot(self,label,gate):
                test=ffixture.FreshCacheTests();test.root=outer.root
                return test.verify_node((gate.cache/lab.old.task.NAME).read_text())
            def verify_final(self,label,gate):
                test=cfixture.EpisodeTests();test.root=outer.root
                return test.node_final((gate.cache/lab.old.task.NAME).read_text())
        self.Controller=ActualNodeController
        self.controller=ActualNodeController(self.root,self.root)
        self.tool=native.DiagnosticTestTool(self.controller,'a'*64)
    def episode(self,source=None):return native.DiagnosticEpisode(self.controller,self.tool,'case',source or self.initial)
    def prepare(self,e):
        e.dispatch(native.READ,{'snapshot_id':e.sid});e.dispatch(native.NAME,{'snapshot_id':e.sid})
    def test_actual_node_full_controlled_syntax_failure_then_fixture_repair(self):
        r={}
        with patch.object(lab.component,'SOURCE_SHA',lab.old.sha(self.broken.encode())):
            e=lab.controlled_episode(self.controller,self.tool,self.root,self.initial,self.broken,r)
        self.assertTrue(r['episode_completed']);self.assertTrue(r['development_passed'])
        self.assertEqual(r['controlled_native_turns'],6);self.assertEqual(e.edits,2)
        self.assertEqual(self.tool.parse_executions,3);self.assertEqual(self.tool.behavioral_executions,2)
        self.assertEqual(r['unchanged_control']['failure']['code'],'unchanged_source')
        self.assertTrue(lab.old.final.complete(self.controller.verify_final('final',e.gate)))
    def test_syntax_failure_skips_behavior_and_is_source_bound(self):
        e=self.episode(self.broken);self.prepare(e)
        self.assertEqual(self.tool.behavioral_executions,0)
        self.assertEqual(e.last['syntax']['line'],64);self.assertEqual(e.last['failure_code'],'candidate_syntax_invalid')
        self.assertEqual(e.last['syntax']['source_sha256'],lab.old.sha(self.broken.encode()))
        self.assertFalse(e.last['passed']);self.assertEqual(e.last['failed_groups'],[])
    def test_cached_syntax_is_defensive_and_does_not_repeat_parse(self):
        e=self.episode(self.broken);self.prepare(e)
        r=self.tool.invoke({'snapshot_id':e.sid});r['syntax']['line']=2
        self.assertEqual(self.tool.invoke({'snapshot_id':e.sid})['syntax']['line'],64)
        self.assertEqual(self.tool.parse_executions,1)
    def test_revoked_source_cannot_release_cached_diagnostic(self):
        e=self.episode(self.broken);self.prepare(e)
        p=json.loads(e.gate.policy_file.read_text());p['active']=False;e.gate.policy_file.write_text(json.dumps(p))
        with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
        self.assertNotIn(e.sid,self.tool.cache);self.assertIsNone(e.gate.cache)
    def test_forged_source_digest_spends_budget_and_never_becomes_pass(self):
        e=self.episode(self.broken)
        with patch.object(self.controller,'parse',return_value={'syntax_valid':True,'category':'none','line':None,'source_sha256':'0'*64}):
            with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
        self.assertNotIn(e.sid,self.tool.cache)
        with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
        self.assertEqual(self.tool.executions,1)
    def test_noop_phase_and_budget_survive_rejection(self):
        e=self.episode(self.broken);self.prepare(e);r={}
        with self.assertRaises(DiagnosticStop):native.process_choice(lab.native(native.SUBMIT,{'parent_snapshot_id':e.sid,'source':self.broken},'noop'),e,set(),[],r,3)
        self.assertEqual(r['failure'],{'phase':'validate_submission','turn':3,'submission':1,'code':'unchanged_source'})
        self.assertEqual(e.edits,0)
    def test_native_batch_and_duplicate_ids_stop_before_any_edit(self):
        e=self.episode();self.prepare(e)
        for mode in ('batch','duplicate-id','duplicate-argument'):
            choice=lab.native(native.SUBMIT,{'parent_snapshot_id':e.sid,'source':lab.old.task.REFERENCE},'used')
            ids=set()
            if mode=='batch':choice['message']['tool_calls']*=2
            if mode=='duplicate-id':ids.add('used')
            if mode=='duplicate-argument':choice['message']['tool_calls'][0]['function']['arguments']='{"source":"x","source":"y"}'
            with self.assertRaises(ValueError):native.process_choice(choice,e,ids,[],{},3)
            self.assertEqual(e.edits,0)
    def test_syntax_pass_does_not_promote_behavioral_failure(self):
        e=self.episode();self.prepare(e)
        self.assertTrue(e.last['syntax']['syntax_valid']);self.assertFalse(e.last['passed']);self.assertEqual(e.last['failed_groups'],['identity'])
    def test_full_offline_integration_has_zero_model_requests(self):
        work=self.root/'job';work.mkdir()
        with patch.object(lab,'Benchmark',self.Controller),patch.object(lab,'bind_diagnostics',return_value={}),\
             patch.object(lab.old,'starting_source',return_value=(self.initial,{})),patch.object(lab.component,'bind_saved',return_value=(self.broken,{})),\
             patch.object(lab.component,'SOURCE_SHA',lab.old.sha(self.broken.encode())),patch.object(lab.old,'bind_tool',return_value={}),\
             patch.object(lab.old.acquisition,'guard'),patch.object(lab.old,'ready_engine',side_effect=AssertionError('No inference')):
            r=lab.evaluate(self.root,work,{})
        self.assertTrue(r['passed']);self.assertEqual(r['model_requests_started'],0);self.assertFalse(r['models_evaluated'])
        self.assertEqual(r['actual_parse_executions'],3);self.assertEqual(r['actual_behavioral_executions'],2)
        self.assertFalse(r['candidate_qualified']);self.assertFalse(r['model_qualified'])
    def run_failure(self,kind):
        class FailureController(self.Controller):
            def close(self):
                super().close()
                if kind=='cleanup':raise ValueError('PRIVATE_CLEANUP_MESSAGE')
            def verify_final(self,label,gate):
                result=super().verify_final(label,gate)
                if kind=='final':
                    result['groups'][0]['passed']=False;result['passed']=False
                return result
        work=self.root/'failure';work.mkdir()
        with patch.object(lab,'Benchmark',FailureController),patch.object(lab,'bind_diagnostics',return_value={}),\
             patch.object(lab.old,'starting_source',return_value=(self.initial,{})),patch.object(lab.component,'bind_saved',return_value=(self.broken,{})),\
             patch.object(lab.component,'SOURCE_SHA',lab.old.sha(self.broken.encode())),patch.object(lab.old,'bind_tool',return_value={}),patch.object(lab.old.acquisition,'guard'):
            r=lab.evaluate(self.root,work,{})
        self.assertFalse(r['passed']);self.assertFalse(r['models_evaluated']);self.assertEqual(r['actual_parse_executions'],3)
        self.assertNotIn('PRIVATE_CLEANUP_MESSAGE',json.dumps(r));return r
    def test_independent_final_failure_blocks_despite_public_control_pass(self):
        r=self.run_failure('final');self.assertTrue(r['development_passed']);self.assertEqual(r['failure']['phase'],'independent_acceptance')
    def test_cleanup_failure_invalidates_successful_controlled_integration(self):
        r=self.run_failure('cleanup');self.assertTrue(r['native_integration_fixture_passed']);self.assertFalse(r['owned_containers_cleaned'])
    def test_withdrawal_during_parse_blocks_release_and_discards_copy(self):
        e=self.episode(self.broken);original=self.controller.parse
        def parse(*args):
            result=original(*args);p=json.loads(e.gate.policy_file.read_text());p['active']=False;e.gate.policy_file.write_text(json.dumps(p));return result
        with patch.object(self.controller,'parse',side_effect=parse):
            with self.assertRaises(ValueError):self.tool.invoke({'snapshot_id':e.sid})
        self.assertNotIn(e.sid,self.tool.cache);self.assertIsNone(e.gate.cache)
    def diagnostic_fixture(self):
        # Binding artifact fixture is synthetic; actual server receipt remains immutable.
        texts=[('reference',lab.old.task.REFERENCE),('saved-duplicate',self.broken),('unexpected-token','export class FreshCache {\n'),
            ('never-evaluate','throw new Error("DO_NOT_RELEASE"); while(true) {}'),('missing-api','new MissingAPI();'),('spoof-log','console.error("SyntaxError: SECRET_SENTINEL");')]
        blobs={};results=[]
        for label,text in texts:
            d=dfixture.DiagnosticsTests().parse(text);raw=json.dumps({k:d[k] for k in ('syntax_valid','category','line')}).encode()
            blobs[label+'.stdout']=raw;results.append({'label':label,'diagnostic':d})
        r={'stage':'offline-episode-diagnostics-82','passed':True,'diagnostic_profile_qualified':True,'models_evaluated':False,
            'model_requests_started':0,'actual_parse_executions':6,'owned_containers_cleaned':True,'candidate_qualified':False,
            'automatic_coding_enabled':False,'production_services_changed':False,'historical_attempt_changed':False,
            'source_sha256':{n:lab.old.sha((lab.ROOT/n).read_bytes()) for n in ('episode_diagnostics.py','syntax-diagnostic.mjs','qualify_episode_diagnostics.py')},
            'historical_binding':{},'results':results,'files':{n:lab.old.sha(b) for n,b in blobs.items()},
            'unchanged_submission_control':{'failure':{'phase':'validate_submission','turn':5,'submission':2,'code':'unchanged_source'}}}
        blobs[lab.PATH]=json.dumps(r).encode();return blobs
    def test_binding_rejects_changed_receipt_before_saved_sources(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.component,'bind_saved') as saved:
            with self.assertRaises(ValueError):lab.bind_diagnostics(self.root)
            saved.assert_not_called()
    def test_binding_checks_each_actual_parser_artifact_and_schema(self):
        blobs=self.diagnostic_fixture();reader=lab.old.reuse.read_artifact
        def read(root,name):return blobs[name] if name in blobs else reader(root,name)
        with patch.object(lab,'SHA',lab.old.sha(blobs[lab.PATH])),patch.object(lab.old.reuse,'read_artifact',side_effect=read),\
             patch.object(lab.component,'bind_saved',return_value=(self.broken,{})):
            self.assertEqual(lab.bind_diagnostics(self.root)['sha256'],lab.old.sha(blobs[lab.PATH]))
            blobs['saved-duplicate.stdout']+=b' '
            with self.assertRaises(ValueError):lab.bind_diagnostics(self.root)
    def test_new_marker_never_resets_previous_budget(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        old=self.root/'coder-tools/coder-81-once';old.write_text('preserved')
        with patch('sys.argv',['integration','--base',str(self.root)]),patch.object(lab.old.acquisition,'guard'),\
             patch.object(lab,'bind_diagnostics',return_value={}),patch.object(lab,'evaluate',return_value={'passed':True}) as evaluate:
            lab.main()
            with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(evaluate.call_count,1)
        self.assertEqual(old.read_text(),'preserved')

if __name__=='__main__':unittest.main()
