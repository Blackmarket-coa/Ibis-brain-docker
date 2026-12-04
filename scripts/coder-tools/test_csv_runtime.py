import contextlib
import io
import json
from pathlib import Path
import subprocess as sp
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import csv_runtime as runtime
import csv_task
import csv_verifier
import qualify_csv_runtime as runner
from source_gate import sha


def native(files, data, heap=128):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name, text in files.items(): (root/name).write_text(text)
        with (root/'runtime.log').open('wb') as log:
            process = sp.Popen(['node', '--max-old-space-size='+str(heap), '--experimental-vm-modules',
                str(Path(__file__).parent/'csv-runtime/worker.mjs'), str(root)],
                stdin=sp.PIPE, stdout=sp.PIPE, stderr=log, bufsize=0)
            protocol = None; failure = None; result = None
            try:
                protocol = runtime.CsvProtocol(process)
                result = csv_verifier.Verifier(protocol, data).run()
            except runtime.RuntimeFailure as error: failure = error.kind
            finally:
                process.stdin.close()
                try: process.wait(timeout=5)
                finally:
                    if process.poll() is None: process.kill(); process.wait(timeout=5)
                    process.stdout.close()
        state = {'Running': False, 'ExitCode': process.returncode, 'OOMKilled': False}
        if failure or process.returncode:
            return runtime.failure_report(failure or 'nonzero_runtime_exit', state,
                (root/'runtime.log').read_bytes()[-8192:], bool(protocol and protocol.ready))
        result.update(runtime_exit=0, outcome='completed', checks_completed=True)
        return result


class NativeRuntimeTests(unittest.TestCase):
    def test_reference_and_ordinary_failures_still_produce_complete_behavioral_groups(self):
        data = csv_verifier.bundle(60, 'dev')
        for name, files, expected in runner.controls()[:2]:
            with self.subTest(name=name): self.assertTrue(runner.accepted(native(files, data), expected))
        frozen = {**csv_task.REFERENCE, 'keys.mjs': csv_task.REFERENCE['keys.mjs'].replace('return fields;', 'return Object.freeze(fields);')}
        self.assertTrue(runner.accepted(native(frozen, data), 'pass'))

    def test_loops_output_getters_memory_and_syntax_are_bounded_distinct_failures(self):
        data = csv_verifier.bundle(60, 'dev')
        for name, files, expected in runner.controls()[2:]:
            with self.subTest(name=name):
                started = time.monotonic(); result = native(files, data)
                self.assertLess(time.monotonic()-started, 6)
                self.assertTrue(runner.accepted(result, expected), result)
                self.assertNotIn('groups', result)
                with self.assertRaises(ValueError): csv_task.validate_report(result)

    def test_model_shaped_unquoted_newline_stalls_are_reproduced_without_saved_evidence(self):
        files = {**csv_task.BASELINE, 'keys.mjs': '''export function parseRecord(text) {
          if (typeof text !== 'string') throw new TypeError();
          const out=[]; let i=0;
          while (i<text.length) {
            let field=''; while(i<text.length && text[i]!==',' && text[i]!=='\\n') field+=text[i++];
            out.push(field); if(text[i]===',') i++;
          } return out;
        }'''}
        report = native(files, csv_verifier.bundle(61, 'dev'))
        self.assertIn(report['runtime_failure']['kind'], ('candidate_call_timeout', 'node_heap_exhausted'))


class ProtocolTests(unittest.TestCase):
    def test_changed_container_ownership_prevents_direct_stop(self):
        controller=object.__new__(runtime.CsvRuntime);controller.session=SimpleNamespace(owner='expected')
        with patch.object(runtime.isolation,'docker',return_value='[{"Config":{"Labels":{"bmc.owner":"other"}},"State":{}}]'):
            with self.assertRaisesRegex(ValueError,'ownership changed'):controller.owned_state('id')

    def test_deadline_and_bad_frames_cannot_become_parser_exceptions_or_group_failures(self):
        protocol = object.__new__(runtime.CsvProtocol)
        protocol.process = SimpleNamespace(stdin=SimpleNamespace(write=lambda data: None, flush=lambda: None))
        for frame in ({'id': 'wrong', 'ok': True}, {'ok': 'true'}, []):
            with patch.object(protocol, 'read', return_value=frame):
                with self.assertRaisesRegex(runtime.RuntimeFailure, 'protocol_error'): protocol.call('parse', text='x')
        protocol.buffer = b''; protocol.guard = lambda: None
        with patch.object(runtime.Protocol, 'read', side_effect=TimeoutError()):
            with self.assertRaisesRegex(runtime.RuntimeFailure, 'host_deadline_exceeded'): protocol.read(2)

    def test_guard_revocation_is_not_mislabeled_as_candidate_failure(self):
        def guard(): raise ValueError('revoked source')
        with self.assertRaises(runtime.GuardFailure): runtime.CsvProtocol(SimpleNamespace(), guard)

    def test_heap_and_container_oom_are_separate_from_unexplained_exit(self):
        for state, log, expected in (
            ({'OOMKilled': True}, b'', 'container_oom_killed'),
            ({'OOMKilled': False}, b'FATAL ERROR: Reached heap limit heap out of memory', 'node_heap_exhausted'),
            ({'OOMKilled': False}, b'permission denied', 'runtime_exited')):
            result = runtime.failure_report('runtime_exited', state, log, True)
            self.assertEqual(result['runtime_failure']['kind'], expected)

    def test_runtime_failure_reports_never_pass_or_become_feedback(self):
        result = runtime.failure_report('candidate_call_timeout', {'ExitCode': 124}, b'', True)
        with self.assertRaises(ValueError): csv_task.feedback(result)
        with self.assertRaises(ValueError): csv_task.validate_report(result)
        self.assertFalse(result['passed']); self.assertFalse(result['checks_completed'])


class EvidenceTests(unittest.TestCase):
    def test_one_shot_marker_prevents_duplicate_offline_attempt_and_never_loads_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);root,_=self.fixture(base);(base/'fbm-coder-19').mkdir()
            argv=['offline','--base',str(base),'--failed-receipt',str(root/'manifest.json')]
            with contextlib.ExitStack() as stack:
                for obj,name,value in ((runner.os,'getuid',1001),(runner.os,'getgid',1001),(runner.foundation,'guard',None)):
                    stack.enter_context(patch.object(obj,name,return_value=value))
                stack.enter_context(patch.object(runner.signal,'signal'))
                stack.enter_context(patch('sys.argv',argv))
                stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                evaluate=stack.enter_context(patch.object(runner,'evaluate',return_value={'passed':False}))
                model=stack.enter_context(patch.object(runtime.historical.base_runtime,'ready_engine',side_effect=AssertionError('no inference')))
                with self.assertRaises(SystemExit):runner.main()
                marker=base/'coder-tools/coder-60-once/attempt.json';original=marker.read_bytes()
                with self.assertRaisesRegex(ValueError,'already has an attempt'):runner.main()
                self.assertEqual(marker.read_bytes(),original);self.assertEqual(evaluate.call_count,1)
                model.assert_not_called()

    def test_expected_replay_is_component_success_only_and_cleanup_failure_invalidates_it(self):
        for cleanup_fail in (False,True):
            with self.subTest(cleanup_fail=cleanup_fail),tempfile.TemporaryDirectory() as tmp:
                base=Path(tmp);root,_=self.fixture(base);work=base/'trial';work.mkdir()
                source,data,binding=runner.saved_candidate(base,root/'manifest.json')
                events=[]
                class Controller:
                    def __init__(self,*args):pass
                    def gate(self,label,files):return None
                    def verify(self,label,*args):
                        events.append(label)
                        if label in ('reference','baseline'):
                            return {'passed':label=='reference','runtime_exit':0,'assertions':7,'outcome':'completed',
                                'checks_completed':True,'groups':[{'name':n,'passed':label=='reference'} for n in csv_task.VIOLATIONS]}
                        kind={'heap-growth':'node_heap_exhausted','syntax-error':'initialization_failed'}.get(label,'candidate_call_timeout')
                        return runtime.failure_report(kind,{'ExitCode':124},b'',True)
                    def close(self):
                        events.append('closed')
                        if cleanup_fail:raise ValueError('cleanup fixture failure')
                with patch.object(runtime,'CsvRuntime',Controller),patch.object(runner.foundation,'guard'),contextlib.redirect_stdout(io.StringIO()):
                    result=runner.evaluate(base,work,source,data,binding)
                self.assertIs(result['passed'],not cleanup_fail)
                self.assertFalse(result['saved_candidate_passed']);self.assertFalse(result['models_evaluated'])
                self.assertFalse(result['worker_connected']);self.assertEqual(events[-2:],['saved-candidate','closed'])

    def test_docker_runtime_retains_before_after_state_and_typed_timeout_without_fake_groups(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);directory=root/'candidate';directory.mkdir();data=csv_verifier.bundle(2,'dev')
            controller=object.__new__(runtime.CsvRuntime)
            controller.work=root;controller.runner=root/'worker.mjs'
            controller.dataset_hashes={'dev':sha(runtime.historical.serialized(data))}
            events=[]
            class Session:
                owner='expected'
                def create(self,*args,**kwargs):
                    self.kwargs=kwargs;self.command=args[3];return 'id'
                def guard(self):pass
            controller.session=Session()
            class Stream:
                def close(self):pass
            class Process:
                stdin=Stream();stdout=Stream()
                def poll(self):return 124
            def protocol(*args):raise runtime.RuntimeFailure('candidate_call_timeout')
            def docker(*args):
                events.append(args)
                if args[0]=='inspect':return json.dumps([{'Config':{'Labels':{'bmc.owner':'expected'}},
                    'State':{'Running':False,'ExitCode':124,'OOMKilled':False}}])
                return ''
            with patch.object(runtime.sp,'Popen',return_value=Process()),patch.object(runtime,'CsvProtocol',side_effect=protocol),patch.object(runtime.isolation,'docker',side_effect=docker):
                report=controller.verify('candidate',SimpleNamespace(cache=root/'cache'),data)
            self.assertTrue(runner.accepted(report,'candidate_call_timeout'))
            self.assertEqual(events,[('inspect','id'),('stop','-t','2','id'),('inspect','id')])
            self.assertTrue((directory/'state-before-stop.json').is_file())
            self.assertTrue((directory/'state-after-stop.json').is_file())
            self.assertEqual(controller.session.kwargs['memory'],512*1024**2)
            self.assertIn('--max-old-space-size=128',controller.session.command)

    def fixture(self, base):
        root=base/'coder-tools/failed'; root.mkdir(parents=True)
        data=csv_verifier.bundle(99,'dev')
        files={'edits/'+n:t.encode() for n,t in csv_task.BASELINE.items()}
        files.update({'candidate-1/host-verification.json':b'{"passed":false,"runtime_error":"Candidate runtime exited"}',
            'candidate-1/runtime.log':b'FATAL ERROR: Reached heap limit Allocation failed - JavaScript heap out of memory',
            'cases/dev.json':json.dumps(data).encode()})
        value={'experiment':'CODER-59','passed':False,'models_evaluated':True,'owned_containers_cleaned':True,
            'repair_used':False,'author_generations_started':1,'error':'Incomplete or inconsistent CSV host report',
            'worker_connected':False,'automatic_coding_enabled':False,
            'files':{n:sha(b) for n,b in files.items()},'dataset_ids':{'dev':sorted(csv_verifier.input_ids(data))}}
        for n,b in files.items():
            p=root/n;p.parent.mkdir(exist_ok=True);p.write_bytes(b)
        (root/'manifest.json').write_text(json.dumps(value))
        return root, value

    def test_replay_binds_original_source_runtime_and_development_data_and_detects_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp); root, _=self.fixture(base)
            source,data,binding=runner.saved_candidate(base,root/'manifest.json')
            self.assertEqual(source,csv_task.BASELINE);self.assertEqual(data['seed'],99)
            runner.unchanged(binding)
            (root/'edits/keys.mjs').write_text('changed')
            with self.assertRaisesRegex(ValueError,'Original'): runner.unchanged(binding)
            with self.assertRaisesRegex(ValueError,'Saved evidence'): runner.saved_candidate(base,root/'manifest.json')

    def test_hash_consistent_but_changed_readonly_source_or_wrong_historical_outcome_is_rejected(self):
        for readonly in (False,True):
            with self.subTest(readonly=readonly),tempfile.TemporaryDirectory() as tmp:
                base=Path(tmp);root,value=self.fixture(base)
                if readonly:
                    p=root/'edits/inventory.mjs';p.write_text('changed')
                    value['files']['edits/inventory.mjs']=sha(p.read_bytes())
                else:value['passed']=True
                (root/'manifest.json').write_text(json.dumps(value))
                with self.assertRaises(ValueError):runner.saved_candidate(base,root/'manifest.json')

    def test_runtime_pins_cover_new_boundary_and_preserve_historical_pins(self):
        scripts=Path(__file__).parent
        self.assertEqual(set(runner.verify_pins(scripts)),runner.PINNED)

    def test_control_failure_stops_before_saved_replay_but_still_cleans_up(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);work=base/'trial';work.mkdir();root,_=self.fixture(base)
            source,data,binding=runner.saved_candidate(base,root/'manifest.json');events=[]
            class Controller:
                def __init__(self,*args):pass
                def gate(self,label,files):return None
                def verify(self,label,*args):events.append(label);return {'passed':False,'outcome':'runtime_failure'}
                def close(self):events.append('closed')
            with patch.object(runtime,'CsvRuntime',Controller),patch.object(runner.foundation,'guard'):
                result=runner.evaluate(base,work,source,data,binding)
            self.assertFalse(result['passed']);self.assertFalse(result['models_evaluated'])
            self.assertEqual(events,['reference','closed']);self.assertTrue(result['owned_containers_cleaned'])


if __name__ == '__main__': unittest.main()
