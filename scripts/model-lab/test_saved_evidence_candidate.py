import difflib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import audit_saved_evidence_candidate as lab
import test_evidence_episode as fixtures
import test_coding_episode as host


class SavedCandidateTests(unittest.TestCase):
    def setUp(self):
        f=fixtures.EvidenceEpisodeTests();f.setUp();self.addCleanup(f.doCleanups);self.fixture=f;self.root=f.root
        self.source=lab.old.task.REFERENCE;self.initial=f.initial
    def receipt_fixture(self):
        evidence={};fingerprint=lab.previous.snapshot();profile=lab.old.sha(json.dumps({'files':fingerprint,'qualified_evidence':evidence},sort_keys=True).encode())
        sid='b'*64;parent='a'*64;source_sha=lab.old.sha(self.source.encode())
        result={'snapshot_id':sid,'passed':True,'kind':'behavioral','failed_groups':[],'syntax':{'source_sha256':source_sha,'syntax_valid':True}}
        r={'stage':'native-evidence-integration-90-91','passed':False,'integration_controls_passed':True,'episode_completed':False,'development_passed':False,
            'independent_acceptance_passed':False,'models_evaluated':True,'model_requests_started':5,'model_responses_with_usage':5,'submissions_started':1,'repairs_used':0,
            'owned_containers_cleaned':True,'error_type':'JSONDecodeError','source_sha256':fingerprint,'evidence_binding':evidence,'profile_sha256':profile,
            'controlled_execution_counts':{'snapshots':2,'parses':2,'behavioral':1},'actual_model_execution_counts':{'snapshots':2,'parses':2,'behavioral':1},
            'failure':{'phase':'development_tests','turn':5,'submission':1,'code':'phase_failed'},'submissions':[{'snapshot_id':sid,'parent_snapshot_id':parent,'source_sha256':source_sha}],
            'development_reports':[{'submission':1,'snapshot_id':sid,'result':result}],'final_source_sha256':source_sha,'final_snapshot_id':sid,'files':{}}
        choice={'finish_reason':'tool_calls','message':{'tool_calls':[{'function':{'name':'submit_candidate','arguments':json.dumps({'parent_snapshot_id':parent,'source':self.source})}}]}}
        final={'finish_reason':'stop','message':{'role':'assistant','content':'<tool_call>UNAPPLIED</tool_call>'}}
        blobs={'turn-3/response.json':json.dumps({'choices':[choice]}).encode(),'actual-agent-revision-1/source/fresh-cache.mjs':self.source.encode(),
            'tool-history.json':json.dumps([{'tool':'run_acceptance','execution_performed':True,'result':{'result':{'passed':False}}},
                {'tool':'run_acceptance','execution_performed':True,'result':{'result':result}}]).encode(),
            'test-run-4/host-verification.json':json.dumps(host_report()).encode(),'turn-5/response.json':json.dumps({'choices':[final]}).encode(),
            'candidate.patch':''.join(difflib.unified_diff(self.initial.splitlines(True),self.source.splitlines(True),fromfile='a/'+lab.old.task.NAME,tofile='b/'+lab.old.task.NAME)).encode()}
        r['files']={n:lab.old.sha(v) for n,v in blobs.items()};blobs[lab.PATH]=json.dumps(r).encode();return blobs,profile,source_sha
    def test_native_application_public_test_and_rejected_final_are_hash_bound(self):
        blobs,profile,source_sha=self.receipt_fixture();reader=lab.old.reuse.read_artifact
        def read(root,name):return blobs[name] if name in blobs else reader(root,name)
        with patch.object(lab,'SHA',lab.old.sha(blobs[lab.PATH])),patch.object(lab,'SOURCE_SHA',source_sha),patch.object(lab,'PROFILE_SHA',profile),\
             patch.object(lab.previous,'bind_evidence',return_value=(self.initial,{})),patch.object(lab.old.reuse,'read_artifact',side_effect=read):
            source,binding=lab.bind_saved(self.root);self.assertEqual(source,self.source);self.assertFalse(binding['historical_episode_passed'])
            self.assertFalse(binding['historical_final_reporting_accepted']);self.assertTrue(binding['historical_development_passed'])
            blobs['actual-agent-revision-1/source/fresh-cache.mjs']+=b' '
            with self.assertRaises(ValueError):lab.bind_saved(self.root)
    def test_bad_receipt_hash_stops_before_other_chain_reads(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.previous,'bind_evidence') as prior:
            with self.assertRaises(ValueError):lab.bind_saved(self.root)
            prior.assert_not_called()
    def run_audit(self,kind='good'):
        work=self.root/'audit';work.mkdir();outer=self
        class Controller(self.fixture.Controller):
            def close(self):
                super().close()
                if kind=='cleanup':raise ValueError('PRIVATE_CLEANUP_ERROR')
            def verify_final(self,label,gate):
                result=super().verify_final(label,gate)
                if label=='saved-independent' and kind=='private-fail':result['groups'][0]['passed']=False;result['passed']=False
                if label=='saved-independent' and kind=='incomplete':return {'passed':False}
                return result
            def verify_snapshot(self,label,gate):
                r=super().verify_snapshot(label,gate)
                if kind=='public-fail' and 'saved-model-candidate' in str(gate.root):
                    r['groups'][0]['passed']=False;r['passed']=False
                return r
        with patch.object(lab,'Benchmark',Controller),patch.object(lab,'bind_saved',return_value=(self.source,{'historical_episode_passed':False})),\
             patch.object(lab.old.acquisition,'guard'),patch.object(lab.previous,'ready_engine',side_effect=AssertionError('No model')):
            r=lab.evaluate(self.root,work)
        self.assertFalse(r['models_evaluated']);self.assertEqual(r['model_requests_started'],0);self.assertEqual(r['model_generations'],0)
        self.assertFalse(r['source_edited']);self.assertFalse(r['historical_attempt_changed']);self.assertFalse(r['model_qualified'])
        self.assertNotIn('PRIVATE_CLEANUP_ERROR',json.dumps(r));return r
    def test_actual_node_public_and_independent_audit_without_model_or_repair(self):
        r=self.run_audit();self.assertTrue(r['passed']);self.assertTrue(r['candidate_checks_passed'])
        self.assertTrue(r['audit_completed']);self.assertEqual(r['actual_execution_counts'],{'snapshots':3,'parses':3,'behavioral':3})
        self.assertFalse(r['historical_binding']['historical_episode_passed']);self.assertFalse(r['candidate_qualified'])
        self.assertIn('host-derived',r['host_execution_summary']['origin'])
    def test_independent_failure_is_recorded_as_candidate_failure_not_audit_malformation(self):
        r=self.run_audit('private-fail');self.assertTrue(r['passed']);self.assertFalse(r['candidate_checks_passed'])
        self.assertEqual(r['status'],'candidate_checks_failed');self.assertTrue(r['development_result']['passed'])
    def test_incomplete_independent_report_cannot_complete_an_audit(self):
        r=self.run_audit('incomplete');self.assertFalse(r['passed']);self.assertFalse(r['audit_completed'])
    def test_changed_public_behavior_blocks_claim_of_reproduced_success(self):
        r=self.run_audit('public-fail');self.assertFalse(r['passed']);self.assertFalse(r['candidate_checks_passed'])
    def test_cleanup_failure_invalidates_successful_candidate_checks(self):
        r=self.run_audit('cleanup');self.assertFalse(r['passed']);self.assertTrue(r['candidate_checks_passed']);self.assertEqual(r['status'],'blocked')
    def test_final_lineage_failure_invalidates_complete_audit(self):
        work=self.root/'guard';work.mkdir()
        with patch.object(lab,'Benchmark',self.fixture.Controller),patch.object(lab,'bind_saved',side_effect=[(self.source,{}),ValueError('changed')]),patch.object(lab.old.acquisition,'guard'):
            r=lab.evaluate(self.root,work)
        self.assertFalse(r['passed']);self.assertIn('guard_error_type',r)
    def test_new_marker_does_not_reset_failed_model_attempt(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        old=self.root/'coder-tools/coder-91-once';old.write_text('failed report preserved')
        with patch('sys.argv',['audit','--base',str(self.root)]),patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_saved',return_value=(self.source,{})),patch.object(lab,'evaluate',return_value={'passed':True}) as run:
            lab.main()
            with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(old.read_text(),'failed report preserved')


def host_report():
    return {'passed':True,'runtime_exit':0,'assertions':100,'groups':[{'name':n,'passed':True} for n in sorted(lab.old.task.GROUPS)]}

if __name__=='__main__':unittest.main()
