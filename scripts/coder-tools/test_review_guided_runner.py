import contextlib
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import qualify_review_guided_identity as runner
from reservation_benchmark import REFERENCE
from test_iterative_reservations import report
from test_review_guided_identity import opening_files, failed_report


class RunnerTests(unittest.TestCase):
    def exercise(self, base, *, reproduce=True, fail_author=False, cleanup_fail=False, usage=True):
        work = base / 'trial'; work.mkdir()
        calls = []; closed = []
        class Controller:
            def __init__(self, base, work): self.session = SimpleNamespace(owned=['engine'])
            def gate(self, label, files):
                cache = work / label / 'cache'; cache.mkdir(parents=True)
                for name, text in files.items(): (cache / name).write_text(text)
                return SimpleNamespace(cache=cache)
            def verify(self, label, gate, seed):
                if label.startswith('reference'): return report(True)
                if label == 'opening': return failed_report() if reproduce else report(True)
                value = report(False); next(g for g in value['groups'] if g['name'] == 'keys')['passed'] = True
                return value
            def close(self):
                closed.append(True)
                if cleanup_fail: raise ValueError('fixture cleanup failure')
        def author(session, image, root, state, script, label, **kwargs):
            calls.append(kwargs)
            if fail_author: raise ValueError('fixture application failure')
            self.assertEqual(kwargs['writable_file'], 'keys.mjs')
            self.assertEqual(kwargs['sampling_profile'], 'qwen-publisher-v1')
            state.mkdir(); (state / 'response.json').write_text(json.dumps({'usage': {'completion_tokens': 4} if usage else {}}))
            (root / 'keys.mjs').write_text(REFERENCE['keys.mjs'])
            return {'fixture': True}
        def docker(*args):
            if args[:2] == ('image', 'inspect'): return json.dumps([{}])
            if args == ('inspect', 'client'): return json.dumps([{'HostConfig': {'NetworkMode': 'container:engine'}}])
            raise AssertionError('Unexpected Docker operation')
        binding = {'identity_finding': {'area': 'identity', 'path': 'keys.mjs', 'quote': "return owner + ':' + requestId;", 'comment': 'Ambiguous identity pair encoding.'},
                   'host_failure': {'group': 'keys', 'violation': 'Identity tuples collide'}}
        with contextlib.ExitStack() as stack:
            for obj, name, effect in ((runner.benchmark, 'Benchmark', Controller), (runner.qualify_aider, 'run_adapter', author),
                                      (runner.isolation, 'docker', docker)):
                stack.enter_context(patch.object(obj, name, side_effect=effect))
            ready = stack.enter_context(patch.object(runner.benchmark, 'ready_engine', return_value='client'))
            stack.enter_context(patch.object(runner.sampler, 'effective_sampling', return_value={'fixture': True}))
            stack.enter_context(patch.object(runner.reuse, 'verify_image'))
            stack.enter_context(patch.object(runner.reuse, 'verify_oracle'))
            stack.enter_context(patch.object(runner.foundation, 'guard'))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            result = runner.evaluate(base, work, opening_files(), binding, (604334591, 818239071))
        return result, calls, ready.call_count, closed

    def test_one_author_receipt_qualifies_only_identity_and_persists_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, calls, ready, closed = self.exercise(Path(tmp))
            self.assertTrue(result['passed']); self.assertTrue(result['identity_repair_passed'])
            self.assertFalse(result['full_package_passed']); self.assertEqual((len(calls), ready, len(closed)), (1, 1, 1))
            self.assertEqual(result['max_new_review_generations'], 0)
            self.assertEqual(result['max_later_stage_generations'], 0)
            self.assertFalse(result['worker_connected']); self.assertFalse(result['automatic_coding_enabled'])
            self.assertTrue((Path(tmp) / 'trial/manifest.json').is_file())
            self.assertTrue((Path(tmp) / 'trial/repair.patch').is_file())

    def test_nonreproduced_opening_blocks_even_engine_loading(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, calls, ready, closed = self.exercise(Path(tmp), reproduce=False)
            self.assertFalse(result['passed']); self.assertFalse(result['models_evaluated'])
            self.assertEqual((len(calls), ready, len(closed)), (0, 0, 1))

    def test_author_cleanup_or_missing_model_evidence_cannot_pass(self):
        for change in ({'fail_author': True}, {'cleanup_fail': True}, {'usage': False}):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as tmp:
                result, calls, ready, closed = self.exercise(Path(tmp), **change)
                self.assertFalse(result['passed'])
                self.assertEqual((len(calls), ready, len(closed)), (1, 1, 1))

    def test_durable_guard_blocks_a_second_separate_repair_without_modifying_prior(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); (base / 'coder-tools').mkdir(); (base / 'fbm-coder-19').mkdir()
            binding = {'sequences': (11, 22)}
            argv = ['repair', '--base', str(base), '--tool-receipt', str(base / 'tool'), '--application-receipt', str(base / 'application'),
                    '--prior-receipt', str(base / 'navigation'), '--failed-receipt', str(base / 'failed')]
            with contextlib.ExitStack() as stack:
                for obj, name, value in ((runner.os, 'getuid', 1001), (runner.os, 'getgid', 1001),
                        (runner.foundation, 'guard', None), (runner.reuse, 'verify_oracle', None),
                        (runner.reuse, 'verified_prior', {'sequences': (11, 22)}),
                        (runner.environment, 'qualified_application', {'fixture_count': 7}),
                        (runner.contracts, 'prior_receipt', {'fixture': True}),
                        (runner.repair, 'load_failed_stage', (opening_files(), binding))):
                    stack.enter_context(patch.object(obj, name, return_value=value))
                evaluate = stack.enter_context(patch.object(runner, 'evaluate', return_value={'passed': False}))
                stack.enter_context(patch.object(runner.signal, 'signal')); stack.enter_context(patch('sys.argv', argv))
                stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                with self.assertRaises(SystemExit): runner.main()
                marker = base / 'coder-tools/coder-57-once/attempt.json'; saved = marker.read_bytes()
                with self.assertRaisesRegex(ValueError, 'already has a recorded attempt'): runner.main()
                self.assertEqual(evaluate.call_count, 1); self.assertEqual(marker.read_bytes(), saved)
                self.assertEqual(len(list((base / 'coder-tools').glob('review-guided-identity.*'))), 1)
                self.assertFalse((base / 'coder-tools/coder-56-once').exists())


if __name__ == '__main__': unittest.main()
