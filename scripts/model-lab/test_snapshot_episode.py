import copy
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch
import qualify_snapshot_episode as lab
from snapshot_bound_episode import SnapshotBoundEpisode,bind_schema_targets
import test_model_diagnostics as fixtures
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME


class SnapshotEpisodeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.assigned='a'*64;self.wrong='a'*31+'b'+'a'*32
    def definitions(self,names):
        from coding_episode import Episode
        return Episode.tools(SimpleNamespace(available=lambda:names))
    def test_read_test_and_parent_fields_have_exact_singleton_enum(self):
        definitions=self.definitions([READ,NAME,SUBMIT]);before=copy.deepcopy(definitions)
        result=bind_schema_targets(definitions,self.assigned)
        for t in result:
            name=t['function']['name'];s=t['function']['parameters'];key='parent_snapshot_id' if name==SUBMIT else 'snapshot_id'
            self.assertEqual(s['properties'][key]['enum'],[self.assigned]);self.assertNotIn(self.wrong,s['properties'][key]['enum'])
            self.assertFalse(s['additionalProperties'])
        self.assertEqual(result[2]['function']['parameters']['properties']['source']['maxLength'],4000)
        self.assertEqual(definitions,before)
    def test_unknown_widened_target_schema_or_invalid_current_id_rejects(self):
        for sid in (self.assigned[:-1],'../path',None,'G'*64):
            with self.assertRaises(ValueError):bind_schema_targets(self.definitions([READ]),sid)
        for change in ('name','extra','additional','required'):
            d=self.definitions([READ]);f=d[0]['function'];s=f['parameters']
            if change=='name':f['name']='shell'
            if change=='extra':s['properties']['path']={'type':'string'}
            if change=='additional':s['additionalProperties']=True
            if change=='required':s['required']=[]
            with self.assertRaises(ValueError):bind_schema_targets(d,self.assigned)
    def fixture(self):
        f=fixtures.ModelDiagnosticTests();f.setUp();self.addCleanup(f.doCleanups)
        f.episode=SnapshotBoundEpisode(f.controller,f.tool,'bound-agent',f.broken);return f
    def test_new_child_updates_enum_and_old_target_cannot_be_reused(self):
        f=self.fixture();e=f.episode;old=e.sid
        self.assertTrue(all(t['function']['parameters']['properties']['snapshot_id']['enum']==[old] for t in e.tools()))
        e.dispatch(READ,{'snapshot_id':old});e.dispatch(NAME,{'snapshot_id':old})
        self.assertEqual(e.tools()[0]['function']['parameters']['properties']['parent_snapshot_id']['enum'],[old])
        e.dispatch(SUBMIT,{'parent_snapshot_id':old,'source':lab.old.task.REFERENCE})
        self.assertNotEqual(e.sid,old);self.assertEqual(e.tools()[0]['function']['parameters']['properties']['snapshot_id']['enum'],[e.sid])
        with self.assertRaises(ValueError):e.dispatch(NAME,{'snapshot_id':old})
    def test_actual_transport_contains_exact_enums_through_every_phase(self):
        f=self.fixture();work=f.root/'wire';work.mkdir();packets=[];r={};initial=f.episode.sid
        with patch.object(lab.sp,'Popen',side_effect=f.process(packets)),patch.object(lab.old,'effective_sampler'):
            lab.run_model(SimpleNamespace(guard=f.controller.check,wait=lambda *a:None),'client',f.episode,work,r)
        self.assertTrue(r['episode_completed']);self.assertTrue(r['development_passed'])
        self.assertEqual(packets[0]['tool_choice'],'required')
        for t in packets[0]['tools']:self.assertEqual(t['function']['parameters']['properties']['snapshot_id']['enum'],[initial])
        self.assertEqual(packets[1]['tools'][0]['function']['parameters']['properties']['parent_snapshot_id']['enum'],[initial])
        self.assertEqual(packets[2]['tools'][0]['function']['parameters']['properties']['snapshot_id']['enum'],[f.episode.sid])
        self.assertNotIn('tools',packets[3]);self.assertEqual([p['max_tokens'] for p in packets],[768,3072,768,768])
    def test_engine_ignoring_enum_stops_without_rewrite_release_or_retry(self):
        f=self.fixture();work=f.root/'ignored';work.mkdir();packets=[];e=f.episode
        bad=('b' if e.sid[0]!='b' else 'c')+e.sid[1:]
        def popen(args,**kwargs):
            packets.append(json.load(kwargs['stdin']))
            choice=lab.integration.native(READ,{'snapshot_id':bad},'read')
            kwargs['stdout'].write(json.dumps(f.reply(choice)).encode());kwargs['stdout'].flush();return SimpleNamespace(poll=lambda:0)
        r={}
        with patch.object(lab.sp,'Popen',side_effect=popen),patch.object(lab.old,'effective_sampler'):
            with self.assertRaises(ValueError):lab.run_model(SimpleNamespace(guard=f.controller.check,wait=lambda *a:None),'client',e,work,r)
        self.assertFalse(e.read);self.assertEqual(e.edits,0);self.assertEqual(f.tool.executions,0);self.assertEqual(len(packets),1)
        self.assertEqual(r['failure']['phase'],'bind_evidence')
    def test_offline_controls_exclude_wrong_digit_and_preserve_original_schemas(self):
        r=lab.controls({'assigned':self.assigned,'requested':self.wrong})
        self.assertTrue(r['saved_wrong_target_excluded']);self.assertFalse(r['models_evaluated']);self.assertIn('pending',r['scope'])
        self.assertEqual(r['phase_schemas'][-1]['tools'],[])
    def failure_fixture(self):
        prior={'integration_binding':{'profile_sha256':'a'*64}};r={'stage':'required-native-diagnostic-continuation-85-86','passed':False,
            'tool_policy_controls_passed':True,'models_evaluated':True,'model_requests_started':1,'model_responses_with_usage':1,
            'submissions_started':0,'actual_parse_executions':0,'actual_behavioral_executions':0,'owned_containers_cleaned':True,'error_type':'ValueError',
            'source_sha256':lab.previous_run.snapshot(),'failed_attempt_binding':prior,'failure':{'phase':'bind_evidence','turn':1,'submission':None,'code':'phase_failed'},
            'final_snapshot_id':self.assigned,'files':{}}
        choice=lab.integration.native(READ,{'snapshot_id':self.wrong},'read')
        blobs={'turn-1/request.json':json.dumps({'tool_choice':'required','messages':[{'content':'Initial approved snapshot_id: '+self.assigned}]}).encode(),
            'turn-1/response.json':json.dumps({'choices':[choice]}).encode(),'candidate.patch':b''}
        r['files']={n:lab.old.sha(v) for n,v in blobs.items()};blobs[lab.PATH]=json.dumps(r).encode();return blobs,prior
    def test_binds_exact_assigned_requested_ids_and_preserved_failed_source(self):
        blobs,prior=self.failure_fixture();reader=lab.old.reuse.read_artifact
        def read(root,name):return blobs[name] if name in blobs else reader(root,name)
        with patch.object(lab,'SHA',lab.old.sha(blobs[lab.PATH])),patch.object(lab.previous_run,'bind_failed',return_value=(prior,{})),patch.object(lab.old.reuse,'read_artifact',side_effect=read):
            binding,replay=lab.bind_failed(self.root);self.assertEqual(replay['assigned'],self.assigned);self.assertEqual(replay['requested'],self.wrong)
            self.assertEqual(binding['integration_binding'],prior['integration_binding'])
            blobs['turn-1/response.json']+=b' '
            with self.assertRaises(ValueError):lab.bind_failed(self.root)
    def test_bad_receipt_hash_blocks_before_previous_chain(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.previous_run,'bind_failed') as chain:
            with self.assertRaises(ValueError):lab.bind_failed(self.root)
            chain.assert_not_called()
    def test_offline_mode_never_loads_engine_or_calls_model(self):
        work=self.root/'offline';work.mkdir();binding={'integration_binding':{}};replay={'assigned':self.assigned,'requested':self.wrong}
        with patch.object(lab,'bind_failed',return_value=(binding,replay)),patch.object(lab.old.acquisition,'guard'),patch.object(lab,'ready_engine') as engine,patch.object(lab,'run_model') as model:
            r=lab.evaluate(self.root,work,binding,False,replay)
            engine.assert_not_called();model.assert_not_called()
        self.assertTrue(r['passed']);self.assertTrue(r['snapshot_schema_controls_passed']);self.assertFalse(r['models_evaluated'])
    def test_combined_mode_keeps_genuine_usage_public_private_and_cleanup_requirements(self):
        f=self.fixture();work=f.root/'combined';work.mkdir();binding={'integration_binding':{'profile_sha256':'a'*64}};replay={'assigned':self.assigned,'requested':self.wrong}
        def run(session,client,e,work,r):
            self.assertIsInstance(e,SnapshotBoundEpisode)
            e.dispatch(READ,{'snapshot_id':e.sid});e.dispatch(NAME,{'snapshot_id':e.sid});e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'source':lab.old.task.REFERENCE});e.dispatch(NAME,{'snapshot_id':e.sid})
            e.finish({'finish_reason':'stop','message':{'role':'assistant','content':json.dumps({'snapshot_id':e.sid,'passed':True,'runtime_failure':False,'failed_groups':[]})}})
            r.update(episode_completed=True,development_passed=True)
            d=work/'turn-1';d.mkdir();(d/'request.json').write_text('{}');(d/'response.json').write_text(json.dumps({'usage':{'completion_tokens':10}}))
        with patch.object(lab,'Benchmark',f.Controller),patch.object(lab.integration.component,'bind_saved',return_value=(f.broken,{})),patch.object(lab,'ready_engine',return_value='client'),\
             patch.object(lab,'run_model',side_effect=run) as model,patch.object(lab,'bind_failed',return_value=(binding,replay)),patch.object(lab.old.acquisition,'guard'):
            r=lab.evaluate(f.root,work,binding,True,replay)
        self.assertTrue(r['passed']);self.assertEqual(model.call_count,1);self.assertFalse(r['model_qualified']);self.assertFalse(r['automatic_coding_enabled'])
    def test_87_88_markers_do_not_reset_any_prior_attempt(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        old=self.root/'coder-tools/coder-86-once';old.write_text('preserved')
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_failed',return_value=({'integration_binding':{}},{'assigned':self.assigned,'requested':self.wrong})),\
             patch.object(lab,'evaluate',return_value={'passed':True}) as run,patch.object(lab.old.compatibility,'read_acquisition'),patch.object(lab.old.compatibility,'verify_images'):
            for flag in ([],['--with-model']):
                with patch('sys.argv',['snapshot','--base',str(self.root)]+flag):
                    lab.main()
                    with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,2)
        self.assertEqual(old.read_text(),'preserved')

if __name__=='__main__':unittest.main()
