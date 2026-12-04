import contextlib
import copy
import importlib.metadata
import io
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

import aider_adapter as adapter
import qualify_aider
import qualify_aider_application as application
import staged_environment as environment
from reservation_benchmark import BASELINE
from source_gate import sha
import test_staged_reservations as prior_tests

try:
    HAVE_AIDER = importlib.metadata.version('aider-chat') == adapter.VERSION
except importlib.metadata.PackageNotFoundError:
    HAVE_AIDER = False


@unittest.skipUnless(HAVE_AIDER, 'Pinned Aider package exercised separately')
class ActualScopeTests(unittest.TestCase):
    def exercise(self, kind):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'source'; root.mkdir(); state = Path(tmp) / 'state'; state.mkdir()
            for name, text in BASELINE.items(): (root / name).write_text(text)
            with patch.object(socket.socket, 'connect', side_effect=AssertionError('Unexpected network')), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                receipt = adapter.fixture(root, state, kind, editable_file='keys.mjs')
            application.verify_fixture(kind, receipt, root)
            request = json.loads((state / 'request.json').read_text())
            return receipt, request

    def test_actual_messages_separate_editable_source_from_readonly_context(self):
        receipt, request = self.exercise('scoped-positive')
        self.assertTrue(receipt['completed'])
        self.assertEqual(receipt['editable_files'], ['keys.mjs'])
        self.assertEqual(receipt['read_only_files'], ['inventory.mjs', 'reservations.mjs'])
        contents = [m.get('content', '') for m in request['messages'] if isinstance(m.get('content'), str)]
        editable = [s for s in contents if s.startswith('I have *added these files to the chat*')]
        readonly = [s for s in contents if s.startswith('Here are some READ ONLY files')]
        self.assertEqual(len(editable), 1); self.assertEqual(len(readonly), 1)
        self.assertIn('export function requestKey', editable[0])
        self.assertNotIn('export class Inventory', editable[0]); self.assertNotIn('export class Reservations', editable[0])
        self.assertIn('export class Inventory', readonly[0]); self.assertIn('export class Reservations', readonly[0])
        self.assertNotIn('export function requestKey', readonly[0])

    def test_allowed_block_before_forbidden_block_is_rejected_before_any_write(self):
        receipt, _ = self.exercise('scoped-reject')
        self.assertFalse(receipt['completed']); self.assertFalse(receipt['models_evaluated'])
        self.assertEqual(receipt['observed_changed_files'], [])
        self.assertIn('inventory.mjs', receipt['denied_edits'])
        self.assertEqual(receipt['declared_edit_paths'], ['keys.mjs', 'inventory.mjs'])
        self.assertEqual(len(receipt['model_calls']), 1)

    def replay_driver(self, kind, *, tamper=None, author=False):
        # Run the real pinned Aider API once, then replay its retained transport
        # through the host driver with Docker process/inspection mocked only.
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp); root = work / 'source'; root.mkdir()
            fixture_state = work / 'fixture-state'; fixture_state.mkdir()
            for name, text in BASELINE.items(): (root / name).write_text(text)
            with patch.object(socket.socket, 'connect', side_effect=AssertionError('Unexpected network')), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                receipt = adapter.fixture(root, fixture_state, kind, editable_file='keys.mjs')
            resulting = {name: (root / name).read_bytes() for name in BASELINE}
            packet = copy.deepcopy(receipt)
            for name, text in BASELINE.items(): (root / name).write_text(text)
            state = work / 'state'
            message = work / 'message.txt'; message.write_text('Only edit keys.mjs')
            if author:
                packet['models_evaluated'] = True
                packet['model_calls'][0]['transport'] = 'private_loopback_http'
            class Session:
                owned = ['owned-engine'] if author else []
                def create(self, *args, **kwargs):
                    for name in ('request.json', 'response.json'):
                        (state / name).write_bytes((fixture_state / name).read_bytes())
                    for name, data in resulting.items(): (root / name).write_bytes(data)
                    if tamper is not None: tamper(packet, root)
                    return 'adapter-container'
                def wait(self, process, timeout): pass
            session = Session(); session.work = work
            class Process:
                def __init__(self, args, *, stdout, stderr):
                    stdout.write((adapter.MARKER + json.dumps(packet) + '\n').encode()); stdout.flush()
                def poll(self): return 0
            def docker(*args):
                if args[0] == 'inspect':
                    return json.dumps([{'State': {'Running': False, 'OOMKilled': False, 'ExitCode': 0}}])
                if args[0] == 'stop': return ''
                raise AssertionError('Unexpected Docker action')
            with patch.object(qualify_aider.sp, 'Popen', Process), patch.object(qualify_aider.isolation, 'docker', docker):
                result = qualify_aider.run_adapter(session, 'unused', root, state, Path(adapter.__file__),
                    'probe', fixture=None if author else kind, message=message if author else None,
                    engine='owned-engine' if author else None, writable_file='keys.mjs')
            application.verify_fixture(kind, result, root)
            return result

    def test_host_driver_accepts_actual_expected_rejection_receipt(self):
        result = self.replay_driver('scoped-reject')
        self.assertFalse(result['completed'])
        self.assertEqual(result['denied_edits'], ['inventory.mjs'])
        self.assertEqual(result['observed_changed_files'], [])

    def test_host_driver_accepts_actual_selected_file_success(self):
        self.assertTrue(self.replay_driver('scoped-positive')['completed'])

    def test_host_driver_still_rejects_source_changes_forged_claims_and_author_denials(self):
        def changed_source(packet, root): (root / 'inventory.mjs').write_text('forbidden change')
        def changed_claim(packet, root): packet['observed_changed_files'] = ['inventory.mjs']
        def missing_denial(packet, root): packet['denied_edits'] = []
        def hidden_declaration(packet, root): packet['application']['declared_edit_paths'].append('outside.mjs')
        for tamper in (changed_source, changed_claim, missing_denial, hidden_declaration):
            with self.subTest(tamper=tamper.__name__), self.assertRaises(ValueError):
                self.replay_driver('scoped-reject', tamper=tamper)
        with self.assertRaisesRegex(ValueError, 'Actual Aider edit did not complete'):
            self.replay_driver('scoped-reject', author=True)

    def test_fuzzy_retargeting_cannot_reach_readonly_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'source'; root.mkdir(); state = Path(tmp) / 'state'; state.mkdir()
            for name, text in BASELINE.items(): (root / name).write_text(text)
            source = BASELINE['inventory.mjs']
            reply = f'keys.mjs\n```javascript\n<<<<<<< SEARCH\n{source.rstrip()}\n=======\n{source.rstrip()}\n// forbidden retarget\n>>>>>>> REPLACE\n```'
            with patch.object(socket.socket, 'connect', side_effect=AssertionError('Unexpected network')), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                receipt = adapter.edit(root, state, 'Only edit keys.mjs', reply, editable_file='keys.mjs')
            self.assertFalse(receipt['completed'])
            self.assertEqual(receipt['observed_changed_files'], [])
            for name, text in BASELINE.items(): self.assertEqual((root / name).read_text(), text)


class ScopedDriverTests(unittest.TestCase):
    def test_cli_scope_and_kernel_mount_scope_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp); root = work / 'source'; root.mkdir()
            for name, text in BASELINE.items(): (root / name).write_text(text)
            captured = {}
            class Session:
                owned = []
                def create(self, *args, **kwargs):
                    captured.update(kwargs); captured['command'] = args[3]; raise ValueError('captured')
            session = Session(); session.work = work
            with self.assertRaisesRegex(ValueError, 'captured'):
                qualify_aider.run_adapter(session, 'unused', root, work / 'state', Path(adapter.__file__),
                    'probe', fixture='scoped-positive', writable_file='keys.mjs')
            command = captured['command']
            self.assertEqual(command[command.index('--editable-file') + 1], 'keys.mjs')
            self.assertEqual({p for p, (_, rw) in captured['mounts'].items() if rw}, {'/state', '/work/keys.mjs'})

    def test_scoped_receipt_requires_seven_cases_and_kernel_proof(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); path = prior_tests.ScopeAndBindingTests().component(base)
            root = path.parent; value = json.loads(path.read_text())
            value['stage'] = 'aider-scoped-application-receipt-offline'
            for kind in ('scoped-positive', 'scoped-reject'):
                source = root / kind / 'source'; source.mkdir(parents=True)
                for name, text in application.expected_files(kind).items(): (source / name).write_text(text)
                state = root / kind / 'state'; state.mkdir()
                for name in ('request.json', 'response.json', 'adapter-receipt.json'): (state / name).write_text('{}')
                receipt = {'fixture': kind, 'fixture_passed': True, 'completed': kind == 'scoped-positive',
                    'models_evaluated': False, 'editable_files': ['keys.mjs'],
                    'read_only_files': ['inventory.mjs', 'reservations.mjs'],
                    'observed_changed_files': ['keys.mjs'] if kind == 'scoped-positive' else [],
                    'denied_edits': [] if kind == 'scoped-positive' else ['inventory.mjs'],
                    'model_calls': [{'transport': 'synthetic_fixture', 'request_sha256': sha(b'{}'), 'response_sha256': sha(b'{}')}]}
                value['fixtures'].append({'host': {'fixture': kind, 'host_files_verified': True, 'models_evaluated': False}, 'receipt': receipt})
            kernel = root / 'kernel-probe'; kernel.mkdir()
            proof = {'selected_write_succeeded': True, 'other_write_rejected': True, 'code': 'EROFS',
                     'models_evaluated': False, 'all_source_unchanged': True}
            value['kernel_probe'] = proof; (kernel / 'receipt.json').write_text(json.dumps(proof))
            for p in root.rglob('*'):
                if p.is_file() and p != path: value['files'][str(p.relative_to(root))] = sha(p.read_bytes())
            path.write_text(json.dumps(value))
            self.assertEqual(environment.qualified_application(base, path)['fixture_count'], 7)
            value['kernel_probe']['other_write_rejected'] = False; path.write_text(json.dumps(value))
            with self.assertRaises(ValueError): environment.qualified_application(base, path)


if __name__ == '__main__': unittest.main()
