"""Permanent owner queue/controller regression tests; no models or networks."""
import copy
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    from followups import create_followup, control_followup
finally:
    sys.path.pop(0)
from development_agent.owner import OwnerDevelopment
from development_agent.scheduler import digest
from development_agent.supervisor import advance


class Runner:
    def __init__(self):
        self.launches = []
        self.results = {}
        self.paused = False
        self.fail_launch = False
        self.cancellations = []

    def guard(self):
        if self.paused:
            raise RuntimeError('global pause')

    def launch(self, request, wave):
        self.launches.append((request, wave['id']))
        if self.fail_launch:
            raise RuntimeError('uncertain launch')

    def cancel(self, request, wave):
        self.cancellations.append((request, wave['id']))

    def poll(self, request, wave):
        return self.results.get((request, wave['id']))


class DevelopmentAgentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db = self.root / 'owner.sqlite'
        self.policy = self.root / 'policy.json'
        self.plans = self.root / 'plans'
        self.plans.mkdir()
        self.request = 'development-case'
        with sqlite3.connect(self.db) as conn:
            conn.execute('CREATE TABLE tasks(id TEXT PRIMARY KEY,request TEXT UNIQUE,instruction TEXT,acceptance TEXT,source TEXT,digest TEXT,status TEXT)')
            conn.execute('INSERT INTO tasks VALUES(?,?,?,?,?,?,?)', ('parent', 'approved-parent', 'parent', 'parent', 'fixture-source', 'f'*64, 'completed'))
        self.policy.write_text(json.dumps({'parent': {'source':'fixture-source','digest':'f'*64}}))
        create_followup(self.db, self.policy, request=self.request, parent_request='approved-parent', instruction='Repair two independent files', acceptance='Independent verified tests; no deployment')
        self.tasks = [{'id': c, 'requires': [], 'writes': [f'src/{c}.py'], 'base': digest(c.encode())} for c in 'AB']
        self.runner = Runner()
        self.o = self.owner()

    def owner(self):
        return OwnerDevelopment(self.db, self.policy, self.plans)

    def register(self):
        with self.o._transaction() as db:
            _, identity, policy = self.o._owner(db, self.request)
        approval = self.o.approval(identity, policy, self.tasks, 2)
        self.assertTrue(self.o.register(self.request, self.tasks, 2, approval))
        self.assertFalse(self.owner().register(self.request, self.tasks, 2, approval))

    def control(self, action, tag):
        control_followup(self.db, self.policy, request_name=self.request, control_id=tag, action=action)

    def active(self):
        c = self.owner().claim_next(self.request)
        self.assertFalse(c['new_claim'])
        return c['wave']

    def result(self, wave, good):
        records = {}
        for task in self.tasks:
            n = task['id']
            if n not in wave['tasks']:
                continue
            yes = n in good
            artifact = f'candidate-{n}'.encode()
            response = f'fixture-response-{n}-{wave["id"]}'.encode()
            records[n] = {'receipt': {'task_id': n, 'base': task['base'], **wave['bindings'][n], 'artifact_sha': digest(artifact), 'changed_paths': task['writes'], 'tests_passed': yes, 'review_passed': yes, 'integration_passed': yes}, 'response': response, 'artifact': artifact, 'response_sha': digest(response), 'origin': 'trusted fixture only', 'checks': {'format': True, 'write_scope': True, 'receipt_binding': True, 'dependency': True, 'behavior': yes}}
        return records

    def tick(self):
        return advance(self.owner(), self.request, self.runner)

    def test_parallel_retry_and_single_review(self):
        self.register()
        self.assertEqual(self.tick()['state'], 'launched')
        w = self.active()
        self.assertEqual(w['tasks'], ['A', 'B'])
        self.assertEqual(self.tick()['state'], 'pending')
        self.runner.results[(self.request, w['id'])] = self.result(w, {'A'})
        self.assertEqual(self.tick()['retry'], ['B'])
        self.assertEqual(self.tick()['state'], 'launched')
        w = self.active()
        self.assertEqual(w['tasks'], ['B'])
        self.assertEqual(w['bindings']['B']['attempt'], 2)
        self.runner.results[(self.request, w['id'])] = self.result(w, {'B'})
        self.assertEqual(self.tick()['state'], 'awaiting_review')
        self.assertEqual(self.tick()['state'], 'awaiting_review')
        self.assertEqual(len(self.runner.launches), 2)
        self.assertEqual(self.owner().review_artifact(self.request, 'src/A.py'), b'candidate-A')
        with sqlite3.connect(self.db) as conn:
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM owner_development_reviews').fetchone()[0], 1)
        self.assertFalse(self.owner().reconcile_review(self.request)['deployment_authorized'])

    def test_pause_and_cancel(self):
        self.register()
        self.control('pause', 'pause-first')
        self.assertEqual(self.tick()['state'], 'paused')
        self.assertEqual(self.runner.launches, [])
        self.control('resume', 'resume-first')
        self.tick()
        w = self.active()
        self.runner.results[(self.request, w['id'])] = self.result(w, {'A', 'B'})
        self.control('pause', 'pause-second')
        self.assertEqual(self.tick()['state'], 'paused')
        self.control('resume', 'resume-second')
        self.control('cancel', 'cancel-second')
        self.assertEqual(self.tick()['state'], 'cancelled')
        self.assertEqual(self.runner.cancellations, [(self.request, w['id'])])
        with self.assertRaises(ValueError):
            self.owner().settle(self.request, w['id'], self.result(w, {'A','B'}))

    def test_pause_after_claim_blocks_launch(self):
        self.register()
        claim = self.owner().claim_next(self.request)
        self.assertTrue(claim['new_claim'])
        self.control('pause', 'paused-after-claim')
        with self.assertRaises(ValueError):
            self.owner().launch_claim(self.request, claim['wave'], lambda: self.runner.launch(self.request, claim['wave']))
        self.assertEqual(self.runner.launches, [])
        self.control('resume', 'resumed-after-claim')
        self.assertEqual(self.tick()['state'], 'pending')
        self.assertEqual(self.runner.launches, [])

    def test_global_pause_before_claim(self):
        self.register()
        self.runner.paused = True
        with self.assertRaises(RuntimeError): self.tick()
        self.assertEqual(self.runner.launches, [])
        self.assertEqual(self.owner().view(self.request)['tasks']['A']['state'], 'pending')

    def test_unknown_launch_not_replayed(self):
        self.register()
        self.runner.fail_launch = True
        with self.assertRaises(RuntimeError): self.tick()
        self.runner.fail_launch = False
        self.assertEqual(self.tick()['state'], 'pending')
        wave = self.active()
        with self.assertRaises(ValueError):
            self.owner().launch_claim(self.request, wave, lambda: self.runner.launch(self.request, wave))
        self.assertEqual(len(self.runner.launches), 1)

    def test_bad_receipt_and_policy_drift(self):
        self.register(); self.tick(); w = self.active()
        good = self.result(w, {'A', 'B'})
        for kind in ('lease', 'bytes', 'path', 'grade'):
            bad = copy.deepcopy(good)
            if kind == 'lease': bad['A']['receipt']['lease'] = '0'*64
            if kind == 'bytes': bad['A']['artifact'] += b'changed'
            if kind == 'path': bad['A']['receipt']['changed_paths'] = ['src/unapproved.py']
            if kind == 'grade': bad['A']['checks']['behavior'] = False
            self.runner.results[(self.request, w['id'])] = bad
            with self.assertRaises(ValueError): self.tick()
        self.runner.results[(self.request, w['id'])] = good
        self.policy.write_bytes(self.policy.read_bytes()+b'\n')
        with self.assertRaises(ValueError): self.tick()
        self.assertEqual(len(self.runner.launches), 1)

    def test_unapproved_and_overlap(self):
        with self.assertRaises(ValueError): self.tick()
        with self.o._transaction() as db:
            _, identity, policy = self.o._owner(db, self.request)
        bad = copy.deepcopy(self.tasks); bad[1]['writes'] = bad[0]['writes']
        with self.assertRaises(ValueError): self.o.approval(identity, policy, bad, 2)
        self.assertEqual(self.runner.launches, [])

    def test_exhausted_task_blocks_review(self):
        self.register(); self.tick(); w = self.active()
        self.runner.results[(self.request, w['id'])] = self.result(w, {'A'})
        self.tick(); self.tick(); w = self.active()
        self.runner.results[(self.request, w['id'])] = self.result(w, set())
        self.tick()
        self.assertEqual(self.tick()['state'], 'blocked')
        with self.assertRaises(ValueError): self.owner().review_artifact(self.request, 'src/A.py')
        self.assertEqual(len(self.runner.launches), 2)


if __name__ == '__main__': unittest.main()
