import contextlib
import copy
import io
import json
from pathlib import Path
import subprocess as sp
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import csv_runtime as legacy
import form_task as task
import form_verifier
import qualify_record_runtime as runner
import record_runtime as runtime
from source_gate import file_bytes,sha
from test_fresh_form import host_report


def frame():
    return {'event':'capabilities','profile':runtime.PROFILE,'types':dict(runtime.TYPES),'self_check':True}


def native(source):
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for n,t in source.items():(root/n).write_text(t)
        with (root/'runtime.log').open('wb') as log:
            process=sp.Popen(['node','--max-old-space-size=128','--experimental-vm-modules',
                str(Path(__file__).parent/'record-runtime/worker.mjs'),str(root)],
                stdin=sp.PIPE,stdout=sp.PIPE,stderr=log,bufsize=0)
            protocol=runtime.RecordProtocol(process,initialize=False);report=None;failed=None
            try:
                protocol.initialize()
                report=runtime.Verifier(protocol,form_verifier.bundle(63,'dev')).run()
            except legacy.RuntimeFailure as error:failed=error.kind
            finally:
                process.stdin.close()
                try:process.wait(timeout=5)
                finally:
                    if process.poll() is None:process.kill();process.wait(timeout=5)
                    process.stdout.close()
        if failed or process.returncode:
            report=legacy.failure_report(failed or 'nonzero_runtime_exit',{'ExitCode':process.returncode},
                                         (root/'runtime.log').read_bytes()[-8192:],protocol.ready)
        else:report.update(runtime_exit=0,outcome='completed',checks_completed=True)
        report['diagnostics']=protocol.diagnostics()
        return report,protocol.capabilities,(root/'runtime.log').read_bytes()


class NativeTests(unittest.TestCase):
    def test_reference_and_negative_fixtures_retain_correctness_and_bounded_categories(self):
        for label,source,expectation,categories in runner.fixtures():
            with self.subTest(label=label):
                report,caps,log=native(source)
                runner.validate_fixture(report,expectation,categories)
                runtime.validate_capabilities(caps)
                self.assertNotIn(runner.CANARY,log.decode(errors='replace'))
                self.assertFalse(caps['types']['TextDecoder']=='function')
                if expectation=='failure':
                    feedback=runtime.public_feedback(report,caps)
                    self.assertEqual(set(feedback['unexpected_exception_categories']),categories)
                else:
                    with self.assertRaises(ValueError):runtime.public_feedback(report,caps)

    def test_expected_validation_errors_are_not_reported_as_unexpected_positive_input_errors(self):
        report,_,_=native(task.REFERENCE)
        self.assertEqual(set(report['diagnostics']['exception_categories']),{'Error','TypeError','URIError'})
        self.assertEqual(report['diagnostics']['unexpected_exception_categories'],[])
        self.assertTrue(report['passed'])

    def test_entire_protocol_and_stderr_stream_omit_raw_error_text_including_startup(self):
        for label,source,_,_ in runner.fixtures():
            if runner.CANARY not in source['keys.mjs']:continue
            with self.subTest(label=label),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)
                for n,t in source.items():(root/n).write_text(t)
                packet=json.dumps({'id':'fixed','op':'parse','text':'a=b'})+'\n'
                result=sp.run(['node','--experimental-vm-modules',str(Path(__file__).parent/'record-runtime/worker.mjs'),str(root)],
                    input=packet.encode(),capture_output=True,timeout=5)
                self.assertNotIn(runner.CANARY.encode(),result.stdout+result.stderr)

    def test_intrinsic_snapshot_survives_candidate_modification_of_global_classifier_method(self):
        source={**task.BASELINE,'keys.mjs':"Object.getPrototypeOf=()=>{throw new Error('"+runner.CANARY+"');};\nexport function parseRecord(){throw new TypeError('"+runner.CANARY+"');}\n"}
        report,_,log=native(source)
        self.assertEqual(report['diagnostics']['unexpected_exception_categories'],['TypeError'])
        self.assertNotIn(runner.CANARY.encode(),log)


class ContractTests(unittest.TestCase):
    def test_failed_startup_retains_validated_profile_but_mismatched_profile_is_not_published(self):
        for failure in ('initialization_failed','profile_mismatch'):
            with self.subTest(failure=failure),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);(root/'candidate').mkdir();data=form_verifier.bundle(63,'dev')
                controller=object.__new__(runtime.RecordRuntime);controller.work=root;controller.runner=root/'worker.mjs'
                controller.dataset_hashes={'dev':sha(json.dumps(data,sort_keys=True,ensure_ascii=True).encode())}
                class Session:
                    owner='expected'
                    def create(self,*args,**kwargs):self.args=args;self.kwargs=kwargs;return 'owned'
                    def guard(self):pass
                controller.session=Session()
                class Stream:
                    def close(self):pass
                class Process:
                    stdin=Stream();stdout=Stream()
                    def poll(self):return 65
                class Protocol:
                    ready=False
                    capabilities=None if failure=='profile_mismatch' else frame()
                    def __init__(self,*args,**kwargs):pass
                    def initialize(self):raise legacy.RuntimeFailure(failure)
                    def diagnostics(self):return {'capabilities_validated':self.capabilities is not None}
                events=[]
                def docker(*args):
                    events.append(args)
                    if args[0]=='inspect':return json.dumps([{'Config':{'Labels':{'bmc.owner':'expected'}},'State':{'Running':False,'ExitCode':65,'OOMKilled':False}}])
                    return ''
                with patch.object(runtime.sp,'Popen',return_value=Process()),patch.object(runtime,'RecordProtocol',Protocol),patch.object(runtime.isolation,'docker',side_effect=docker):
                    result=controller.verify('candidate',SimpleNamespace(cache=root/'cache'),data)
                self.assertEqual(result['runtime_failure']['kind'],failure);self.assertNotIn('groups',result)
                self.assertEqual((root/'candidate/capabilities.json').exists(),failure=='initialization_failed')
                self.assertEqual(events,[('inspect','owned'),('stop','-t','2','owned'),('inspect','owned')])
                self.assertEqual(controller.session.kwargs['memory'],512*1024**2);self.assertEqual(controller.session.kwargs['cpus'],2)

    def test_profile_rejects_unknown_extra_or_widened_capabilities_and_failing_selfcheck(self):
        for kind in ('decoder','extra','self-check','extra-frame-field','wrong-profile'):
            value=frame()
            if kind=='decoder':value['types']['TextDecoder']='function'
            elif kind=='extra':value['types']['unapproved']='function'
            elif kind=='self-check':value['self_check']=False
            elif kind=='extra-frame-field':value['message']=runner.CANARY
            else:value['profile']='other'
            with self.subTest(kind=kind),self.assertRaises(ValueError):runtime.public_contract(value)
        p=object.__new__(runtime.RecordProtocol);p.capabilities=None
        with patch.object(p,'read',return_value={'event':'forged'}):
            with self.assertRaisesRegex(legacy.RuntimeFailure,'profile_mismatch'):p.initialize()

    def test_public_contract_and_feedback_pass_source_limits_and_exclude_messages_cases_and_counts(self):
        report=host_report(False);report['diagnostics']={'runtime_profile':runtime.PROFILE,'capabilities_validated':True,
            'unexpected_exception_categories':['ReferenceError'],'message':runner.CANARY,'counts':{'secret':99}}
        feedback=runtime.public_feedback(report,frame());encoded=json.dumps(feedback)
        self.assertNotIn(runner.CANARY,encoded);self.assertNotIn('HIDDEN_CASE',encoded);self.assertNotIn('counts',encoded)
        self.assertIn('TextDecoder and TextEncoder are NOT provided',feedback['runtime_contract'])
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'prompt.txt').write_text(task.CONTRACT+'\n'+runtime.feedback_text(report,frame()))
            self.assertTrue(file_bytes(root,'prompt.txt'))

    def test_unknown_exception_categories_and_incomplete_reports_never_authorize_feedback(self):
        report=host_report(False)
        for categories in ([runner.CANARY],['Error','Error'],None):
            report['diagnostics']={'runtime_profile':runtime.PROFILE,'capabilities_validated':True,'unexpected_exception_categories':categories}
            with self.subTest(categories=categories),self.assertRaises(ValueError):runtime.public_feedback(report,frame())
        with self.assertRaises(ValueError):runtime.public_feedback(legacy.failure_report('candidate_call_timeout',{},b'',True),frame())

    def test_protocol_rejects_raw_error_fields_unknown_categories_and_fake_observation_on_success(self):
        p=object.__new__(runtime.RecordProtocol);p.exception_categories=set();p.unexpected_exception_categories=set();p.expect_valid_input=True
        for value in ({'threw':True,'exception_category':runner.CANARY},
                      {'threw':True,'exception_category':'Error','message':runner.CANARY},
                      {'threw':False,'exception_category':'Error'}):
            with patch.object(legacy.CsvProtocol,'call',return_value=value):
                with self.assertRaises(legacy.RuntimeFailure):p.call('parse',text='x')


class ReceiptTests(unittest.TestCase):
    def fixture(self,base):
        from test_form_diagnosis import ReceiptTests as OldReceipts,native as old_native,REPRODUCTION
        original,_=OldReceipts().fixture(base)
        sources,data,binding,_=runner.audit.saved_trial(base,original/'manifest.json')
        root=base/'coder-tools/diagnosis';root.mkdir()
        value={'experiment':'CODER-62','passed':True,'completed':True,'audit_controls_passed':True,'models_evaluated':False,
            'owned_containers_cleaned':True,'worker_connected':False,'automatic_coding_enabled':False,
            'candidate_modified':False,'candidate_accepted':False,'original':binding,'files':{},'results':{}}
        def write(name,raw):
            p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw);value['files'][name]=sha(raw)
        for exposed in (False,True):
            for name in ('reference','candidate-1','candidate-2'):
                source=task.REFERENCE if name=='reference' else sources[name]
                report,log=old_native(source,exposed)
                label=('diagnostic-textdecoder-' if exposed else 'historical-')+name
                entry={'report':report,'counterfactual_api_exposure':exposed,'source_sha256':{n:sha(t.encode()) for n,t in source.items()}}
                if exposed:entry['observations']=runner.audit.log_probes(log)
                value['results'][label]=entry
                write(label+'/host-verification.json',json.dumps(report).encode());write(label+'/runtime.log',log)
        for name in ('form_diagnosis.py','qualify_form_diagnosis.py','form_task.py','form_verifier.py','csv-runtime/worker.mjs'):
            write('harness/'+name,(Path(__file__).parent/name).read_bytes())
        (root/'manifest.json').write_text(json.dumps(value))
        return root,value

    def test_prior_completed_audit_is_bound_and_changed_evidence_stops_before_runtime_use(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);root,_=self.fixture(base)
            data,binding=runner.prior_audit(base,root/'manifest.json');runner.unchanged(binding)
            self.assertEqual(data['seed'],62)
            (root/'historical-reference/host-verification.json').write_text('{}')
            with self.assertRaises(ValueError):runner.unchanged(binding)
            with self.assertRaises(ValueError):runner.prior_audit(base,root/'manifest.json')

    def test_hash_consistent_changed_score_or_candidate_acceptance_rejects_saved_audit(self):
        for kind in ('score','acceptance'):
            with self.subTest(kind=kind),tempfile.TemporaryDirectory() as tmp:
                base=Path(tmp);root,value=self.fixture(base)
                if kind=='acceptance':value['candidate_accepted']=True
                else:
                    name='historical-candidate-1/host-verification.json';report=value['results']['historical-candidate-1']['report']
                    report['groups'][0]['passed']=True;(root/name).write_text(json.dumps(report));value['files'][name]=sha((root/name).read_bytes())
                (root/'manifest.json').write_text(json.dumps(value))
                with self.assertRaises(ValueError):runner.prior_audit(base,root/'manifest.json')

    def test_pin_inventory_retains_historical_task_and_runtime_pins(self):
        self.assertEqual(set(runner.verify_pins(Path(__file__).parent)),runner.PINNED)

    def test_component_success_is_not_installation_or_model_acceptance_and_cleanup_can_invalidate(self):
        data=form_verifier.bundle(63,'dev')
        for cleanup_fail in (False,True):
            with self.subTest(cleanup_fail=cleanup_fail),tempfile.TemporaryDirectory() as tmp:
                base=Path(tmp);work=base/'trial';work.mkdir()
                expectations={n:(e,c) for n,_,e,c in runner.fixtures()};events=[]
                class Runtime:
                    def __init__(self,*args):pass
                    def gate(self,label,files):
                        root=work/label;root.mkdir();cache=root/'cache';cache.mkdir()
                        for n,t in files.items():(cache/n).write_text(t)
                        return SimpleNamespace(cache=cache)
                    def verify(self,label,*args):
                        events.append(label);expectation,categories=expectations[label]
                        report=host_report(expectation=='pass') if expectation in ('pass','failure') else legacy.failure_report(expectation,{},b'',True)
                        report['diagnostics']={'runtime_profile':runtime.PROFILE,'capabilities_validated':True,'exception_categories':sorted(categories),'unexpected_exception_categories':sorted(categories)}
                        (work/label/'capabilities.json').write_text(json.dumps(frame()));(work/label/'runtime.log').write_text('')
                        return report
                    def close(self):
                        events.append('closed')
                        if cleanup_fail:raise ValueError('fixture cleanup failure')
                with patch.object(runtime,'RecordRuntime',Runtime),patch.object(runner,'unchanged'),patch.object(runner.foundation,'guard'):
                    result=runner.evaluate(base,work,data,{})
                self.assertIs(result['passed'],not cleanup_fail)
                self.assertFalse(result['models_evaluated']);self.assertFalse(result['installed_runtime_changed'])
                self.assertFalse(result['worker_connected']);self.assertFalse(result['candidate_accepted'])
                self.assertEqual(events[-1],'closed');self.assertEqual(len(result['results']),len(runner.fixtures()))

    def test_duplicate_attempt_preserves_marker_and_blocks_second_runtime_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);(base/'coder-tools').mkdir();(base/'fbm-coder-19').mkdir()
            argv=['record','--base',str(base),'--audit-receipt',str(base/'unused/manifest.json')]
            with contextlib.ExitStack() as stack:
                for obj,name,value in ((runner.os,'getuid',1001),(runner.os,'getgid',1001),(runner.foundation,'guard',None),
                                       (runner,'prior_audit',(form_verifier.bundle(63,'dev'),{}))):
                    stack.enter_context(patch.object(obj,name,return_value=value))
                stack.enter_context(patch.object(runner.signal,'signal'));stack.enter_context(patch('sys.argv',argv))
                stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                evaluate=stack.enter_context(patch.object(runner,'evaluate',return_value={'passed':False}))
                with self.assertRaises(SystemExit):runner.main()
                marker=base/'coder-tools/coder-63-once/attempt.json';raw=marker.read_bytes()
                with self.assertRaisesRegex(ValueError,'already has an attempt'):runner.main()
                self.assertEqual(marker.read_bytes(),raw);self.assertEqual(evaluate.call_count,1)


if __name__=='__main__':unittest.main()
