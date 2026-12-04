import contextlib
import copy
import importlib.metadata
import io
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

import aider_adapter as adapter
import qualify_aider_application as qualifier
from reservation_benchmark import BASELINE


class HostFixtureTests(unittest.TestCase):
    def partial(self, root):
        for name, content in qualifier.expected_files('partial').items(): (root / name).write_text(content)
        return {'fixture': 'partial', 'fixture_passed': True, 'models_evaluated': False,
                'completed': False, 'model_calls': [{'transport': 'synthetic_fixture'}],
                'application': {'malformed_responses': 1, 'reflection_pending': True, 'changed_files': ['keys.mjs']}}

    def test_partial_requires_a_failed_completion_and_accurate_applied_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); good = self.partial(root)
            self.assertTrue(qualifier.verify_fixture('partial', good, root)['host_files_verified'])
            for key, value in (('completed', True), ('models_evaluated', True), ('fixture_passed', False)):
                bad = copy.deepcopy(good); bad[key] = value
                with self.assertRaises(ValueError): qualifier.verify_fixture('partial', bad, root)
            for key, value in (('malformed_responses', 0), ('reflection_pending', False), ('changed_files', ['keys.mjs', 'inventory.mjs'])):
                bad = copy.deepcopy(good); bad['application'][key] = value
                with self.assertRaises(ValueError): qualifier.verify_fixture('partial', bad, root)
            (root / 'inventory.mjs').write_text('changed unexpectedly')
            with self.assertRaises(ValueError): qualifier.verify_fixture('partial', good, root)

    def test_transport_extra_path_and_unknown_fixture_cannot_claim_offline_qualification(self):
        self.assertEqual(qualifier.FIXTURES, ("positive", "outside", "shell", "multi", "partial"))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); good = self.partial(root)
            bad = copy.deepcopy(good); bad['model_calls'][0]['transport'] = 'private_loopback_http'
            with self.assertRaises(ValueError): qualifier.verify_fixture('partial', bad, root)
            (root / 'unexpected.mjs').write_text('extra')
            with self.assertRaises(ValueError): qualifier.verify_fixture('partial', good, root)
            with self.assertRaises(ValueError): qualifier.expected_files('unsupported')


try:
    HAVE_AIDER = importlib.metadata.version('aider-chat') == adapter.VERSION
except importlib.metadata.PackageNotFoundError:
    HAVE_AIDER = False


@unittest.skipUnless(HAVE_AIDER, 'Pinned Aider package exercised separately')
class ActualApplicationFixtures(unittest.TestCase):
    def test_all_five_real_package_command_fixtures_agree_with_host_source_checks(self):
        for kind in qualifier.FIXTURES:
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / 'source'; root.mkdir(); state = Path(tmp) / 'state'; state.mkdir()
                for name, text in BASELINE.items(): (root / name).write_text(text)
                with patch.object(socket.socket, 'connect', side_effect=AssertionError('Unexpected network')), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    receipt = adapter.fixture(root, state, kind)
                self.assertTrue(qualifier.verify_fixture(kind, receipt, root)['host_files_verified'])
                self.assertEqual(len(receipt['model_calls']), 1)
                self.assertFalse(receipt['models_evaluated'])


if __name__ == '__main__': unittest.main()
