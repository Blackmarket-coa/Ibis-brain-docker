import copy
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import ci_gate as gate


class GateTests(unittest.TestCase):
    def case(self,kind='pass',reason='approved package skip'):
        def method(self):
            if kind=='skip':self.skipTest(reason)
            elif kind=='fail':self.fail('fixture failure')
            elif kind=='error':raise RuntimeError('fixture error')
        if kind=='expected':method=unittest.expectedFailure(lambda self:self.fail('fixture expected failure'))
        if kind=='unexpected':method=unittest.expectedFailure(lambda self:None)
        cls=type('Synthetic',(unittest.TestCase,),{'__module__':'test_synthetic','test_fixture':method})
        return cls('test_fixture')

    def run_case(self,kind='pass',*,approved=False,reason='approved package skip',mutate=None,metadata=None,snapshot=None):
        case=self.case(kind,reason);identifier=case.id()
        policy={'schema_version':1,'required_tests':[identifier],
            'allowed_skips':{identifier:'approved package skip'} if approved else {},
            'node_version':'v24.22.3','python_minors':['3.12','3.14']}
        if mutate:mutate(policy)
        return gate.run_suite(unittest.TestSuite([case]),policy,
            metadata or {'node_version':'v24.22.3','python_minor':'3.12','platform':'linux'},
            stream=io.StringIO(),snapshot=snapshot)

    def test_success_and_exact_approved_skip_are_distinct_and_no_skip_is_required(self):
        for kind,approved,skips in (('pass',False,0),('skip',True,1),('pass',True,0)):
            with self.subTest(kind=kind,approved=approved):
                report=self.run_case(kind,approved=approved)
                self.assertTrue(report['passed']);self.assertEqual(report['tests_run'],1);self.assertEqual(len(report['skipped']),skips)
                self.assertFalse(report['models_evaluated']);self.assertFalse(report['fedora_qualified'])

    def test_new_skip_and_changed_reason_cannot_silently_remove_coverage(self):
        self.assertFalse(self.run_case('skip')['passed'])
        report=self.run_case('skip',approved=True,reason='a different reason')
        self.assertFalse(report['passed']);self.assertIn('unexpected_skips',report['gate_errors'])

    def test_missing_baseline_and_duplicate_ids_stop_before_running_any_test(self):
        report=self.run_case(mutate=lambda p:p['required_tests'].append('test_missing.Case.test_lost'))
        self.assertFalse(report['passed']);self.assertEqual(report['tests_run'],0)
        case=self.case();policy={'schema_version':1,'required_tests':[case.id()],'allowed_skips':{},'node_version':'v24.22.3','python_minors':['3.12']}
        report=gate.run_suite(unittest.TestSuite([case,self.case()]),policy,{'node_version':'v24.22.3','python_minor':'3.12','platform':'linux'},stream=io.StringIO())
        self.assertFalse(report['passed']);self.assertEqual(report['tests_run'],0);self.assertEqual(report['duplicate_test_ids'],[case.id()])

    def test_failures_errors_expected_failures_and_unexpected_successes_fail_gate(self):
        for kind in ('fail','error','expected','unexpected'):
            with self.subTest(kind=kind):self.assertFalse(self.run_case(kind)['passed'])

    def test_runtime_profile_mismatch_cannot_pass_or_run_suite(self):
        for metadata in ({'node_version':None,'python_minor':'3.12','platform':'linux'},
                         {'node_version':'v24.22.3','python_minor':'3.13','platform':'linux'},
                         {'node_version':'v24.22.3','python_minor':'3.12','platform':'win32'},
                         {'node_version':'v24.22.3','python_minor':'3.12','platform':'linux','github_actions':True,'tested_revision':None}):
            report=self.run_case(metadata=metadata)
            self.assertFalse(report['passed']);self.assertEqual(report['tests_run'],0)

    def test_source_mutation_invalidates_an_otherwise_successful_suite(self):
        values=iter(['before','after'])
        report=self.run_case(snapshot=lambda:next(values))
        self.assertFalse(report['passed']);self.assertIn('test_or_source_changed_during_run',report['gate_errors'])

    def test_snapshot_tracks_sources_but_ignores_python_cache_and_rejects_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'a.py').write_text('one');before=gate.source_digest(root)
            (root/'__pycache__').mkdir();(root/'__pycache__/cache.pyc').write_bytes(b'cache')
            self.assertEqual(gate.source_digest(root),before)
            (root/'a.py').write_text('two');self.assertNotEqual(gate.source_digest(root),before)
            (root/'link').symlink_to(root/'a.py')
            with self.assertRaises(ValueError):gate.source_digest(root)

    def test_policy_rejects_duplicates_and_approval_outside_required_inventory(self):
        policy={'schema_version':1,'required_tests':['test_fixture.Case.test_one'],'allowed_skips':{},'node_version':'v24.22.3','python_minors':['3.12']}
        for mutation in (lambda p:p['required_tests'].append(p['required_tests'][0]),
                         lambda p:p['allowed_skips'].update({'test_other.Case.test_two':'not reviewed'}),
                         lambda p:p.update(schema_version=True)):
            value=copy.deepcopy(policy);mutation(value)
            with self.assertRaises(ValueError):gate.validate_policy(value)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'policy.json';path.write_text('{"schema_version":1,"schema_version":1}')
            with self.assertRaises(ValueError):gate.load_policy(path)

    def test_policy_rejects_fifo_symlink_and_oversize_without_consuming_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);fifo=root/'fifo';os.mkfifo(fifo)
            with self.assertRaises(ValueError):gate.load_policy(fifo)
            regular=root/'large.json';regular.write_bytes(b' '* (1024**2+1))
            with self.assertRaises(ValueError):gate.load_policy(regular)
            link=root/'link';link.symlink_to(regular)
            with self.assertRaises(OSError):gate.load_policy(link)

    def test_discovery_errors_block_run_instead_of_becoming_zero_test_success(self):
        case=self.case();policy={'schema_version':1,'required_tests':[case.id()],'allowed_skips':{},'node_version':'v24.22.3','python_minors':['3.12']}
        report=gate.run_suite(unittest.TestSuite([case]),policy,{'node_version':'v24.22.3','python_minor':'3.12','platform':'linux'},
            stream=io.StringIO(),discovery_errors=['synthetic import failure'])
        self.assertFalse(report['passed']);self.assertEqual(report['tests_run'],0)

    def test_failed_preflight_still_writes_a_readable_failure_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);output=root/'receipt.json';policy=root/'broken.json';policy.write_text('{}')
            with patch('sys.argv',['gate','--policy',str(policy),'--output',str(output)]),patch.object(gate.sys,'stdout',io.StringIO()):
                with self.assertRaises(SystemExit):gate.main()
            report=json.loads(output.read_text());self.assertFalse(report['passed']);self.assertFalse(report['fedora_qualified'])


if __name__=='__main__':unittest.main()
