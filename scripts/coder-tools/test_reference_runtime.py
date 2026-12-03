import contextlib
import copy
import importlib.metadata
import io
import json
from pathlib import Path
import socket
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import aider_adapter as adapter
import qualify_model_tools as isolation
import reference_runtime as runtime
from reservation_benchmark import BASELINE


class ReferenceTests(unittest.TestCase):
    def test_fixed_alias_timeouts_profiles_and_legacy_defaults_are_distinct(self):
        self.assertEqual(adapter.model_settings(), ("Qwen-Coder-Tools", 600))
        self.assertEqual(adapter.model_settings("hermes-reference"), (runtime.ALIAS, 7200))
        with self.assertRaises(ValueError): adapter.model_settings("external-provider")
        p = adapter.sampling_settings("hermes-publisher-v1")
        self.assertEqual((p["temperature"], p["top_p"], p["top_k"], p["repeat_penalty"]), (.6, .95, 20, 1.0))
        self.assertEqual(adapter.sampling_settings(), {"temperature": 0, "seed": 1})

    def test_duration_extensions_are_fixed_and_do_not_remove_pause_source_or_disk_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for timeout in (2700, 9000):
                session = isolation.Session(root, root, timeout_seconds=timeout)
                calls = []
                session.source_guard = lambda: calls.append("source")
                with patch.object(isolation.foundation, "guard", lambda base: calls.append("foundation")), patch.object(isolation.time, "monotonic", return_value=session.started + timeout - 1):
                    session.guard()
                self.assertEqual(calls, ["foundation", "source"])
                with patch.object(isolation.foundation, "guard"), patch.object(isolation.time, "monotonic", return_value=session.started + timeout + 1):
                    with self.assertRaises(TimeoutError): session.guard()
            for bad in (True, 0, 30000, float('inf')):
                with self.assertRaises(ValueError): isolation.Session(root, root, timeout_seconds=bad)

    def test_reference_requires_exact_size_digest_regular_file_and_memory_reserve(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "model.gguf"; path.write_bytes(b"GGUF-test")
            count = []
            with patch.object(runtime, "MODEL_BYTES", 9), patch.object(runtime, "MODEL_SHA", runtime.hashlib.sha256(path.read_bytes()).hexdigest()):
                runtime.model_digest(path, lambda: count.append(1))
            self.assertTrue(count)
            with self.assertRaises(ValueError): runtime.model_digest(path, lambda: None)
            link = Path(tmp) / "link.gguf"; link.symlink_to(path)
            with self.assertRaises(ValueError): runtime.model_digest(link, lambda: None)
        with patch('builtins.open', return_value=io.StringIO('MemAvailable: 1 kB\n')):
            with self.assertRaises(ValueError): runtime.available_memory()

    def test_author_must_be_owned_and_stopped_before_reviewer_can_start(self):
        session = SimpleNamespace(owned=['engine', 'client'], owner='test-owner')
        original = {
            'client': {'HostConfig': {'NetworkMode': 'container:engine'}, 'Config': {'Labels': {'bmc.owner': 'test-owner'}}, 'State': {'Running': True}},
            'engine': {'Config': {'Labels': {'bmc.owner': 'test-owner'}}, 'State': {'Running': True}},
        }
        for bad in ('none', 'unowned', 'label', 'stuck'):
            states = copy.deepcopy(original); stopped = []
            chosen = SimpleNamespace(owned=session.owned[:] if bad != 'unowned' else ['client'], owner=session.owner)
            if bad == 'label': states['engine']['Config']['Labels']['bmc.owner'] = 'other'
            def docker(*args):
                if args[0] == 'inspect': return json.dumps([states[args[1]]])
                if args[0] == 'stop':
                    stopped.append(args[-1])
                    if bad != 'stuck': states[args[-1]]['State']['Running'] = False
                    return ''
                raise AssertionError('Unexpected Docker mutation')
            with patch.object(runtime.isolation, 'docker', docker):
                if bad == 'none':
                    with contextlib.redirect_stdout(io.StringIO()): runtime.stop_author(chosen, 'client')
                    self.assertEqual(stopped, ['engine', 'client'])
                else:
                    with self.assertRaises(ValueError): runtime.stop_author(chosen, 'client')
                    if bad != 'stuck': self.assertEqual(stopped, [])



class ReferenceWorkflowTests(unittest.TestCase):
    def run_reference(self, *, passing=True, stop_failure=False):
        import compare_aider_reservations as compare
        from reservation_benchmark import REFERENCE
        from test_iterative_reservations import report, reviewing
        from test_reservation_benchmark import response
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); events = []; current = {}
            class Controller:
                def __init__(self, base, work, **kwargs):
                    self.work = work
                    self.session = SimpleNamespace(owned=['engine'], work=work)
                    assert kwargs['timeout_seconds'] == 9000
                def gate(self, label, files): return files
                def verify(self, label, files, seed):
                    events.append(label)
                    return report(label != 'baseline' and (passing or not label.startswith('candidate')))
                def close(self): events.append('cleanup')
            def author(session, image, files, state, script, label, **kwargs):
                events.append('author')
                self.assertEqual(kwargs['model_profile'], 'hermes-reference')
                self.assertNotIn('Trusted development feedback', kwargs['message'].read_text())
                current.update(REFERENCE)
                for name, content in current.items(): (files / name).write_text(content)
                return {'models_evaluated': False, 'synthetic_test': True}
            def stop(*args):
                events.append('stop_author')
                if stop_failure: raise ValueError('Owned author still running')
            def review(*args):
                events.append('review')
                messages = args[-2]
                text = json.dumps(messages)
                for hidden in ('12345', '67890', 'development_failures'):
                    self.assertNotIn(hidden, text)
                return response(reviewing(current))
            with contextlib.ExitStack() as stack:
                for target, name, value in (
                    (compare.contracts, 'prior_receipt', lambda *a: {}),
                    (compare.benchmark, 'Benchmark', Controller),
                    (compare.reference_runtime, 'ready_engine', lambda *a: events.append('hermes_start') or 'client'),
                    (compare.benchmark.isolation, 'docker', lambda *a: json.dumps([{'HostConfig': {'NetworkMode': 'container:engine'}}])),
                    (compare.qualify_aider, 'run_adapter', author),
                    (compare, 'effective_sampling', lambda *a: {}),
                    (compare.reference_runtime, 'stop_author', stop),
                    (compare.benchmark, 'ready_engine', lambda *a: events.append('qwen_start') or 'review-client'),
                    (compare.structured, 'model_request', review),
                ): stack.enter_context(patch.object(target, name, value))
                stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                result = compare.evaluate(root, root, 'fixture-image', Path(adapter.__file__), root / 'prior',
                    model_profile='hermes-reference', sampling_profile='hermes-publisher-v1', sequences=(12345, 67890))
            return result, events

    def test_one_candidate_pass_requires_unrevealed_and_review_after_verified_stop(self):
        result, events = self.run_reference()
        self.assertIs(result['passed'], True)
        self.assertEqual(result['max_candidate_generations'], 1)
        self.assertEqual(result['max_feedback_repairs'], 0)
        self.assertEqual(events.count('author'), 1)
        self.assertLess(events.index('stop_author'), events.index('qwen_start'))
        self.assertLess(events.index('qwen_start'), events.index('review'))
        self.assertIn('unrevealed', events)
        self.assertEqual(events[-1], 'cleanup')

    def test_failed_author_gets_no_repair_or_unrevealed_even_if_reviewer_approves(self):
        result, events = self.run_reference(passing=False)
        self.assertIs(result['passed'], False)
        self.assertEqual(events.count('author'), 1)
        self.assertNotIn('unrevealed', events)
        self.assertIn('review', events)
        self.assertIn('One-candidate', result['stop_reason'])

    def test_failed_author_stop_prevents_loading_reviewer_and_preserves_cleanup(self):
        result, events = self.run_reference(stop_failure=True)
        self.assertIs(result['passed'], False)
        self.assertNotIn('qwen_start', events)
        self.assertNotIn('review', events)
        self.assertEqual(events[-1], 'cleanup')


try:
    HAVE_AIDER = importlib.metadata.version('aider-chat') == adapter.VERSION
except importlib.metadata.PackageNotFoundError:
    HAVE_AIDER = False


@unittest.skipUnless(HAVE_AIDER, 'Pinned Aider package exercised separately')
class ActualReferenceAdapterTests(unittest.TestCase):
    def test_actual_package_emits_reference_alias_and_profile_without_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'source'; root.mkdir(); state = Path(tmp) / 'state'; state.mkdir()
            for name, source in BASELINE.items(): (root / name).write_text(source)
            before = BASELINE['keys.mjs']; after = before.replace("return owner + ':' + requestId;", 'return JSON.stringify([owner, requestId]);')
            response = f'keys.mjs\n```javascript\n<<<<<<< SEARCH\n{before.rstrip()}\n=======\n{after.rstrip()}\n>>>>>>> REPLACE\n```'
            with patch.object(socket.socket, 'connect', side_effect=AssertionError('Unexpected network')), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                result = adapter.edit(root, state, 'Apply the known edit', response, sampling_profile='hermes-publisher-v1', model_profile='hermes-reference')
            self.assertIs(result['completed'], True)
            self.assertIs(result['models_evaluated'], False)
            request = json.loads((state / 'request.json').read_text())
            self.assertEqual(request['model'], runtime.ALIAS)
            self.assertEqual(request['temperature'], .6)
            self.assertEqual(request['max_tokens'], 3072)
            self.assertEqual((root / 'keys.mjs').read_text(), after)


if __name__ == '__main__': unittest.main()
