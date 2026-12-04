import contextlib
import copy
import io
import json
from pathlib import Path
import subprocess as sp
import tempfile
import unittest
from unittest.mock import patch

import identity_diagnostic as diagnostic
import qualify_identity_audit as runner
import review_guided_identity as lineage
from reservation_benchmark import REFERENCE
from reservation_verifier import Protocol, Verifier
from source_gate import sha
from test_iterative_reservations import report
from test_review_guided_identity import opening_files, failed_report
import test_review_guided_identity as prior_fixtures


def percent_repair():
    files = opening_files()
    files['keys.mjs'] = files['keys.mjs'].replace("return owner + ':' + requestId;",
        "return owner.replace(/:/g, '%3A') + ':' + requestId.replace(/:/g, '%3A');")
    return files


def run_trusted(files):
    with tempfile.TemporaryDirectory() as tmp:
        for name, text in files.items(): (Path(tmp) / name).write_text(text)
        worker = Path(__file__).parent / 'reservation-benchmark/worker.mjs'
        process = sp.Popen(['node', '--experimental-vm-modules', str(worker), tmp],
            stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.PIPE, bufsize=0)
        try:
            protocol = Protocol(process); legacy = Verifier(protocol, 0)
            try: legacy.keys(); fixed = True
            except AssertionError: fixed = False
            expanded = diagnostic.IdentityAudit(protocol).run()
            process.stdin.close(); process.stdin = None; process.wait(timeout=5)
            if process.returncode != 0: raise AssertionError('Trusted control did not exit cleanly')
            return fixed, expanded
        finally:
            if process.poll() is None: process.kill()
            process.communicate(timeout=5)


class DiagnosticTests(unittest.TestCase):
    def test_historical_false_acceptance_is_exposed_by_an_actual_counterexample(self):
        fixed, expanded = run_trusted(percent_repair())
        self.assertTrue(fixed); self.assertFalse(expanded['passed'])
        alias = next(g for g in expanded['groups'] if g['name'] == 'escape_aliases')
        self.assertFalse(alias['passed'])
        self.assertEqual(alias['counterexample'], {'first': {'owner': 'a:b', 'requestId': 'c'},
            'second': {'owner': 'a%3Ab', 'requestId': 'c'}, 'key': 'a%3Ab:c'})

    def test_two_distinct_injective_encoding_controls_pass(self):
        prefix = dict(REFERENCE)
        prefix['keys.mjs'] = prefix['keys.mjs'].replace('return JSON.stringify([owner, requestId]);', "return owner.length + ':' + owner + requestId;")
        for files in (REFERENCE, prefix):
            with self.subTest(encoding=files['keys.mjs']):
                fixed, expanded = run_trusted(files)
                self.assertTrue(fixed); self.assertTrue(expanded['passed'])
                self.assertGreater(expanded['operations'], 1000)
                self.assertEqual(len(expanded['groups']), 5)

    def test_normalization_trimming_casefolding_constants_and_ill_formed_uri_encoding_fail(self):
        returns = ("return 'constant';", 'return JSON.stringify([owner.trim(), requestId.trim()]);',
            'return JSON.stringify([owner.normalize(), requestId.normalize()]);',
            'return JSON.stringify([owner.toLowerCase(), requestId.toLowerCase()]);',
            "return encodeURIComponent(owner) + ':' + encodeURIComponent(requestId);")
        for expression in returns:
            files = dict(REFERENCE); files['keys.mjs'] = files['keys.mjs'].replace('return JSON.stringify([owner, requestId]);', expression)
            with self.subTest(expression=expression): self.assertFalse(run_trusted(files)[1]['passed'])

    def test_javascript_primitive_and_unicode_identity_semantics_are_preserved(self):
        self.assertNotEqual(diagnostic.fingerprint(True), diagnostic.fingerprint(1))
        self.assertEqual(diagnostic.fingerprint(1), diagnostic.fingerprint(1.0))
        self.assertEqual(diagnostic.fingerprint(-0.0), diagnostic.fingerprint(0))
        self.assertEqual(diagnostic.units('🚀'), diagnostic.units('\ud83d\ude80'))
        self.assertNotEqual(diagnostic.units('é'), diagnostic.units('e\u0301'))
        self.assertNotEqual(diagnostic.units('\ud800'), diagnostic.units('\udfff'))

    def test_cases_are_bounded_deterministic_and_distinct_from_original_fixed_inputs(self):
        self.assertEqual(diagnostic.cases(), diagnostic.cases())
        self.assertNotEqual(diagnostic.cases(1)[-1], diagnostic.cases(2)[-1])
        self.assertLess(sum(len(pairs) for _, pairs in diagnostic.cases()), 1000)
        self.assertIn(('a%3Ab', 'c'), diagnostic.cases()[0][1])


class RepairReceiptTests(unittest.TestCase):
    def fixture(self, base):
        prior, component, _ = prior_fixtures.SavedStageTests().fixture(base)
        _, binding = lineage.load_failed_stage(base, prior, component)
        root = base / 'coder-tools/review-guided-identity.fixture'; root.mkdir()
        files = percent_repair(); opening = failed_report(); repaired = report(False)
        next(g for g in repaired['groups'] if g['name'] == 'keys')['passed'] = True
        raw_request = b'{"model":"Qwen-Coder-Tools","fixture":true}'
        raw_response = b'{"choices":[{"finish_reason":"stop"}],"usage":{"completion_tokens":431}}'
        receipt = {'completed': True, 'models_evaluated': True, 'editable_files': ['keys.mjs'],
            'observed_changed_files': ['keys.mjs'], 'denied_edits': [], 'model_calls': [
                {'request_sha256': sha(raw_request), 'response_sha256': sha(raw_response)}]}
        prerequisites = {'component': component, 'opening_binding': binding}
        artifacts = {'prerequisites.json': json.dumps(prerequisites).encode(),
            **{'edits/' + n: t.encode() for n, t in files.items()},
            'opening/host-verification.json': json.dumps(opening).encode(),
            'repaired-development/host-verification.json': json.dumps(repaired).encode(),
            'repaired-unrevealed/host-verification.json': json.dumps(repaired).encode(),
            'repair-author/state/adapter-receipt.json': json.dumps(receipt).encode(),
            'repair-author/state/request.json': raw_request, 'repair-author/state/response.json': raw_response}
        for name, data in artifacts.items():
            p = root / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
        value = {'stage': 'review-guided-identity-repair', 'experiment': 'CODER-57', 'passed': True,
            'identity_repair_passed': True, 'full_package_passed': False, 'models_evaluated': True,
            'owned_containers_cleaned': True, 'worker_connected': False, 'automatic_coding_enabled': False,
            'max_repair_generations': 1, 'max_new_review_generations': 0, 'max_later_stage_generations': 0,
            'model_sha256': runner.isolation.MODEL_SHA, 'engine': runner.isolation.ENGINE, 'runtime': runner.isolation.NODE,
            'opening_binding': binding, 'opening': opening, 'development': repaired, 'unrevealed_sequence': repaired,
            'author': {'files': {n: sha(t.encode()) for n, t in files.items()}, 'receipt': receipt},
            'files': {n: sha(data) for n, data in artifacts.items()}}
        path = root / 'manifest.json'; path.write_text(json.dumps(value))
        marker = base / 'coder-tools/coder-57-once'; marker.mkdir()
        (marker / 'attempt.json').write_text(json.dumps({'experiment': 'CODER-57', 'evidence': str(root),
                                                       'component': component, 'opening_binding': binding}))
        return path, component

    def test_replay_binds_saved_repair_and_handles_tuple_list_lineage_without_modifying_originals(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); path, component = self.fixture(base)
            before = {str(p): p.read_bytes() for p in base.rglob('*') if p.is_file()}
            with patch.object(runner.environment, 'qualified_application', return_value=component):
                files, binding = runner.load_repair(base, path)
            self.assertEqual(files, percent_repair()); self.assertTrue(binding['historical_fixed_case_pass'])
            self.assertEqual(before, {str(p): p.read_bytes() for p in base.rglob('*') if p.is_file()})

    def test_source_response_host_report_marker_and_component_tampering_are_rejected(self):
        for kind in ('source', 'response', 'host', 'marker', 'component'):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp); path, component = self.fixture(base)
                if kind == 'source': (path.parent / 'edits/keys.mjs').write_text('changed')
                elif kind == 'response': (path.parent / 'repair-author/state/response.json').write_text('{}')
                elif kind == 'host': (path.parent / 'repaired-development/host-verification.json').write_text('{}')
                elif kind == 'marker': (base / 'coder-tools/coder-57-once/attempt.json').write_text('{}')
                else: component = {'fixture_count': 5}
                with patch.object(runner.environment, 'qualified_application', return_value=component), self.assertRaises(ValueError):
                    runner.load_repair(base, path)

    def test_an_incomplete_or_unclean_historical_pass_cannot_be_audited_as_qualified(self):
        for field, changed in (('passed', False), ('owned_containers_cleaned', False), ('full_package_passed', True), ('max_repair_generations', 2)):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp); path, component = self.fixture(base)
                value = json.loads(path.read_text()); value[field] = changed; path.write_text(json.dumps(value))
                with patch.object(runner.environment, 'qualified_application', return_value=component), self.assertRaises(ValueError):
                    runner.load_repair(base, path)


class AuditRunnerTests(unittest.TestCase):
    def test_completed_diagnostic_keeps_candidate_failure_separate_and_never_starts_a_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); (base / 'coder-tools').mkdir(); (base / 'fbm-coder-19').mkdir()
            events = []
            class Controller:
                def __init__(self, base, work): pass
                def gate(self, label, files): return files
                def audit(self, label, files):
                    events.append(label)
                    return {'runtime_exit': 0, 'historical_fixed_cases': {'passed': label != 'original'},
                            'expanded': {'passed': label == 'reference'}}
                def close(self): events.append('closed')
            argv = ['audit', '--base', str(base), '--repair-receipt', str(base / 'manifest.json')]
            with contextlib.ExitStack() as stack:
                for obj, name, value in ((runner.os, 'getuid', 1001), (runner.os, 'getgid', 1001),
                        (runner.foundation, 'guard', None), (runner.reuse, 'verify_oracle', None),
                        (runner, 'load_repair', (percent_repair(), {'fixture': True}))):
                    stack.enter_context(patch.object(obj, name, return_value=value))
                stack.enter_context(patch.object(runner, 'AuditBenchmark', Controller))
                stack.enter_context(patch.object(runner.signal, 'signal')); stack.enter_context(patch('sys.argv', argv))
                stack.enter_context(patch.object(runner.benchmark, 'ready_engine', side_effect=AssertionError('Model must not start')))
                stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                runner.main()
            value = json.loads(next((base / 'coder-tools').glob('identity-audit.*/manifest.json')).read_text())
            self.assertTrue(value['completed']); self.assertFalse(value['candidate_identity_passed'])
            self.assertFalse(value['models_evaluated']); self.assertTrue(value['owned_containers_cleaned'])
            self.assertEqual(events, ['reference', 'original', 'saved-repair', 'closed'])


if __name__ == '__main__': unittest.main()
