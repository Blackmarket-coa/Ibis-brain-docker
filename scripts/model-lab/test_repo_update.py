import copy
import hashlib
import json
from pathlib import Path
import subprocess as sp
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import qualify_repo_update as lab
from reservation_verifier import Protocol
import test_coding_episode as fixture
from repo_update_fixture_runtime import launch


def report(passed=True,private=False):return {'passed':passed,'runtime_exit':0,'assertions':1,'groups':[{'name':n,'passed':passed} for n in sorted(lab.task.PRIVATE_GROUPS if private else lab.task.GROUPS)]}


class RepositoryUpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name);outer=self
        class Controller(fixture.Controller):
            def __init__(self,base,work):
                super().__init__(work);self.runner=work/'update-worker.mjs';self.counts={'public':0,'independent':0}
                self.identity={'fixture':'local-node'};self.tools=SimpleNamespace(scan=lambda root:{'exit_code':0,'findings':[]},search=None)
            gate=lab.Benchmark.gate
            def verify_update(self,label,gate,private=False):
                gate.current();gate.verify_copy();self.counts['independent' if private else 'public']+=1
                return outer.verify_node((gate.cache/lab.task.TARGET).read_bytes().decode(),private)
        self.Controller=Controller
    def verify_node(self,source,private=False):
        folder=Path(tempfile.mkdtemp(dir=self.root));target=folder/lab.task.TARGET;target.parent.mkdir();target.write_bytes(source.encode())
        with launch(folder,lab.ROOT/'update-worker.mjs') as process:
            r=lab.task.Verifier(Protocol(process),source,private).run();process.stdin.close();self.assertEqual(process.wait(timeout=10),0);r['runtime_exit']=0;return r
    def test_exact_pinned_original_bytes_and_crlf_are_preserved(self):
        raw=lab.task.source();self.assertEqual(len(raw),68);self.assertIn(b'\r\n',raw)
        self.assertEqual(hashlib.sha256(raw).hexdigest(),lab.task.SOURCE_SHA)
        self.assertEqual(hashlib.sha1(b'blob 68\0'+raw).hexdigest(),lab.task.BLOB)
    def test_real_node_bash_reference_passes_both_suites(self):
        for private in (False,True):self.assertTrue(lab.task.complete(self.verify_node(lab.task.REFERENCE,private),private))
    def test_original_and_explicit_lf_diagnostic_fail_without_rewriting_repository(self):
        before=lab.task.source();raw=before.decode()
        for source in (raw,raw.replace('\r\n','\n')):
            for private in (False,True):self.assertFalse(lab.task.complete(self.verify_node(source,private),private))
        self.assertEqual(lab.task.source(),before)
    def test_all_sixteen_controls_discriminate_with_real_node_bash_and_source_gates(self):
        c=self.Controller(self.root,self.root);r=lab.controls(c)
        self.assertTrue(r['intended_mutations_rejected']);self.assertEqual(c.counts,{'public':8,'independent':8})
        expected={'continue-after-build':'build_failure','caller-cwd':'caller_directory','mask-up-failure':'up_failure','unquoted-root':'caller_directory','accept-arguments':'arguments'}
        for label,group in expected.items():self.assertFalse(next(g['passed'] for g in r['public'][label]['groups'] if g['name']==group))
    def test_equivalent_explicit_exit_checks_pass_without_requiring_set_e(self):
        source=lab.task.REFERENCE.replace('set -euo pipefail','set -uo pipefail').replace('docker compose build --parallel\n','docker compose build --parallel || exit "$?"\n')
        for private in (False,True):self.assertTrue(lab.task.complete(self.verify_node(source,private),private))
    def test_script_cannot_change_project_file_permissions(self):
        source=lab.task.REFERENCE.replace('docker compose build --parallel','chmod 777 "$0"\ndocker compose build --parallel')
        r=self.verify_node(source);self.assertFalse(lab.task.complete(r));self.assertFalse(next(g['passed'] for g in r['groups'] if g['name']=='happy_path'))
    def test_loop_is_bounded_and_cannot_count_as_expected_failure(self):
        with self.assertRaises(ValueError):self.verify_node('#!/bin/bash\nwhile :; do :; done\n')
    def test_broken_adapter_frame_is_not_an_expected_negative_control(self):
        protocol=SimpleNamespace(call=lambda *a,**k:(_ for _ in ()).throw(AssertionError('bad frame')))
        with self.assertRaises(ValueError):lab.task.Verifier(protocol,lab.task.REFERENCE).case()
    def test_git_origin_checks_pinned_commit_path_and_blob(self):
        raw=lab.task.source();responses=[SimpleNamespace(stdout=raw),SimpleNamespace(stdout=(lab.task.BLOB+'\n').encode())]
        with patch.object(lab.task.sp,'run',side_effect=responses) as git:
            r=lab.task.origin();self.assertEqual(r['revision'],lab.task.REVISION)
            self.assertEqual(git.call_args_list[0].args[0][-1],lab.task.REVISION+':'+lab.task.TARGET)
        with patch.object(lab.task.sp,'run',side_effect=[SimpleNamespace(stdout=raw+b' '),SimpleNamespace(stdout=(lab.task.BLOB+'\n').encode())]):
            with self.assertRaises(ValueError):lab.task.origin()
    def test_wrong_worktree_bytes_or_symlink_cannot_be_released(self):
        target=self.root/lab.task.TARGET;target.parent.mkdir();target.write_bytes(lab.task.source()+b' ')
        with self.assertRaises(ValueError):lab.task.source(self.root)
        target.unlink();target.symlink_to(lab.task.ROOT/lab.task.TARGET)
        with self.assertRaises(OSError):lab.task.source(self.root)
    def test_nested_gate_accepts_only_target_and_denies_source_mutation(self):
        c=self.Controller(self.root,self.root)
        with self.assertRaises(ValueError):c.gate('bad',{'other.sh':lab.task.REFERENCE})
        g=c.gate('good',{lab.task.TARGET:lab.task.REFERENCE});(g.root/lab.task.TARGET).write_text('changed')
        with self.assertRaises(ValueError):g.current()
    def test_strict_report_rejects_missing_or_contradictory_checks(self):
        for change in (lambda r:r['groups'].pop(),lambda r:r.__setitem__('passed',False),lambda r:r.__setitem__('assertions',0),lambda r:r.__setitem__('runtime_exit',True)):
            r=report();change(r)
            with self.assertRaises(ValueError):lab.task.complete(r)
    def job(self,kind='pass'):
        work=self.root/'job';work.mkdir()
        class Controller(self.Controller):
            def verify_update(self,label,gate,private=False):
                gate.current();gate.verify_copy();self.counts['independent' if private else 'public']+=1
                passed=label in ('public-reference','private-reference')
                if kind=='private' and label=='private-reference':passed=False
                return report(passed,private)
            def close(self):
                super().close()
                if kind=='cleanup':raise ValueError('PRIVATE_SENTINEL')
        origin={'repository':lab.task.REPOSITORY,'revision':lab.task.REVISION,'path':lab.task.TARGET,'git_blob':lab.task.BLOB,'source_sha256':lab.task.SOURCE_SHA}
        with patch.object(lab,'Benchmark',Controller),patch.object(lab.task,'origin',return_value=origin),patch.object(lab,'bind_previous',side_effect=ValueError('changed') if kind=='guard' else None,return_value={}),patch.object(lab.old.acquisition,'guard'):
            r=lab.evaluate(self.root,work,{})
        for key in ('models_evaluated','model_qualified','candidate_qualified','automatic_coding_enabled','worker_connected','production_services_changed','real_docker_compose_executed','repository_files_edited'):self.assertFalse(r[key])
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(r));return r
    def test_offline_flow_records_original_provenance_and_no_model_or_repo_edits(self):
        r=self.job();self.assertTrue(r['passed']);self.assertEqual(r['actual_execution_counts'],{'public':8,'independent':8});self.assertEqual(r['repository_source']['git_blob'],lab.task.BLOB)
    def test_failed_private_control_blocks_qualification(self):self.assertFalse(self.job('private')['passed'])
    def test_cleanup_failure_invalidates_component_pass(self):self.assertFalse(self.job('cleanup')['passed'])
    def test_final_lineage_failure_invalidates_component_pass(self):self.assertFalse(self.job('guard')['passed'])
    def test_bad_previous_receipt_hash_stops_before_other_history(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.previous,'bind_planner') as earlier:
            with self.assertRaises(ValueError):lab.bind_previous(self.root)
            earlier.assert_not_called()
    def previous_fixture(self):
        files=lab.previous.snapshot();binding={};profile=lab.old.sha(json.dumps({'files':files,'qualified_planner':binding},sort_keys=True).encode());source=b'accepted fixture';source_sha=lab.old.sha(source);sid='a'*64
        terminal={'snapshot_id':sid,'profile_sha256':profile,'source_sha256':source_sha,'acceptance_finalized':True,'development_passed':True,'independent_passed':True,'model_final_requested':False}
        r={'stage':'fresh-planner-native-trial-96','passed':True,'integration_controls_passed':True,'episode_completed':True,
            'development_passed':True,'first_submission_development_passed':True,'independent_acceptance_passed':True,'models_evaluated':True,
            'model_requests_started':4,'model_responses_with_usage':4,'submissions_started':1,'repairs_used':0,'model_final_requested':False,
            'model_final_reporting_qualified':False,'model_qualified':False,'candidate_qualified':False,'worker_connected':False,
            'automatic_coding_enabled':False,'production_services_changed':False,'owned_containers_cleaned':True,'status':'awaiting_review',
            'source_sha256':files,'qualified_planner_binding':binding,'profile_sha256':profile,'final_source_sha256':source_sha,
            'actual_model_execution_counts':{'snapshots':2,'parses':2,'behavioral':2,'independent':1},'terminal_receipt':terminal,'final_snapshot_id':sid}
        def planner_report(private=False):return {'passed':True,'runtime_exit':0,'assertions':1,'groups':[{'name':n,'passed':True} for n in sorted(lab.previous.task.PRIVATE_GROUPS if private else lab.previous.task.GROUPS)]}
        blobs={'actual-agent-revision-1/source/fresh-plan.mjs':source,'host-terminal.json':json.dumps(terminal).encode(),'plan-test-7/host-verification.json':json.dumps(planner_report()).encode(),'final-independent/host-verification.json':json.dumps(planner_report(True)).encode()}
        r['files']={n:lab.old.sha(v) for n,v in blobs.items()};blobs[lab.PATH]=json.dumps(r).encode();return blobs,source_sha
    def test_previous_accepted_source_and_raw_host_reports_are_bound(self):
        blobs,source_sha=self.previous_fixture();reader=lab.old.reuse.read_artifact
        with patch.object(lab,'SHA',lab.old.sha(blobs[lab.PATH])),patch.object(lab,'SOURCE_SHA',source_sha),patch.object(lab.previous,'bind_planner',return_value={}),patch.object(lab.old.reuse,'read_artifact',side_effect=lambda root,n:blobs[n] if n in blobs else reader(root,n)):
            self.assertTrue(lab.bind_previous(self.root)['historical_attempts_preserved']);blobs['host-terminal.json']+=b' '
            with self.assertRaises(ValueError):lab.bind_previous(self.root)
    def test_wrong_shell_runtime_stops_before_attempt_marker(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_previous',return_value={}),patch.object(lab.task,'origin',return_value={}),patch.object(lab.old.compatibility,'verify_images'),patch.object(lab.runtime,'verify_image',side_effect=ValueError('runtime differs')),patch.object(lab,'evaluate') as run:
            with patch('sys.argv',['repo-update','--base',str(self.root)]):
                with self.assertRaises(ValueError):lab.main()
            run.assert_not_called()
        self.assertFalse((self.root/'coder-tools/coder-97-once').exists())
    def test_new_marker_preserves_prior_model_attempt_and_prevents_repeat(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        old=self.root/'coder-tools/coder-96-once';old.write_text('preserved')
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_previous',return_value={}),patch.object(lab.task,'origin',return_value={}),patch.object(lab.old.compatibility,'verify_images'),patch.object(lab.runtime,'verify_image'),patch.object(lab,'evaluate',return_value={'passed':True}) as run:
            with patch('sys.argv',['repo-update','--base',str(self.root)]):
                lab.main()
                with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(old.read_text(),'preserved')

if __name__=='__main__':unittest.main()
