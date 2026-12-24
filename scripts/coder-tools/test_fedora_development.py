"""Exercise the production adapter's identity/receipt boundary without inference."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

from development_agent.fedora import FedoraWaveRunner, seal
from development_agent.scheduler import digest


class FakeSystemd:
    def __init__(self):
        self.properties = None
        self.launches = 0
        self.stops = 0

    def __call__(self, args):
        if args[:3] == ['sudo', '-n', 'systemd-run']:
            self.launches += 1
            self.properties = dict(x[11:].split('=', 1) for x in args if x.startswith('--property='))
            # --property= is eleven characters
            self.properties.update(LoadState='loaded', ActiveState='active', SubState='running',
                                   MainPID='123', InvocationID='a'*32, Result='success',
                                   ExecMainStatus='0', ExecStart='argv[]=' + ' '.join(args[-8:]) + ' ;')
            return ''
        if args[:4] == ['sudo', '-n', 'systemctl', 'stop']:
            self.stops += 1
            self.properties = None
            return ''
        if args[:2] == ['systemctl', 'show']:
            return '\n'.join(k+'='+v for k, v in (self.properties or {'LoadState':'not-found'}).items())
        raise AssertionError(args)


class StagedRunner(FedoraWaveRunner):
    # The constructor enforces actual Fedora paths, full model hashes and
    # non-root identity; this fixture substitutes only those environment checks.
    def __init__(self, root, systemd):
        self.base = root
        self.root = root / 'model-lab-development-fixture'
        self.root.mkdir(exist_ok=True)
        self.jobs = self.root / 'jobs'
        self.control = self.root / 'controller'
        for directory in (self.jobs, self.control):
            directory.mkdir(exist_ok=True)
        self.user = 'lab'
        self.engine = root / 'engine'
        self.model = root / 'model'
        self.run = systemd
        self.prompt = lambda r, t, b: ('prompt '+t).encode()
        self.grade = self.fixture_grade
        self.grade_calls = 0
        self.denied = False

    def guard(self, initial=False):
        if self.denied:
            raise RuntimeError('guard tripped')

    def fixture_grade(self, request, wave, responses):
        self.grade_calls += 1
        return {t: {'response': r['response'], 'response_sha': digest(r['response']),
                    'receipt': {k: r['complete'] for k in ('tests_passed', 'review_passed', 'integration_passed')}}
                for t, r in responses.items()}


class FedoraDevelopmentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in ('fbm-coder-19', 'owner-task-dispatch'):
            (self.root / name).mkdir()
            (self.root / name / 'PAUSED').touch()
        (self.root / 'fbm-coder-19/worker.lock').touch()
        self.sd = FakeSystemd()
        self.runner = self.new_runner()
        self.wave = {'id': 1, 'claimed': True, 'tasks': ['first', 'second'],
                     'bindings': {'first': {'attempt': 1, 'lease': 'a'*64},
                                  'second': {'attempt': 1, 'lease': 'b'*64}}}
        self.request = 'owner-development'

    def new_runner(self):
        return StagedRunner(self.root, self.sd)

    def launch(self):
        self.runner.launch(self.request, self.wave)
        _, job, control, unit = self.runner._identity(self.request, self.wave)
        return job, control

    def finish(self, job, *, incomplete=False):
        agents = []
        for i, task in enumerate(self.wave['tasks'], 1):
            case = 'AB'[i-1]
            agent = 'agent-'+str(i)
            d = job / 'run' / agent / '01-independent-review'
            d.mkdir(parents=True)
            prompt = ('prompt '+task).encode()
            req = json.dumps({'messages': [{'role':'user','content':prompt.decode()}],
                              'max_tokens':4096,'cache_prompt':False}).encode()
            complete = not (incomplete and i == 2)
            response = json.dumps({'choices':[{'message':{'content':task}}]}).encode()
            seal(d.parent / '01-independent-review.request.json', req)
            seal(d / ('response.json' if complete else 'partial-response.json'), response)
            agents.append({'case':case,'agent':agent,'assignment_sha256':digest(prompt),
                           'request_sha256':digest(req),'response_sha256':digest(response),
                           'complete_submission':complete,'finish_reason':'stop' if complete else 'length',
                           'quality_graded':False})
        seal(job / 'receipt.json', {'stage':'MODEL-LAB-07D-G-I-J-TDD-WAVE', 'completed':True,
             'error':None,'production_modified':False,'model_promoted':False,'agents':agents})
        self.sd.properties.update(MainPID='0', SubState='exited')

    def test_reconnect_and_closure_replay(self):
        job, control = self.launch()
        self.assertIsNone(self.new_runner().poll(self.request, self.wave))
        self.finish(job)
        restarted = self.new_runner()
        records = restarted.poll(self.request, self.wave)
        self.assertEqual(set(records), {'first','second'})
        self.assertEqual(self.new_runner().poll(self.request, self.wave), records)
        self.assertTrue((control / 'closed.json').is_file())
        self.assertEqual(self.sd.launches, 1)
        self.assertEqual(self.sd.stops, 1)

    def test_duplicate_launch_and_missing_delivery(self):
        self.launch()
        with self.assertRaisesRegex(RuntimeError, 'already recorded'):
            self.new_runner().launch(self.request, self.wave)
        self.sd.properties = None
        with self.assertRaisesRegex(RuntimeError, 'operator reconciliation'):
            self.new_runner().poll(self.request, self.wave)
        self.assertEqual(self.sd.launches, 1)

    def test_wrong_unit_properties_or_invocation_rejected(self):
        self.launch()
        self.assertIsNone(self.runner.poll(self.request, self.wave))
        self.sd.properties['PrivateNetwork'] = 'no'
        with self.assertRaisesRegex(RuntimeError, 'isolation'):
            self.runner.poll(self.request, self.wave)
        self.sd.properties['PrivateNetwork'] = 'yes'
        self.sd.properties['InvocationID'] = 'c'*32
        with self.assertRaisesRegex(RuntimeError, 'invocation changed'):
            self.runner.poll(self.request, self.wave)
        self.assertEqual(self.sd.stops, 0)

    def test_tampered_response_rejected_before_grader(self):
        job, _ = self.launch()
        self.finish(job)
        path = job/'run/agent-1/01-independent-review/response.json'
        path.write_text('{}')
        with self.assertRaisesRegex(RuntimeError, 'response hash'):
            self.runner.poll(self.request, self.wave)
        self.assertEqual(self.runner.grade_calls, 0)

    def test_incomplete_generation_cannot_be_credited(self):
        job, _ = self.launch()
        self.finish(job, incomplete=True)
        def dishonest(*args):
            records = self.runner.fixture_grade(*args)
            records['second']['receipt']['tests_passed'] = True
            return records
        self.runner.grade = dishonest
        with self.assertRaisesRegex(RuntimeError, 'incomplete generation credited'):
            self.runner.poll(self.request, self.wave)
        self.assertFalse(self.new_runner().poll(self.request, self.wave)['second']['receipt']['tests_passed'])

    def test_cancel_and_global_guard(self):
        _, control = self.launch()
        self.runner.denied = True
        with self.assertRaisesRegex(RuntimeError, 'guard tripped'):
            self.runner.poll(self.request, self.wave)
        self.assertTrue((control / 'cancelled.json').is_file())
        self.new_runner().cancel(self.request, self.wave)
        self.assertEqual(self.sd.stops, 1)
        with self.assertRaisesRegex(RuntimeError, 'wave cancelled'):
            self.new_runner().poll(self.request, self.wave)


if __name__ == '__main__':
    unittest.main()
