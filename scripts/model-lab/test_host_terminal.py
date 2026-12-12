import copy
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import qualify_host_terminal as lab
from host_terminal import terminal_receipt,independent_terminal
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME
import test_evidence_episode as fixtures
import test_model_diagnostics as transport

class HostTerminalTests(unittest.TestCase):
    def setUp(self):
        f=fixtures.EvidenceEpisodeTests();f.setUp();self.addCleanup(f.doCleanups)
        self.f=f;self.root=f.root;self.controller=f.controller;self.tool=f.tool;self.initial=f.initial
    def episode(self):return self.f.episode()
    def prepare(self,e):
        e.dispatch(READ,{'snapshot_id':e.sid});e.dispatch(NAME,{'snapshot_id':e.sid})
        e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'source':lab.old.task.REFERENCE});e.dispatch(NAME,{'snapshot_id':e.sid})
        return terminal_receipt(e)
    def test_required_edit_and_current_test_cannot_be_skipped(self):
        e=self.episode();self.assertIsNone(terminal_receipt(e));e.dispatch(READ,{'snapshot_id':e.sid})
        e.dispatch(NAME,{'snapshot_id':e.sid});self.assertIsNone(terminal_receipt(e))
        e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'source':lab.old.task.REFERENCE});self.assertIsNone(terminal_receipt(e))
    def test_current_terminal_inspection_is_cached_and_defensive(self):
        e=self.episode();r=self.prepare(e);before=self.tool.executions
        self.assertTrue(r['development_passed']);self.assertFalse(r['model_final_requested']);r['failed_groups'].append('forged')
        self.assertEqual(terminal_receipt(e)['failed_groups'],[]);self.assertEqual(self.tool.executions,before)
    def test_missing_cache_cannot_rerun_tests(self):
        e=self.episode();self.prepare(e);before=self.tool.executions;del self.tool.cache[e.sid]
        with self.assertRaises(ValueError):terminal_receipt(e)
        self.assertEqual(self.tool.executions,before)
    def test_tampered_latest_report_is_rejected(self):
        e=self.episode();self.prepare(e);e.development_reports[-1]['snapshot_id']='0'*64
        with self.assertRaises(ValueError):terminal_receipt(e)
    def test_tampered_source_lineage_is_rejected(self):
        e=self.episode();self.prepare(e);e.submissions[-1]['source_sha256']='0'*64
        with self.assertRaises(ValueError):terminal_receipt(e)
    def test_profile_drift_is_rejected(self):
        e=self.episode();self.prepare(e);self.tool.profile_sha='b'*64
        with self.assertRaises(ValueError):terminal_receipt(e)
    def test_authority_withdrawal_blocks_cached_receipt(self):
        e=self.episode();self.prepare(e);p=json.loads(e.gate.policy_file.read_text());p['active']=False;e.gate.policy_file.write_text(json.dumps(p))
        with self.assertRaises(ValueError):terminal_receipt(e)
    def test_independent_failure_stays_blocked(self):
        e=self.episode();r=self.prepare(e);original=self.controller.verify_final
        def fail(*a):
            report=original(*a);report['passed']=False;report['groups'][0]['passed']=False;return report
        with patch.object(self.controller,'verify_final',side_effect=fail):final,_=independent_terminal(self.controller,e,r,'private')
        self.assertEqual(final['status'],'blocked_independent');self.assertFalse(final['independent_passed'])
    def test_revocation_during_private_execution_blocks_release(self):
        e=self.episode();r=self.prepare(e);original=self.controller.verify_final
        def revoke(*a):
            result=original(*a);p=json.loads(e.gate.policy_file.read_text());p['active']=False;e.gate.policy_file.write_text(json.dumps(p));return result
        with patch.object(self.controller,'verify_final',side_effect=revoke):
            with self.assertRaises(ValueError):independent_terminal(self.controller,e,r,'private')
    def test_controlled_native_pass_and_spent_failure_use_real_parser_and_oracles(self):
        r=lab.controls(self.controller,self.tool,self.root,self.initial)
        self.assertTrue(r['passed']);self.assertEqual(self.tool.executions,5);self.assertEqual(self.tool.parse_executions,5);self.assertEqual(self.tool.behavioral_executions,1)
        self.assertEqual(r['cases']['pass']['native_turns'],3);self.assertEqual(r['cases']['spent-failure']['native_turns'],5)
        self.assertEqual(r['cases']['spent-failure']['terminal']['status'],'blocked_development');self.assertIsNone(r['cases']['spent-failure']['independent'])
    def test_transport_stops_after_current_native_test_without_final_model_request(self):
        f=transport.ModelDiagnosticTests();f.setUp();self.addCleanup(f.doCleanups);f.episode=self.episode();packets=[];r={};work=self.root/'transport';work.mkdir()
        with patch.object(lab.sp,'Popen',side_effect=f.process(packets)),patch.object(lab.old,'effective_sampler'):
            lab.run_model(SimpleNamespace(guard=self.controller.check,wait=lambda *a:None),'client',f.episode,work,r)
        self.assertEqual(len(packets),3);self.assertEqual([p['max_tokens'] for p in packets],[768,3072,768])
        self.assertTrue(r['episode_completed']);self.assertTrue(r['development_passed']);self.assertFalse(r['model_final_requested'])
        self.assertNotIn(lab.old.task.REFERENCE,json.dumps(packets[0]))
        for group in lab.old.final.GROUPS:self.assertNotIn(group,json.dumps(packets))
    def test_eighth_response_boundary_is_checked_before_budget_error(self):
        e=self.episode();work=self.root/'eighth';work.mkdir();r={};count=0
        receipt={'development_passed':False}
        def reply(args,**kwargs):
            nonlocal count
            count+=1;kwargs['stdout'].write(json.dumps({'choices':[lab.native(READ,{'snapshot_id':e.sid},str(count))],'usage':{'completion_tokens':10}}).encode());kwargs['stdout'].flush();return SimpleNamespace(poll=lambda:0)
        # Isolate the loop boundary: production phase rules permit fewer than eight requests.
        with patch.object(lab.sp,'Popen',side_effect=reply),patch.object(lab.old,'effective_sampler'),patch.object(lab,'process_choice',return_value=False),patch.object(lab,'terminal_receipt',side_effect=[None]*8+[receipt]):
            lab.run_model(SimpleNamespace(guard=self.controller.check,wait=lambda *a:None),'client',e,work,r)
        self.assertEqual(count,8);self.assertTrue(r['episode_completed'])
    def run_job(self,with_model,private=True,cleanup=False,usage=True,controls=True,guard=False):
        work=self.root/'job';work.mkdir();outer=self
        class Controller(self.f.Controller):
            def close(self):
                super().close()
                if cleanup:raise ValueError('PRIVATE_CLEANUP')
            def verify_final(self,label,gate):
                r=super().verify_final(label,gate)
                if label=='final-independent' and not private:r['passed']=False;r['groups'][0]['passed']=False
                return r
        def model(session,client,e,work,r):
            receipt=outer.prepare(e);r.update(episode_completed=True,development_passed=True,terminal_receipt=receipt)
            d=work/'turn-1';d.mkdir();(d/'request.json').write_text('{}');(d/'response.json').write_text(json.dumps({'usage':{'completion_tokens':100}} if usage else {}))
        control=lab.controls if controls else lambda *a:(_ for _ in ()).throw(ValueError('bad controls'))
        with patch.object(lab,'Benchmark',Controller),patch.object(lab,'controls',side_effect=control),patch.object(lab,'bind_audit',side_effect=ValueError('revoked') if guard else None,return_value=(self.initial,{})),patch.object(lab.old.acquisition,'guard'),patch.object(lab,'ready_engine',return_value='client') as engine,patch.object(lab,'run_model',side_effect=model) as run:
            r=lab.evaluate(self.root,work,{},self.initial,with_model)
        return r,engine.call_count,run.call_count
    def test_offline_has_zero_model_and_engine_requests(self):
        r,e,m=self.run_job(False);self.assertTrue(r['passed']);self.assertEqual((e,m),(0,0));self.assertFalse(r['models_evaluated'])
    def test_actual_job_keeps_counts_and_broad_qualification_separate(self):
        r,e,m=self.run_job(True);self.assertTrue(r['passed']);self.assertEqual((e,m),(1,1));self.assertEqual(r['actual_model_execution_counts'],{'snapshots':2,'parses':2,'behavioral':1})
        for key in ('model_qualified','candidate_qualified','automatic_coding_enabled','worker_connected','production_services_changed','model_final_reporting_qualified'):self.assertFalse(r[key])
    def test_private_failure_blocks_root(self):self.assertFalse(self.run_job(True,private=False)[0]['passed'])
    def test_cleanup_failure_blocks_root_and_terminal_release(self):
        r,_,_=self.run_job(True,cleanup=True);self.assertFalse(r['passed']);self.assertFalse(r['terminal_receipt']['acceptance_finalized']);self.assertEqual(r['terminal_receipt']['status'],'blocked');self.assertNotIn('PRIVATE_CLEANUP',json.dumps(r))
    def test_guard_failure_blocks_root_and_terminal_release(self):
        r,_,_=self.run_job(True,guard=True);self.assertFalse(r['passed']);self.assertEqual(r['terminal_receipt']['status'],'blocked')
    def test_missing_usage_cannot_pass_actual_trial(self):self.assertFalse(self.run_job(True,usage=False)[0]['passed'])
    def test_bad_controls_prevent_engine_start(self):
        r,e,m=self.run_job(True,controls=False);self.assertFalse(r['passed']);self.assertEqual((e,m),(0,0))
    def audit_fixture(self):
        import test_saved_evidence_candidate as audited
        import test_coding_episode as host
        source=lab.old.task.REFERENCE;sha=lab.old.sha(source.encode());public=audited.host_report();private=host.final_report(True)
        r={'stage':'offline-saved-candidate-audit-92','passed':True,'audit_completed':True,'candidate_checks_passed':True,
            'models_evaluated':False,'model_requests_started':0,'model_generations':0,'source_edited':False,'historical_attempt_changed':False,
            'candidate_qualified':False,'model_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
            'production_services_changed':False,'owned_containers_cleaned':True,'source_sha256':lab.audit.snapshot(),'historical_binding':{},
            'independent_result':private,'development_result':{'snapshot_id':'a'*64,'passed':True,'syntax':{'source_sha256':sha}},
            'host_execution_summary':{'snapshot_id':'a'*64,'source_sha256':sha,'development_passed':True,'independent_passed':True}}
        blobs={'saved-model-candidate/source/fresh-cache.mjs':source.encode(),'test-run-3/host-verification.json':json.dumps(public).encode(),'saved-independent/host-verification.json':json.dumps(private).encode()}
        r['files']={n:lab.old.sha(v) for n,v in blobs.items()};blobs[lab.PATH]=json.dumps(r).encode();return source,sha,blobs
    def test_successful_audit_binding_returns_original_invalid_start_not_audited_answer(self):
        source,sha,blobs=self.audit_fixture();reader=lab.old.reuse.read_artifact
        with patch.object(lab,'SHA',lab.old.sha(blobs[lab.PATH])),patch.object(lab.audit,'SOURCE_SHA',sha),patch.object(lab.audit,'bind_saved',return_value=(source,{})),patch.object(lab.previous,'bind_evidence',return_value=(self.initial,{})),patch.object(lab.old.reuse,'read_artifact',side_effect=lambda root,name:blobs[name] if name in blobs else reader(root,name)):
            initial,binding=lab.bind_audit(self.root);self.assertEqual(initial,self.initial);self.assertNotEqual(initial,source);self.assertFalse(binding['historical_episode_passed'])
    def test_changed_audited_source_or_host_reports_block_before_model_use(self):
        source,sha,blobs=self.audit_fixture();root_sha=lab.old.sha(blobs[lab.PATH]);reader=lab.old.reuse.read_artifact
        for name in ('saved-model-candidate/source/fresh-cache.mjs','test-run-3/host-verification.json','saved-independent/host-verification.json'):
            changed=dict(blobs);changed[name]+=b' '
            with self.subTest(name=name),patch.object(lab,'SHA',root_sha),patch.object(lab.audit,'SOURCE_SHA',sha),patch.object(lab.audit,'bind_saved',return_value=(source,{})),patch.object(lab.old.reuse,'read_artifact',side_effect=lambda root,n:changed[n] if n in changed else reader(root,n)):
                with self.assertRaises(ValueError):lab.bind_audit(self.root)
    def test_premature_final_or_text_tool_markup_cannot_bypass_native_work(self):
        e=self.episode();work=self.root/'premature';work.mkdir();r={};packets=[]
        def reply(args,**kwargs):
            packets.append(json.load(kwargs['stdin']));kwargs['stdout'].write(json.dumps({'usage':{'completion_tokens':10},'choices':[{'finish_reason':'stop','message':{'role':'assistant','content':'<tool_call>submit_candidate</tool_call>'}}]}).encode());kwargs['stdout'].flush();return SimpleNamespace(poll=lambda:0)
        with patch.object(lab.sp,'Popen',side_effect=reply),patch.object(lab.old,'effective_sampler'):
            with self.assertRaises(ValueError):lab.run_model(SimpleNamespace(guard=self.controller.check,wait=lambda *a:None),'client',e,work,r)
        self.assertEqual(len(packets),1);self.assertEqual(e.edits,0)
    def test_bad_receipt_hash_blocks_before_prior_reads(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.audit,'bind_saved') as earlier:
            with self.assertRaises(ValueError):lab.bind_audit(self.root)
            earlier.assert_not_called()
    def test_distinct_attempt_markers_leave_history_unchanged(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        history=self.root/'coder-tools/coder-91-once';history.write_text('failed history')
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_audit',return_value=(self.initial,{})),patch.object(lab,'evaluate',return_value={'passed':True}) as run,patch.object(lab.old.compatibility,'read_acquisition'),patch.object(lab.old.compatibility,'verify_images'):
            for flags in ([],['--with-model']):
                with patch('sys.argv',['terminal','--base',str(self.root)]+flags):
                    lab.main()
                    with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,2)
        self.assertEqual(history.read_text(),'failed history')

if __name__=='__main__':unittest.main()
