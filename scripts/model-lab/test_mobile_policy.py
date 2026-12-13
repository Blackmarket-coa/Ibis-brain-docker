import copy
import json
from pathlib import Path
import tempfile
import subprocess as sp
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import qualify_mobile_policy as lab
from mobile_policy_verifier import Verifier
from mobile_policy_fixture import launch,command
from reservation_verifier import Protocol
import test_coding_episode as fixture

class MobilePolicyTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name);outer=self
        class Controller(fixture.Controller):
            def __init__(self,base,work):
                super().__init__(work);self.runner=work/'mobile-policy-worker.mjs';self.counts={'public':0,'independent':0}
                self.identity={'fixture':'local-node'};self.tools=SimpleNamespace(scan=lambda root:{'exit_code':0,'findings':[]},search=None)
            gate=lab.Benchmark.gate
            def verify_mobile(self,label,gate,private=False):
                gate.current();gate.verify_copy();self.counts['independent' if private else 'public']+=1
                files={n:(gate.cache/n).read_bytes().decode() for n in gate.policy['files']}
                return outer.verify(files,private)
        self.Controller=Controller
    def verify(self,files,private=False):
        folder=Path(tempfile.mkdtemp(dir=self.root))
        for name,source in files.items():p=folder/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(source.encode())
        with launch(folder,lab.ROOT/'mobile-policy-worker.mjs') as process:
            r=Verifier(Protocol(process),private).run();process.stdin.close();self.assertEqual(process.wait(timeout=10),0);r['runtime_exit']=0;return r
    def test_reference_both_suites_with_real_node_vm(self):
        for private in (False,True):
            r=self.verify(lab.task.reference(),private);self.assertTrue(lab.task.complete(r,private),r)
    def test_all_sixteen_bundles_discriminate_and_leave_captured_source_unchanged(self):
        path=lab.ROOT/'fixtures/mobile-version-99.json';before=path.read_bytes();c=self.Controller(self.root,self.root)
        r=lab.controls(c);self.assertTrue(r['intended_mutations_rejected']);self.assertEqual(c.counts,{'public':8,'independent':8});self.assertEqual(path.read_bytes(),before)
    def test_both_scoped_paths_and_atomic_gate_are_required(self):
        c=self.Controller(self.root,self.root)
        for files in ({lab.task.ENTRY:'x'}, {**lab.task.reference(),'outside.mjs':'x'}, {lab.task.ENTRY:'x'*6001,lab.task.HELPER:''}, {lab.task.ENTRY:'x'*5000,lab.task.HELPER:'y'*5000}):
            with self.assertRaises(ValueError):c.gate('bad',files)
        g=c.gate('good',lab.task.reference());(g.root/lab.task.HELPER).write_text('revoked')
        with self.assertRaises(ValueError):g.current()
    def test_pinned_capture_verifies_git_blob_and_planned_addition(self):
        r=lab.task.origin();self.assertEqual(r['revision'],lab.task.REVISION);self.assertEqual(r['planned_addition'],lab.task.HELPER)
        self.assertEqual(lab.task.baseline()[lab.task.HELPER],'')
    def test_fixture_command_is_interactive_pinned_and_does_not_need_executable_tmpfs(self):
        args=command('docker','owned','/source','/runner')
        for x in ('-i','--pull=never','--network=none','--read-only','--cap-drop=ALL','--entrypoint=node','--experimental-vm-modules',lab.old.isolation.NODE):self.assertIn(x,args)
        self.assertNotIn('/shell-fixtures',' '.join(args));self.assertNotIn('docker.sock',' '.join(args))
    def test_broken_adapter_frame_never_counts_as_expected_failure(self):
        p=SimpleNamespace(call=lambda *a,**k:(_ for _ in ()).throw(AssertionError('broken frame')))
        with self.assertRaises(ValueError):Verifier(p).version_types()
        with self.assertRaises(ValueError):Verifier(SimpleNamespace(call=lambda *a,**k:{'returned':False})).version_types()
    def test_strict_host_report_rejects_missing_and_contradictory_groups(self):
        r=self.verify(lab.task.reference())
        for mutate in (lambda x:x['groups'].pop(),lambda x:x.update(passed=False),lambda x:x.update(runtime_exit=True),lambda x:x.update(assertions=0)):
            bad=copy.deepcopy(r);mutate(bad)
            with self.assertRaises(ValueError):lab.task.complete(bad)
    def job(self,kind='pass'):
        work=self.root/'job';work.mkdir()
        class Controller(self.Controller):
            def verify_mobile(self,label,gate,private=False):
                gate.current();gate.verify_copy();self.counts['independent' if private else 'public']+=1
                passed=label in ('public-reference','private-reference') and not(kind=='private' and label=='private-reference')
                return {'passed':passed,'runtime_exit':0,'assertions':1,'groups':[{'name':n,'passed':passed} for n in sorted(lab.task.PRIVATE_GROUPS if private else lab.task.GROUPS)]}
            def close(self):
                super().close()
                if kind=='cleanup':raise ValueError('PRIVATE_SENTINEL')
        with patch.object(lab,'Benchmark',Controller),patch.object(lab,'bind_previous',side_effect=ValueError('changed') if kind=='guard' else None,return_value={}),patch.object(lab.old.acquisition,'guard'):
            r=lab.evaluate(self.root,work,{})
        for k in ('models_evaluated','repository_files_edited','real_native_files_modified','production_services_changed','worker_connected','automatic_coding_enabled'):self.assertFalse(r[k])
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(r));return r
    def test_offline_flow_records_two_files_and_zero_model_calls(self):
        r=self.job();self.assertTrue(r['passed']);self.assertEqual(r['actual_execution_counts'],{'public':8,'independent':8});self.assertEqual(r['scoped_paths'],[lab.task.ENTRY,lab.task.HELPER])
    def test_private_failure_blocks_component(self):self.assertFalse(self.job('private')['passed'])
    def test_cleanup_failure_blocks_component(self):self.assertFalse(self.job('cleanup')['passed'])
    def test_guard_failure_blocks_component(self):self.assertFalse(self.job('guard')['passed'])
    def test_bad_trial_hash_stops_before_previous_lineage(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.previous,'bind_component') as prior:
            with self.assertRaises(ValueError):lab.bind_previous(self.root)
            prior.assert_not_called()
    def previous_fixture(self):
        files=lab.previous.snapshot();binding={};profile=lab.old.sha(json.dumps({'files':files,'qualified_repository':binding},sort_keys=True).encode())
        source=b'reviewed fixture';source_sha=lab.old.sha(source);sid='a'*64
        terminal={'snapshot_id':sid,'profile_sha256':profile,'source_sha256':source_sha,'submissions':2,'acceptance_finalized':True,'development_passed':True,'independent_passed':True,'model_final_requested':False}
        r={'stage':'real-repository-native-trial-98','passed':True,'integration_controls_passed':True,'episode_completed':True,
            'development_passed':True,'first_submission_development_passed':False,'independent_acceptance_passed':True,
            'models_evaluated':True,'model_requests_started':6,'model_responses_with_usage':6,'submissions_started':2,'repairs_used':1,
            'model_final_requested':False,'model_qualified':False,'candidate_qualified':False,'worker_connected':False,
            'automatic_coding_enabled':False,'production_services_changed':False,'real_docker_compose_executed':False,
            'repository_files_edited':False,'owned_containers_cleaned':True,'status':'awaiting_review','source_sha256':files,
            'qualified_repository_binding':binding,'profile_sha256':profile,'final_source_sha256':source_sha,
            'actual_model_execution_counts':{'snapshots':3,'parses':0,'behavioral':3,'independent':1},'terminal_receipt':terminal,'final_snapshot_id':sid}
        blobs={'actual-agent-revision-2/source/scripts/update_all.sh':source,'host-terminal.json':json.dumps(terminal).encode()}
        for name,private,passed in (('update-test-7/host-verification.json',False,False),('update-test-8/host-verification.json',False,True),('final-independent/host-verification.json',True,True)):
            report={'passed':passed,'runtime_exit':0,'assertions':1,'groups':[{'name':n,'passed':passed} for n in sorted(lab.previous.task.PRIVATE_GROUPS if private else lab.previous.task.GROUPS)]}
            blobs[name]=json.dumps(report).encode()
        for turn in range(1,7):
            blobs[f'turn-{turn}/request.json']=json.dumps({'max_tokens':768}).encode()
            blobs[f'turn-{turn}/response.json']=json.dumps({'usage':{'completion_tokens':100},'choices':[{}]}).encode()
        r['files']={n:lab.old.sha(v) for n,v in blobs.items()};blobs[lab.PATH]=json.dumps(r).encode();return blobs,r,source_sha
    def test_repaired_trial_binds_final_source_reports_terminal_and_six_responses(self):
        blobs,r,source_sha=self.previous_fixture();reader=lab.old.reuse.read_artifact
        with patch.object(lab,'SHA',lab.old.sha(blobs[lab.PATH])),patch.object(lab,'SOURCE_SHA',source_sha),patch.object(lab.previous,'bind_component',return_value={}),patch.object(lab.old.reuse,'read_artifact',side_effect=lambda root,n:blobs[n] if n in blobs else reader(root,n)):
            self.assertTrue(lab.bind_previous(self.root)['repaired_success']);blobs['turn-6/response.json']+=b' '
            with self.assertRaises(ValueError):lab.bind_previous(self.root)
    def test_repaired_trial_rejects_first_attempt_relabel_and_missing_usage(self):
        blobs,r,source_sha=self.previous_fixture();reader=lab.old.reuse.read_artifact
        with patch.object(lab,'SOURCE_SHA',source_sha),patch.object(lab.previous,'bind_component',return_value={}),patch.object(lab.old.reuse,'read_artifact',side_effect=lambda root,n:blobs[n] if n in blobs else reader(root,n)):
            changed={**r,'first_submission_development_passed':True};blobs[lab.PATH]=json.dumps(changed).encode()
            with patch.object(lab,'SHA',lab.old.sha(blobs[lab.PATH])):
                with self.assertRaises(ValueError):lab.bind_previous(self.root)
            blobs['turn-6/response.json']=b'{"choices":[{}]}'
            changed={**r,'files':{**r['files'],'turn-6/response.json':lab.old.sha(blobs['turn-6/response.json'])}};blobs[lab.PATH]=json.dumps(changed).encode()
            with patch.object(lab,'SHA',lab.old.sha(blobs[lab.PATH])):
                with self.assertRaises(ValueError):lab.bind_previous(self.root)
    def test_changed_capture_cannot_claim_original_blob(self):
        folder=self.root/'capture';(folder/'fixtures').mkdir(parents=True)
        data=json.loads((lab.task.ROOT/'fixtures/mobile-version-99.json').read_text());data['source']+='changed'
        (folder/'fixtures/mobile-version-99.json').write_text(json.dumps(data))
        with patch.object(lab.task,'ROOT',folder):
            with self.assertRaises(ValueError):lab.task.origin()
    def test_reference_cli_simulation_agrees_with_real_node_in_disposable_files(self):
        for args,status in (([],2),(['1.2.3','6'],0),(['1.2.3','6','--unknown'],1),(['1.2.3','4','--allow-same-build'],1)):
            root=Path(tempfile.mkdtemp(prefix='project with spaces ',dir=self.root));files=lab.task.reference()
            for name,source in files.items():p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(source)
            gradle=root/'mobile/android/app/build.gradle';pbx=root/'mobile/ios/App/App.xcodeproj/project.pbxproj'
            gradle.parent.mkdir(parents=True);pbx.parent.mkdir(parents=True)
            original={gradle:'versionName "1.0.0"\nversionCode 5\n',pbx:'MARKETING_VERSION = 1.0.0;\nCURRENT_PROJECT_VERSION = 5;\n'}
            for p,text in original.items():p.write_text(text)
            result=sp.run(['node',str(root/lab.task.ENTRY),*args],capture_output=True,timeout=5)
            self.assertEqual(result.returncode,status,result.stderr)
            if status:self.assertEqual({p:p.read_text() for p in original},original)
            else:self.assertIn('versionCode 6',gradle.read_text());self.assertIn('CURRENT_PROJECT_VERSION = 6;',pbx.read_text())
    def test_import_side_effect_is_rejected_by_pure_operation_checks(self):
        files=lab.task.reference();files[lab.task.ENTRY]+='\nwriteFileSync(GRADLE_PATH,"unexpected");\n'
        r=self.verify(files)
        self.assertFalse(lab.task.complete(r));self.assertFalse(next(g['passed'] for g in r['groups'] if g['name']=='wiring'))
    def test_cli_must_call_shared_parse_args_not_only_shared_value_parsers(self):
        files=lab.task.reference()
        files[lab.task.ENTRY]=files[lab.task.ENTRY].replace('const {version,build,allowSame}=parseArgs(argv);', 'const allowSame=argv.includes("--allow-same-build"); const raw=argv.filter(v=>!v.startsWith("--")); const version=parseVersion(raw[0]); const build=parseBuild(raw[1]);')
        r=self.verify(files)
        self.assertFalse(next(g['passed'] for g in r['groups'] if g['name']=='wiring'))
    def test_new_marker_never_repeats_or_removes_prior_marker(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        prior=self.root/'coder-tools/coder-98-once';prior.write_text('preserved')
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_previous',return_value={}),patch.object(lab.old.compatibility,'verify_images'),patch.object(lab,'evaluate',return_value={'passed':True}) as run:
            with patch('sys.argv',['controls','--base',str(self.root)]):
                lab.main()
                with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(prior.read_text(),'preserved')

if __name__=='__main__':unittest.main()
