"""Staged durable controller. Callers must independently authenticate grading receipts.
Only a trusted host supervisor may claim a wave or submit its grades.
No execution, deployment, or inference is performed here.
"""
import contextlib
import hashlib
import json
import secrets
import sqlite3

from .contracts import (ready_wave, settle_wave, validate_graph, receipt_matches,
                        eligible_results, retry_directive, classify_attempt,
                        feedback_messages)


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Scheduler:
    def __init__(self, path, tasks, capacity, after_failed=None):
        self.path = str(path)
        if not validate_graph(tasks) or type(capacity) is not int or capacity not in (1, 2):
            raise ValueError('invalid plan')
        by = {t['id']: t for t in tasks}
        after_failed = {} if after_failed is None else after_failed
        if type(after_failed) is not dict:
            raise ValueError('invalid fallback')
        for target, source in after_failed.items():
            if (target not in by or source not in by or target == source
                or source in after_failed or target in by[source]['requires']
                or by[target]['requires'] != by[source]['requires']
                or by[target]['writes'] != by[source]['writes']
                or by[target]['base'] != by[source]['base']):
                raise ValueError('invalid fallback')
        self.config = encode({'tasks': tasks, 'capacity': capacity, 'after_failed': after_failed})
        self.tasks = json.loads(self.config)['tasks']
        self.capacity = capacity
        self.fallback = json.loads(self.config)['after_failed']
        self.by = {t['id']: t for t in self.tasks}
        with self.transaction() as db:
            db.execute('CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY CHECK(id=1), config TEXT NOT NULL, value TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS launches (wave INTEGER PRIMARY KEY, active TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS settlements (wave INTEGER PRIMARY KEY, envelope TEXT NOT NULL, result TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS outbox (task TEXT PRIMARY KEY, wave INTEGER NOT NULL, response BLOB NOT NULL, artifact BLOB NOT NULL, identity TEXT NOT NULL)')
            row = db.execute('SELECT config FROM state WHERE id=1').fetchone()
            if row is None:
                db.execute('INSERT INTO state VALUES(1,?,?)', (self.config, encode({'wave':0,'active':None,'verified':[],'failed':[],'attempts':{},'published_paths':[]})))
            elif row[0] != self.config:
                raise ValueError('frozen plan mismatch')

    def _commit(self, db):
        db.commit()

    @contextlib.contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=15, isolation_level=None)
        try:
            db.execute('PRAGMA journal_mode=WAL')
            db.execute('PRAGMA synchronous=FULL')
            db.execute('BEGIN IMMEDIATE')
            yield db
            self._commit(db)
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def _state(self, db):
        return json.loads(db.execute('SELECT value FROM state WHERE id=1').fetchone()[0])

    def _save(self, db, s):
        db.execute('UPDATE state SET value=? WHERE id=1', (encode(s),))

    def snapshot(self):
        with self.transaction() as db:
            return self._state(db)

    def reserve(self):
        with self.transaction() as db:
            s = self._state(db)
            if s['active'] is not None:
                return s['active']
            # No automatic rebase or overlapping successful writes.
            blocked = [t['id'] for t in self.tasks
                       if t['id'] not in s['verified'] and t['id'] not in s['failed']
                       and ((t['id'] in self.fallback and self.fallback[t['id']] not in s['failed'])
                       or not set(t['writes']).isdisjoint(s['published_paths']))]
            wave = ready_wave(self.tasks, s['verified'], s['failed'] + blocked, self.capacity)
            if not wave:
                return None
            s['wave'] += 1
            active = {'id':s['wave'], 'tasks':wave, 'claimed':False, 'bindings':{}}
            for n in wave:
                attempt = s['attempts'].get(n, 0) + 1
                if attempt not in (1,2):
                    raise RuntimeError('attempt ceiling')
                s['attempts'][n] = attempt
                active['bindings'][n] = {'attempt':attempt, 'lease':secrets.token_hex(32)}
            s['active'] = active
            self._save(db,s)
            return active

    def claim(self, wave):
        if type(wave) is not int:
            raise ValueError('invalid wave')
        with self.transaction() as db:
            s = self._state(db)
            a = s['active']
            if not a or a['id'] != wave or a['claimed']:
                return False
            a['claimed'] = True
            self._save(db,s)
            return True

    def mark_launch(self, wave):
        """Durably consume the single launch permission before external delivery."""
        with self.transaction() as db:
            active = self._state(db)['active']
            if not active or active != wave or not active['claimed']:
                raise ValueError('stale launch claim')
            return db.execute('INSERT OR IGNORE INTO launches VALUES(?,?)',
                              (active['id'], encode(active))).rowcount == 1

    def settle(self, wave, records):
        if type(wave) is not int or type(records) is not dict:
            raise ValueError('invalid settlement')
        envelope = {}
        for n,r in records.items():
            if type(n) is not str or type(r) is not dict or set(r) != {'receipt','response','artifact','response_sha','origin','checks'}:
                raise ValueError('invalid record')
            if any(type(r[k]) is not bytes or not 0 < len(r[k]) <= 2**20 for k in ('response','artifact')):
                raise ValueError('artifact size/type')
            if type(r['origin']) is not str or not r['origin'] or len(r['origin']) > 512:
                raise ValueError('origin')
            if type(r['receipt']) is not dict or digest(r['response']) != r['response_sha'] or digest(r['artifact']) != r['receipt'].get('artifact_sha'):
                raise ValueError('artifact digest mismatch')
            envelope[n] = {k:v for k,v in r.items() if k not in ('response','artifact')}
        frozen = encode(envelope)
        with self.transaction() as db:
            old = db.execute('SELECT envelope,result FROM settlements WHERE wave=?',(wave,)).fetchone()
            if old:
                if old[0] != frozen:
                    raise ValueError('conflicting replay')
                return json.loads(old[1])
            s = self._state(db); a = s['active']
            if not a or a['id'] != wave or not a['claimed'] or set(records) != set(a['tasks']):
                raise ValueError('unclaimed or incomplete wave')
            receipts={}; bindings={}; legacy={}; retries={}; good=[]
            for n in a['tasks']:
                r=records[n]; receipt=r['receipt']; binding=a['bindings'][n]
                t=self.by[n]
                expected={'task_id','base','attempt','lease','artifact_sha','changed_paths','tests_passed','review_passed','integration_passed'}
                if type(receipt) is not dict or set(receipt)!=expected:
                    raise ValueError('invalid receipt schema')
                if (receipt['task_id']!=n or receipt['base']!=t['base']
                    or type(receipt['attempt']) is not int or receipt['attempt']!=binding['attempt']
                    or receipt['lease']!=binding['lease']
                    or type(receipt['changed_paths']) is not list
                    or receipt['changed_paths']!=t['writes']):
                    raise ValueError('receipt identity or write scope mismatch')
                status=[receipt[k] for k in ('tests_passed','review_passed','integration_passed')]
                if not all(type(v) is bool for v in status):
                    raise ValueError('nonboolean grade')
                if type(r['checks']) is not dict or not all(type(v) is bool for v in r['checks'].values()) or r['checks']!=classify_attempt(True,True,True,True,all(status)):
                    raise ValueError('inconsistent host grade')
                checks=classify_attempt(True,True,True,True,all(status))
                directive=retry_directive(checks,binding['attempt'],2)
                retries[n]={'directive':directive,'feedback':feedback_messages(directive['categories'])}
                bindings[n]={**binding,'artifact_sha':digest(r['artifact'])}
                receipts[n]=receipt
                legacy[n]={**receipt,'attempts':receipt['attempt']}
                if all(status):
                    if not receipt_matches(t,receipt,bindings[n]):
                        raise ValueError('positive receipt rejected')
                    good.append(n)
            if eligible_results(self.tasks,a['tasks'],receipts,bindings,s['verified'],s['failed'])!=good:
                raise ValueError('eligibility disagreement')
            expected_retry=[n for n in a['tasks'] if retries[n]['directive']['retry']]
            expected_failed=[n for n in a['tasks'] if n not in good and n not in expected_retry]
            outcome=settle_wave(self.tasks,a['tasks'],legacy,s['verified'],s['failed'])
            if outcome!={'verified':s['verified']+good,'failed':s['failed']+expected_failed,'retry':expected_retry}:
                raise ValueError('settlement disagreement')
            for n in good:
                r=records[n]
                db.execute('INSERT INTO outbox VALUES(?,?,?,?,?)',(n,wave,r['response'],r['artifact'],encode(envelope[n])))
                s['published_paths'].extend(self.by[n]['writes'])
            s['verified']=outcome['verified']; s['failed']=outcome['failed']; s['active']=None
            result={**outcome,'feedback':retries,'published':good}
            self._save(db,s)
            db.execute('INSERT INTO settlements VALUES(?,?,?)',(wave,frozen,encode(result)))
            return result

    def publications(self):
        with self.transaction() as db:
            return [{'task':n,'wave':w,'response_sha':digest(r),'artifact_sha':digest(a),'identity':json.loads(i)}
                    for n,w,r,a,i in db.execute('SELECT task,wave,response,artifact,identity FROM outbox ORDER BY wave,task')]
