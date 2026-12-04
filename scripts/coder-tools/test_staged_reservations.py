import contextlib
import copy
import errno
import importlib.metadata
import io
import json
from pathlib import Path
import socket
import subprocess as sp
import tempfile
import unittest
from unittest.mock import patch

import aider_adapter as adapter
import qualify_aider
import qualify_aider_application as application
import staged_environment as environment
import staged_reservations as workflow
from reservation_benchmark import BASELINE, REFERENCE
from test_iterative_reservations import report, reviewing
from test_reservation_benchmark import response
from reservation_verifier import Protocol, Verifier
from source_gate import sha


def run_complete(files, seed):
    # Trusted baseline/reference fixtures only; generated code still runs in Docker.
    with tempfile.TemporaryDirectory() as tmp:
        for name, text in files.items(): (Path(tmp) / name).write_text(text)
        worker = Path(__file__).parent / 'reservation-benchmark/worker.mjs'
        process = sp.Popen(['node', '--experimental-vm-modules', str(worker), tmp],
            stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.PIPE, bufsize=0)
        try:
            result = Verifier(Protocol(process), seed).run()
            process.stdin.close(); process.stdin = None
            process.wait(timeout=5)
            result['runtime_exit'] = process.returncode
            return result
        finally:
            if process.poll() is None: process.kill()
            process.communicate(timeout=5)


class StagedWorkflowTests(unittest.TestCase):
    def run_workflow(self, *, fail_phase=None, fail_unrevealed=False, regress=False, actual=False):
        evidence = {}; authors = []; verifications = []; reviews = []; snapshots = []
        def author(phase, message, current):
            authors.append((phase['name'], message))
            files = dict(current)
            files[phase['path']] = REFERENCE[phase['path']] if phase['name'] != fail_phase else current[phase['path']] + '\n'
            return files, {'fixture': True, 'models_evaluated': False}
        def verify(label, files, seed):
            verifications.append((label, seed))
            if actual: return run_complete(files, seed)
            output = report(True)
            if fail_phase and label == 'stage-' + fail_phase:
                name = workflow.PHASES[0]['required'][0] if regress else workflow.PHASES[[p['name'] for p in workflow.PHASES].index(fail_phase)]['required'][-1]
                output['passed'] = False
                next(g for g in output['groups'] if g['name'] == name)['passed'] = False
            if fail_unrevealed and label == 'unrevealed': output = report(False)
            return output
        def review(files):
            reviews.append(copy.deepcopy(files))
            return response(reviewing(files, 'approve'))
        final = workflow.workflow(author, verify, review, BASELINE, 12345, 67890, evidence,
                                  lambda: snapshots.append(copy.deepcopy(evidence)))
        return evidence, authors, verifications, reviews, snapshots, final

    def test_actual_node_stage_reference_passes_cumulative_groups_and_unrevealed(self):
        result, authors, checks, reviews, snapshots, final = self.run_workflow(actual=True)
        self.assertTrue(result['passed'])
        self.assertEqual([a[0] for a in authors], ['identity', 'inventory', 'reservations'])
        self.assertEqual([c[0] for c in checks], ['stage-identity', 'stage-inventory', 'stage-reservations', 'unrevealed'])
        self.assertEqual(final, REFERENCE)
        self.assertEqual(len(reviews), 1)
        self.assertEqual(result['max_author_generations'], 3)
        self.assertEqual(result['max_repairs'], 0)
        self.assertTrue(snapshots)

    def test_failed_phase_stops_later_authors_without_repair_even_if_review_approves(self):
        for name, count in (('identity', 1), ('inventory', 2), ('reservations', 3)):
            result, authors, checks, reviews, _, _ = self.run_workflow(fail_phase=name)
            self.assertFalse(result['passed'])
            self.assertEqual(len(authors), count)
            self.assertNotIn('unrevealed', [c[0] for c in checks])
            self.assertEqual(len(reviews), 1)

    def test_regression_of_an_earlier_group_blocks_next_stage(self):
        result, authors, _, _, _, _ = self.run_workflow(fail_phase='inventory', regress=True)
        self.assertFalse(result['passed'])
        self.assertEqual(len(authors), 2)

    def test_unrevealed_failure_cannot_trigger_repairs_or_be_overridden(self):
        result, authors, _, reviews, _, _ = self.run_workflow(fail_unrevealed=True)
        self.assertFalse(result['passed'])
        self.assertEqual(len(authors), 3)
        self.assertEqual(len(reviews), 1)

    def test_out_of_scope_or_unchanged_edit_stops_before_verification(self):
        for unchanged in (True, False):
            events = []
            def author(phase, text, before):
                selected = dict(before)
                if not unchanged:
                    selected['keys.mjs'] += '\n'; selected['inventory.mjs'] += '\n'
                return selected, {}
            with self.assertRaises(ValueError):
                workflow.workflow(author, lambda *a: events.append('verify'), lambda *a: events.append('review'),
                                  BASELINE, 12345, 67890, {})
            self.assertEqual(events, [])

    def test_phase_results_require_complete_consistent_typed_host_evidence(self):
        good = report(True)
        self.assertTrue(workflow.phase_passed(good, workflow.PHASES[0]))
        for key, value in (('runtime_exit', True), ('assertions', 0), ('groups', []), ('passed', False)):
            bad = copy.deepcopy(good); bad[key] = value
            with self.assertRaises(ValueError): workflow.phase_passed(bad, workflow.PHASES[0])
        bad = report(False); next(g for g in bad['groups'] if g['name'] == 'keys')['passed'] = True
        self.assertTrue(workflow.phase_passed(bad, workflow.PHASES[0]))
        self.assertFalse(workflow.phase_passed(bad, workflow.PHASES[1]))

    def test_prompts_do_not_contain_hidden_sequences_or_reference_source(self):
        result, authors, _, reviews, _, _ = self.run_workflow()
        for phase, text in authors:
            self.assertNotIn('12345', text); self.assertNotIn('67890', text)
            self.assertNotIn(REFERENCE['keys.mjs'], text)
            self.assertIn('Edit ONLY', text)
            self.assertNotIn('development_failures', text)
        from qualify_reservation_benchmark import review_messages
        text = json.dumps(review_messages(reviews[0]))
        self.assertNotIn('Current stage:', text)
        self.assertNotIn('12345', text); self.assertNotIn('67890', text)


class ScopeAndBindingTests(unittest.TestCase):
    def test_only_selected_file_is_writable_and_unknown_paths_reject_before_container_creation(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp); root = work / 'source'; root.mkdir()
            for name, text in BASELINE.items(): (root / name).write_text(text)
            class Session:
                owned = []
                def create(self, *args, **kwargs):
                    captured.update(kwargs); raise ValueError('captured')
            session = Session(); session.work = work; captured = {}
            with self.assertRaisesRegex(ValueError, 'captured'):
                qualify_aider.run_adapter(session, 'unused', root, work / 'state', Path(adapter.__file__),
                                          'probe', fixture='positive', writable_file='keys.mjs')
            self.assertEqual({p for p, (_, rw) in captured['mounts'].items() if rw}, {'/state', '/work/keys.mjs'})
            self.assertFalse(captured['mounts']['/work/inventory.mjs'][1])
            with self.assertRaisesRegex(ValueError, 'exact approved filename'):
                qualify_aider.run_adapter(session, 'unused', root, work / 'another', Path(adapter.__file__),
                                          'bad', fixture='positive', writable_file='../keys.mjs')

    def component(self, base):
        root = base / 'coder-tools/component'; root.mkdir(parents=True)
        raw_adapter = Path(adapter.__file__).read_bytes(); (root / 'aider_adapter.py').write_bytes(raw_adapter)
        entries = []; files = {'aider_adapter.py': sha(raw_adapter)}
        for kind in application.FIXTURES:
            directory = root / kind; source = directory / 'source'; source.mkdir(parents=True)
            for name, text in application.expected_files(kind).items(): (source / name).write_text(text)
            state = directory / 'state'; state.mkdir()
            for name in ('request.json', 'response.json', 'adapter-receipt.json'): (state / name).write_text('{}')
            receipt = {'fixture': kind, 'fixture_passed': True, 'completed': kind in ('positive', 'multi'),
                'models_evaluated': False, 'model_calls': [{'transport': 'synthetic_fixture',
                'request_sha256': sha(b'{}'), 'response_sha256': sha(b'{}')}],
                'denied_edits': ['outside.mjs'] if kind == 'outside' else ['shell_block'] if kind == 'shell' else []}
            if kind == 'partial': receipt['application'] = {'malformed_responses': 1, 'reflection_pending': True, 'changed_files': ['keys.mjs']}
            entries.append({'host': {'fixture': kind, 'host_files_verified': True, 'models_evaluated': False}, 'receipt': receipt})
        for p in root.rglob('*'):
            if p.is_file(): files[str(p.relative_to(root))] = sha(p.read_bytes())
        value = {'stage': 'aider-application-receipt-offline', 'passed': True, 'models_evaluated': False,
            'owned_containers_cleaned': True, 'worker_connected': False, 'automatic_coding_enabled': False,
            'image': environment.reuse.IMAGE, 'adapter_sha256': sha(raw_adapter), 'fixtures': entries, 'files': files}
        path = root / 'manifest.json'; path.write_text(json.dumps(value)); return path

    def test_reused_component_must_bind_exact_adapter_artifacts_and_all_fixtures(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); path = self.component(base)
            self.assertEqual(environment.qualified_application(base, path)['fixture_count'], 5)
            selected = path.parent / 'partial/source/inventory.mjs'; selected.write_text('tampered')
            with self.assertRaises(ValueError): environment.qualified_application(base, path)
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); path = self.component(base)
            value = json.loads(path.read_text()); value['adapter_sha256'] = 'changed'; path.write_text(json.dumps(value))
            with self.assertRaises(ValueError): environment.qualified_application(base, path)


try:
    HAVE_AIDER = importlib.metadata.version('aider-chat') == adapter.VERSION
except importlib.metadata.PackageNotFoundError:
    HAVE_AIDER = False


@unittest.skipUnless(HAVE_AIDER, 'Pinned Aider package exercised separately')
class ActualWriteDenialTests(unittest.TestCase):
    def test_real_aider_preserves_readonly_write_error_and_unchanged_source(self):
        from aider.io import InputOutput
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'source'; root.mkdir(); state = Path(tmp) / 'state'; state.mkdir()
            for name, text in BASELINE.items(): (root / name).write_text(text)
            original = BASELINE['keys.mjs']; changed = original.replace("return owner + ':' + requestId;", 'return JSON.stringify([owner, requestId]);')
            block = f'keys.mjs\n```javascript\n<<<<<<< SEARCH\n{original.rstrip()}\n=======\n{changed.rstrip()}\n>>>>>>> REPLACE\n```'
            write = InputOutput.write_text
            def denied(self, filename, *args, **kwargs):
                if Path(filename).name == 'keys.mjs': raise OSError(errno.EROFS, 'Read-only file system', str(filename))
                return write(self, filename, *args, **kwargs)
            out, err = io.StringIO(), io.StringIO()
            with patch.object(InputOutput, 'write_text', denied), patch.object(socket.socket, 'connect', side_effect=AssertionError('Unexpected network')), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                receipt = adapter.edit(root, state, 'Apply the approved fixture edit.', block)
            self.assertFalse(receipt['completed']); self.assertFalse(receipt['models_evaluated'])
            self.assertEqual(receipt['application']['changed_files'], [])
            self.assertIn('read-only', (out.getvalue() + err.getvalue()).lower())
            for name, text in BASELINE.items(): self.assertEqual((root / name).read_text(), text)


if __name__ == '__main__': unittest.main()
