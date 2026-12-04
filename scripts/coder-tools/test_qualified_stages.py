import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import qualify_staged_reservations as qualification


class QualifiedStageLauncherTests(unittest.TestCase):
    def launch(self, base, component, passed=False):
        (base / 'coder-tools').mkdir(exist_ok=True)
        (base / 'fbm-coder-19').mkdir(exist_ok=True)
        argv = ['qualify_scoped_stages.py', '--base', str(base), '--tool-receipt', str(base / 'tool-receipt.json'),
                '--application-receipt', str(base / 'manifest.json'), '--prior-receipt', str(base / 'navigation.json')]
        output = {'passed': passed, 'models_evaluated': False, 'owned_containers_cleaned': True}
        with contextlib.ExitStack() as stack:
            for obj, name, value in (
                (qualification.os, 'getuid', 1001), (qualification.os, 'getgid', 1001),
                (qualification.foundation, 'guard', None), (qualification.reuse, 'verify_oracle', None),
                (qualification.reuse, 'verified_prior', {'fixture': True}),
                (qualification.environment, 'qualified_application', component),
                (qualification.contracts, 'prior_receipt', {'fixture': True}),
                (qualification.reuse, 'verify_image', None),
                (qualification.isolation, 'docker', json.dumps([{}])),
            ):
                stack.enter_context(patch.object(obj, name, return_value=value))
            probes = stack.enter_context(patch.object(qualification.environment, 'scope_probes', side_effect=AssertionError('Qualified setup repeated')))
            evaluator = stack.enter_context(patch.object(qualification, 'evaluate', return_value=output))
            stack.enter_context(patch.object(qualification.signal, 'signal'))
            stack.enter_context(patch('sys.argv', argv))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            error = None
            try: qualification.main(qualified_scope=True)
            except (ValueError, SystemExit) as failure: error = failure
            return error, evaluator.call_count, probes.call_count

    def test_separate_trial_reuses_scoped_evidence_without_extra_setup_or_budget(self):
        for passed in (False, True):
            with self.subTest(passed=passed), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp)
                component = {'fixture_count': 7, 'path': 'qualified-receipt', 'sha256': 'fixture-sha'}
                error, evaluations, probes = self.launch(base, component, passed)
                self.assertEqual(evaluations, 1); self.assertEqual(probes, 0)
                self.assertIsNone(error) if passed else self.assertIsInstance(error, SystemExit)
                paths = list((base / 'coder-tools').glob('qualified-stages.*/manifest.json'))
                self.assertEqual(len(paths), 1)
                receipt = json.loads(paths[0].read_text())
                self.assertEqual(receipt['experiment'], 'CODER-56')
                self.assertEqual(receipt['passed'], passed)
                self.assertEqual(receipt['write_scope_probes']['reused_qualified_receipt'], component)
                self.assertEqual((receipt['max_author_generations'], receipt['max_review_generations'], receipt['max_repairs']), (3, 1, 0))
                self.assertFalse(receipt['worker_connected']); self.assertFalse(receipt['automatic_coding_enabled'])
                self.assertTrue(receipt['owned_containers_cleaned'])

    def test_older_five_case_component_stops_before_any_comparison(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            error, evaluations, probes = self.launch(base, {'fixture_count': 5})
            self.assertIsInstance(error, ValueError)
            self.assertEqual((evaluations, probes), (0, 0))
            self.assertEqual(list((base / 'coder-tools').glob('qualified-stages.*')), [])

    def test_second_invocation_is_blocked_by_durable_attempt_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); component = {'fixture_count': 7, 'path': 'qualified-receipt'}
            self.launch(base, component, passed=False)
            marker = base / 'coder-tools/coder-56-once/attempt.json'
            saved = marker.read_bytes()
            error, evaluations, probes = self.launch(base, component, passed=True)
            self.assertIsInstance(error, ValueError)
            self.assertIn('already has a recorded attempt', str(error))
            self.assertEqual((evaluations, probes), (0, 0))
            self.assertEqual(marker.read_bytes(), saved)
            self.assertEqual(len(list((base / 'coder-tools').glob('qualified-stages.*'))), 1)

    def test_mode_is_explicit_boolean(self):
        with self.assertRaisesRegex(ValueError, 'Invalid qualified-scope'):
            qualification.main(qualified_scope='yes')


if __name__ == '__main__': unittest.main()
