import copy
import json
from pathlib import Path
import tempfile
import unittest

import aider_adapter as adapter
import qualify_model_tools as isolation
import qualify_sampling_comparison as reuse
import review_guided_identity as repair
from reservation_benchmark import BASELINE, REFERENCE
from source_gate import sha
from test_iterative_reservations import report, reviewing
from test_reservation_benchmark import response
import test_staged_reservations as trusted_controls


def opening_files():
    files = dict(BASELINE)
    files['keys.mjs'] = files['keys.mjs'].replace("  return owner", "  if (typeof owner !== 'string' || !owner.length || typeof requestId !== 'string' || !requestId.length) throw new TypeError('invalid identity');\n  return owner")
    return files


def failed_report():
    value = report(False)
    next(g for g in value['groups'] if g['name'] == 'keys')['error'] = 'Identity tuples collide'
    return value


class SavedStageTests(unittest.TestCase):
    def fixture(self, base, *, mutate=None):
        root = base / 'coder-tools/qualified-stages.fixture'; comparison = root / 'comparison.fixture'; comparison.mkdir(parents=True)
        component = {'fixture_count': 7, 'path': 'qualified-component', 'sha256': 'fixture-sha'}
        files = opening_files(); opening = failed_report()
        request = {'model': 'Qwen-Coder-Tools', 'max_tokens': 3072, **adapter.sampling_settings('qwen-publisher-v1')}
        raw_request = json.dumps(request).encode()
        raw_response = json.dumps({'choices': [{'finish_reason': 'stop', 'message': {'role': 'assistant', 'content': 'fixture diff'}}]}).encode()
        receipt = {'completed': True, 'models_evaluated': True, 'version': adapter.VERSION,
            'editable_files': ['keys.mjs'], 'read_only_files': ['inventory.mjs', 'reservations.mjs'],
            'denied_edits': [], 'observed_changed_files': ['keys.mjs'],
            'application': {'changed_files': ['keys.mjs'], 'malformed_responses': 0,
                            'reflection_pending': False, 'declared_edit_paths': ['keys.mjs']},
            'model_calls': [{'transport': 'private_loopback_http', 'request_sha256': sha(raw_request), 'response_sha256': sha(raw_response)}]}
        review = reviewing(files, 'needs_changes')
        review['observations'][0].update(quote="return owner + ':' + requestId;", comment='Ambiguous delimiter can collide for distinct valid owner/request pairs.')
        review['observations'][1]['comment'] = 'INVENTORY_FINDING_MUST_NOT_ENTER'
        review['observations'][2]['comment'] = 'IDEMPOTENCY_FINDING_MUST_NOT_ENTER'
        review['limitations'] = 'LIMITATIONS_MUST_NOT_ENTER'
        artifacts = {**{'edits/' + n: t.encode() for n, t in files.items()},
            'stage-identity/host-verification.json': json.dumps(opening).encode(),
            'author-identity/state/adapter-receipt.json': json.dumps(receipt).encode(),
            'author-identity/state/request.json': raw_request, 'author-identity/state/response.json': raw_response,
            'review/response.json': json.dumps(response(review)).encode()}
        saved = {'stage': 'qwen-fixed-stages-development', 'passed': False, 'models_evaluated': True,
            'owned_containers_cleaned': True, 'worker_connected': False, 'automatic_coding_enabled': False,
            'model_sha256': isolation.MODEL_SHA, 'engine': isolation.ENGINE, 'runtime': isolation.NODE,
            'sampling_profile': 'qwen-publisher-v1', 'sampling_request': adapter.sampling_settings('qwen-publisher-v1'),
            'author_attempts_started': 1, 'max_repairs': 0, 'development_seed': 604334591, 'unrevealed_seed': 818239071,
            'attempts': [{'phase': 'identity', 'path': 'keys.mjs', 'phase_passed': False, 'development': opening,
                'author': {'files': {n: sha(t.encode()) for n, t in files.items()}, 'receipt': receipt}}], 'review': review}
        if mutate: mutate(saved, artifacts)
        for name, data in artifacts.items():
            p = comparison / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
        saved['files'] = {name: sha(data) for name, data in artifacts.items()}
        raw_saved = json.dumps(saved).encode(); (comparison / 'manifest.json').write_bytes(raw_saved)
        outer = {'stage': 'staged-reservation-qualification', 'experiment': 'CODER-56',
            'passed': False, 'models_evaluated': True, 'owned_containers_cleaned': True,
            'worker_connected': False, 'automatic_coding_enabled': False, 'max_author_generations': 3,
            'max_review_generations': 1, 'max_repairs': 0, 'component': component,
            'comparison_directory': comparison.name, 'comparison': saved,
            'files': {comparison.name + '/manifest.json': sha(raw_saved)}}
        path = root / 'manifest.json'; path.write_text(json.dumps(outer))
        marker = base / 'coder-tools/coder-56-once'; marker.mkdir()
        (marker / 'attempt.json').write_text(json.dumps({'experiment': 'CODER-56', 'evidence': str(root), 'component': component}))
        return path, component, comparison

    def test_bound_failed_source_and_only_corresponding_review_area_are_released(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); path, component, comparison = self.fixture(base)
            files, binding = repair.load_failed_stage(base, path, component)
            self.assertEqual(files, opening_files())
            text = repair.repair_prompt(binding)
            self.assertIn('Identity tuples collide', text); self.assertIn('Ambiguous delimiter', text)
            for hidden in ('INVENTORY_FINDING_MUST_NOT_ENTER', 'IDEMPOTENCY_FINDING_MUST_NOT_ENTER', 'LIMITATIONS_MUST_NOT_ENTER', '604334591', '818239071', 'JSON.stringify'):
                self.assertNotIn(hidden, text)
            self.assertNotIn(REFERENCE['keys.mjs'], text)
            self.assertEqual(binding['sequences'], (604334591, 818239071))

    def test_changed_snapshot_response_host_report_and_review_are_rejected(self):
        for name in ('edits/keys.mjs', 'author-identity/state/response.json', 'stage-identity/host-verification.json', 'review/response.json'):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp); path, component, comparison = self.fixture(base)
                (comparison / name).write_text('changed')
                with self.assertRaises(ValueError): repair.load_failed_stage(base, path, component)

    def test_semantically_wrong_failure_model_review_or_scope_cannot_be_rebound_as_input(self):
        mutations = (
            lambda s, a: s.update(owned_containers_cleaned=False),
            lambda s, a: s.update(model_sha256='wrong-model'),
            lambda s, a: s.update(author_attempts_started=2),
            lambda s, a: s['attempts'][0].update(phase='inventory'),
            lambda s, a: s['attempts'][0]['development']['groups'][0].update(passed='false'),
            lambda s, a: s['attempts'][0]['author']['receipt'].update(completed=False),
            lambda s, a: s['review'].update(disposition='approve'),
            lambda s, a: a.update({'edits/inventory.mjs': b'export const wrong = 1;'}),
        )
        for mutate in mutations:
            with self.subTest(mutate=mutate), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp); path, component, _ = self.fixture(base, mutate=mutate)
                with self.assertRaises(ValueError): repair.load_failed_stage(base, path, component)

    def test_marker_comparison_path_and_component_must_match(self):
        for kind in ('marker', 'path', 'component'):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp); path, component, _ = self.fixture(base)
                if kind == 'marker': (base / 'coder-tools/coder-56-once/attempt.json').write_text('{}')
                elif kind == 'component': component = {'fixture_count': 5}
                else:
                    value = json.loads(path.read_text()); value['comparison_directory'] = '../outside'; path.write_text(json.dumps(value))
                with self.assertRaises(ValueError): repair.load_failed_stage(base, path, component)


class RepairWorkflowTests(unittest.TestCase):
    def workflow(self, *, bad=False, hidden_bad=False, actual=False):
        files = opening_files(); evidence = {}; calls = []; checks = []
        binding = {'identity_finding': {'area': 'identity', 'path': 'keys.mjs', 'quote': "return owner + ':' + requestId;", 'comment': 'Delimiter collision violates the public identity contract.'},
                   'host_failure': {'group': 'keys', 'violation': 'Identity tuples collide'}}
        def author(message, before):
            calls.append(message); selected = dict(before)
            selected['keys.mjs'] = before['keys.mjs'] + '\n' if bad else REFERENCE['keys.mjs']
            return selected, {'models_evaluated': False, 'fixture': True}
        def verify(label, selected, seed):
            checks.append(label)
            if actual: return trusted_controls.run_complete(selected, seed)
            if label == 'opening': return failed_report()
            value = report(False)
            group = next(g for g in value['groups'] if g['name'] == 'keys')
            group['passed'] = not bad and not (hidden_bad and label == 'repaired-unrevealed')
            return value
        selected = repair.workflow(author, verify, files, binding, 604334591, 818239071, evidence)
        return evidence, calls, checks, selected

    def test_trusted_node_key_reference_passes_identity_but_not_whole_package(self):
        evidence, calls, checks, selected = self.workflow(actual=True)
        self.assertTrue(evidence['identity_repair_passed']); self.assertFalse(evidence['full_package_passed'])
        self.assertEqual(len(calls), 1)
        self.assertEqual(checks, ['opening', 'repaired-development', 'repaired-unrevealed'])
        self.assertEqual(selected['inventory.mjs'], BASELINE['inventory.mjs'])
        self.assertEqual((evidence['max_repair_generations'], evidence['max_new_review_generations'], evidence['max_later_stage_generations']), (1, 0, 0))

    def test_failed_repair_stops_without_unrevealed_or_more_completions(self):
        evidence, calls, checks, _ = self.workflow(bad=True)
        self.assertFalse(evidence['identity_repair_passed']); self.assertEqual(len(calls), 1)
        self.assertEqual(checks, ['opening', 'repaired-development'])

    def test_unrevealed_failure_cannot_trigger_more_repair(self):
        evidence, calls, checks, _ = self.workflow(hidden_bad=True)
        self.assertFalse(evidence['identity_repair_passed']); self.assertEqual(len(calls), 1)
        self.assertEqual(len(checks), 3)

    def test_nonreproduced_or_invalid_opening_stops_before_author(self):
        for value in (report(True), {}, {'passed': False, 'groups': []}):
            events = []
            with self.assertRaises(ValueError):
                repair.workflow(lambda *a: events.append('author'), lambda *a: value, opening_files(),
                    {}, 604334591, 818239071, {})
            self.assertEqual(events, [])

    def test_noop_cross_scope_and_runtime_failure_cannot_qualify(self):
        for kind in ('noop', 'cross-scope', 'invalid-source', 'runtime-failure'):
            calls = []; checks = []
            def author(message, before):
                calls.append(message); files = dict(before)
                if kind != 'noop': files['keys.mjs'] = REFERENCE['keys.mjs']
                if kind == 'cross-scope': files['inventory.mjs'] += '\n'
                if kind == 'invalid-source': files['keys.mjs'] = 'process.exit(0)'
                return files, {}
            def verify(label, files, seed):
                checks.append(label)
                return failed_report() if label == 'opening' else {'passed': False, 'runtime_error': 'crashed'}
            with self.assertRaises(ValueError):
                repair.workflow(author, verify, opening_files(),
                    {'identity_finding': {'area': 'identity', 'path': 'keys.mjs'}, 'host_failure': {}},
                    604334591, 818239071, {})
            self.assertEqual(len(calls), 1)
            self.assertLessEqual(len(checks), 2)


if __name__ == '__main__': unittest.main()
