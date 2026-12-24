"""Opt-in staged Fedora adapter for the sealed 07D parallel wave runner.

The operator supplies pinned runtime files, frozen prompts and an independent
grader. This module never imports/executes a model submission or pushes code.
Run as the non-root lab operator, with existing explicit systemd authorization.
"""
import fcntl
import hashlib
import copy
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import subprocess

from .scheduler import digest, encode


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def read(path, maximum=2**20):
    require(path.is_file() and not path.is_symlink(), 'missing or unsafe evidence file')
    with path.open('rb') as f:
        raw = f.read(maximum + 1)
    require(len(raw) <= maximum, 'oversized evidence file')
    return raw


def load(path):
    def pairs(items):
        out = {}
        for key, value in items:
            require(key not in out, 'duplicate JSON key')
            out[key] = value
        return out
    return json.loads(read(path), object_pairs_hook=pairs)


def seal(path, data):
    # Hard-link a fully synced temporary file into its final name; never overwrite
    # an existing identity or closure. Keep the file and directory durable.
    tmp = path.with_name('.' + path.name + '.' + os.urandom(8).hex())
    raw = data if isinstance(data, bytes) else encode(data).encode()
    try:
        with tmp.open('xb') as f:
            os.fchmod(f.fileno(), 0o600)
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.link(tmp, path)
        fd = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        tmp.unlink(missing_ok=True)


def command(args):
    result = subprocess.run(args, text=True, capture_output=True, timeout=45)
    if result.returncode and not (args[:2] == ['systemctl', 'show'] and
                                  'LoadState=not-found' in result.stdout.splitlines()):
        raise RuntimeError('host command failed: ' + args[0] + ' ' + args[1])
    return result.stdout


def pin_digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def fingerprint(path):
    s = path.stat()
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


class FedoraWaveRunner:
    """Exactly one service delivery per durable wave; no implicit relaunch.

    root is a private, dedicated directory directly inside the benchmark base,
    with bin/{wave,review,stream_decoder}.py copied from the approved archive.
    pins maps those three paths, engine and all three model shards to trusted
    SHA256 hex strings. Full hashes are verified once on controller startup,
    then stat identities on every launch/poll. Reuse one runner per process.
    prompt(request, task, binding) supplies approved bytes (including retry
    feedback when applicable). grade(request, wave, raw_responses) supplies
    scheduler records from independently isolated tests, review and integration;
    it is trusted host code and must be deterministic on replay. Incomplete
    generations cannot be credited as successful repairs.
    """
    def __init__(self, base, root, engine, model, pins, running, prompt, grade,
                 *, run=command):
        self.base, self.root, self.engine, self.model = (
            Path(p).resolve(strict=True) for p in (base, root, engine, model))
        require(self.root.parent == self.base and self.root.name.startswith('model-lab-development-'),
                'dedicated lab root required')
        require(self.root.stat().st_mode & 0o077 == 0 and self.root.stat().st_uid == os.getuid(),
                'private owned staging root required')
        self.user = pwd.getpwuid(os.getuid()).pw_name
        require(self.user != 'root', 'non-root lab operator required')
        require(re.fullmatch(r'[a-zA-Z0-9_.-]+', self.user), 'unsafe service user')
        self.jobs = self.root / 'jobs'
        self.control = self.root / 'controller'
        for directory in (self.jobs, self.control):
            directory.mkdir(mode=0o700, exist_ok=True)
            require(directory.resolve() == directory and directory.stat().st_mode & 0o077 == 0
                    and directory.stat().st_uid == os.getuid(), 'private job directories required')
        name = 'Qwen4-35B-A3B-Q8_0-00001-of-00003.gguf'
        require(self.model == self.base / 'models' / 'Qwen4-35B-A3B-Q8_0' / name
                and self.engine == Path('/opt/ibis-runtime/llama.cpp/b12977/llama-server'),
                'only the frozen Qwen4 baseline is supported')
        paths = [self.root / 'bin' / (n + '.py') for n in ('wave', 'review', 'stream_decoder')]
        paths += [self.engine] + [self.model.with_name(name.replace('00001', f'{i:05}')) for i in (1, 2, 3)]
        require(set(pins) == {str(p) for p in paths}, 'incomplete runtime pins')
        self.runtime_files = {p.name for p in paths[:3]}
        require((self.root / 'bin').resolve() == self.root / 'bin'
                and {p.name for p in (self.root / 'bin').iterdir()} == self.runtime_files,
                'only the pinned runtime modules may be present')
        self.pinned = {}
        for path in paths:
            require(path.resolve() == path and path.is_file(), 'unsafe pinned runtime path')
            before = fingerprint(path)
            require(pin_digest(path) == pins[str(path)] and fingerprint(path) == before,
                    'pinned runtime changed')
            self.pinned[path] = before
        require(type(running) in (list, tuple) and running and len(set(running)) == len(running)
                and all(re.fullmatch(r'[0-9a-f]{64}', s) for s in running),
                'trusted running-container snapshot required')
        self.running = sorted(running)
        self.prompt, self.grade, self.run = prompt, grade, run

    def guard(self, initial=False):
        require(all(fingerprint(p) == v for p, v in self.pinned.items()), 'runtime identity changed')
        require((self.root / 'bin').resolve() == self.root / 'bin'
                and {p.name for p in (self.root / 'bin').iterdir()} == self.runtime_files,
                'runtime import directory changed')
        for part in ('fbm-coder-19', 'owner-task-dispatch'):
            require((self.base / part / 'PAUSED').is_file(), 'legacy worker pause missing')
        require(self.run(['getenforce']).strip() == 'Enforcing', 'SELinux not enforcing')
        require(sorted(self.run(['docker', 'ps', '-q', '--no-trunc']).splitlines()) == self.running,
                'production container set changed')
        ram = int(next(x.split()[1] for x in Path('/proc/meminfo').read_text().splitlines()
                       if x.startswith('MemAvailable:'))) / 1024**2
        disk = shutil.disk_usage(self.base).free / 2**30
        require(ram >= (232 if initial else 40) and disk >= (48 if initial else 46),
                'lab resource floor')

    def _identity(self, request, wave):
        require(type(request) is str and type(wave) is dict and type(wave.get('id')) is int
                and wave['id'] > 0 and wave.get('claimed') is True, 'invalid wave identity')
        tasks = wave.get('tasks')
        require(type(tasks) is list and 1 <= len(tasks) <= 2 and len(set(tasks)) == len(tasks)
                and set(tasks) == set(wave.get('bindings', {})), 'invalid wave tasks')
        key = digest(encode({'request': request, 'wave': wave}).encode())
        return key, self.jobs / key, self.control / key, 'ibis-development-' + key[:32] + '.service'

    @staticmethod
    def _safe_path(path):
        require(re.fullmatch(r'/[a-zA-Z0-9_./-]+', str(path)), 'unsupported systemd path')
        return str(path)

    def _properties(self, unit, expected):
        names = list(expected) + ['LoadState', 'ActiveState', 'SubState', 'MainPID',
                                 'InvocationID', 'ExecMainStatus', 'Result', 'ExecStart']
        out = self.run(['systemctl', 'show', unit, *[f'--property={n}' for n in names]])
        result = dict(line.split('=', 1) for line in out.splitlines() if '=' in line)
        if result.get('LoadState') == 'not-found':
            return None
        for k, v in expected.items():
            got = result.get(k)
            if k in ('InaccessiblePaths', 'RestrictAddressFamilies', 'AllowedCPUs', 'UnsetEnvironment'):
                require(set((got or '').replace(',', ' ').split()) == set(v.replace(',', ' ').split()),
                        'unit isolation mismatch: ' + k)
            else:
                require(got == v, 'unit isolation/identity mismatch: ' + k)
        return result

    def _expected(self, binding):
        return binding['properties']

    def launch(self, request, wave):
        self.guard(initial=True)
        key, job, control, unit = self._identity(request, wave)
        require(not job.exists() and not control.exists(), 'wave delivery already recorded')
        job.mkdir(mode=0o700)
        control.mkdir(mode=0o700)
        cases = []
        for case, task in zip('AB', wave['tasks']):
            prompt = self.prompt(request, task, wave['bindings'][task])
            require(type(prompt) is bytes and 0 < len(prompt) <= 2**20, 'invalid frozen prompt')
            prompt.decode('utf-8')
            require(b'\r' not in prompt, 'prompt must preserve text newline bytes')
            seal(job / f'prompt-{case}.txt', prompt)
            cases.append({'case': case, 'sha256': digest(prompt)})
        manifest = {'profile': 'parallel-socket-local-8-8', 'wave': wave['id'], 'cases': cases}
        seal(job / 'manifest.json', manifest)
        # The inference job sees no grader/reference/control state or prior jobs.
        blocked = [p for p in self.base.iterdir() if p != self.root and
                   p.name not in ('models', 'fbm-coder-19', 'owner-task-dispatch')]
        blocked += [p for p in self.root.iterdir() if p.name not in ('bin', 'jobs')]
        blocked += [p for p in self.jobs.iterdir() if p != job]
        blocked += [p for name in ('fbm-coder-19', 'owner-task-dispatch')
                    for p in (self.base / name).iterdir() if p.name not in ('PAUSED', 'worker.lock')]
        blocked = sorted(self._safe_path(p) for p in blocked)
        properties = {
            'Description': 'Ibis staged development ' + key,
            'User': self.user, 'PrivateNetwork': 'yes', 'PrivateTmp': 'yes',
            'ProtectSystem': 'strict', 'ProtectHome': 'read-only',
            'NoNewPrivileges': 'yes', 'KillMode': 'control-group',
            'MemoryMax': str(192*2**30), 'MemorySwapMax': '0',
            'RemainAfterExit': 'yes', 'Restart': 'no', 'TasksMax': '512',
            'AllowedCPUs': '0-7 10-17', 'RestrictAddressFamilies': 'AF_INET AF_INET6',
            'ReadWritePaths': self._safe_path(job), 'InaccessiblePaths': ' '.join(blocked),
            'UnsetEnvironment': 'PYTHONOPTIMIZE PYTHONPATH PYTHONHOME',
        }
        argv = ['/usr/bin/python3', '-B', self._safe_path(self.root / 'bin/wave.py'),
                self._safe_path(self.root), self._safe_path(self.base),
                self._safe_path(self.engine), self._safe_path(self.model), self._safe_path(job)]
        binding = {'request': request, 'wave': wave, 'manifest': manifest, 'unit': unit,
                   'properties': properties, 'argv': argv}
        # Durable intent is written before issuing the side effect. If anything
        # fails after this point it is recovered by poll, not a second launch.
        seal(control / 'launch.json', binding)
        with (self.base / 'fbm-coder-19/worker.lock').open('rb') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.guard(initial=True)
        require(self._properties(unit, properties) is None, 'unit name already occupied')
        flags = [f'--property={k}={v}' for k, v in properties.items()]
        flags += ['--property=RuntimeMaxSec=1500', '--property=TimeoutStopSec=30',
                  '--property=UMask=0077', '--property=SystemCallArchitectures=native']
        self.run(['sudo', '-n', 'systemd-run', '--no-block', '--unit=' + unit, *flags, *argv])
        # The worker itself takes the exclusive global lease before engine launch.

    def _bound(self, request, wave):
        _, job, control, unit = self._identity(request, wave)
        b = load(control / 'launch.json')
        require(b['request'] == request and b['wave'] == wave and b['unit'] == unit
                and load(job / 'manifest.json') == b['manifest'], 'durable launch binding mismatch')
        for case in b['manifest']['cases']:
            require(digest(read(job / f"prompt-{case['case']}.txt")) == case['sha256'], 'prompt changed')
        return job, control, unit, b

    def _unit(self, unit, b, control):
        props = self._properties(unit, self._expected(b))
        if props is None:
            return None
        require('argv[]=' + ' '.join(b['argv']) + ' ;' in props.get('ExecStart', ''),
                'unit executable mismatch')
        invocation = props.get('InvocationID', '')
        if props.get('ActiveState') == 'activating' and not invocation:
            return props
        require(re.fullmatch(r'[0-9a-f]{32}', invocation) and invocation != '0'*32,
                'missing invocation binding')
        path = control / 'invocation.json'
        if path.exists():
            require(load(path) == {'invocation': invocation}, 'unit invocation changed')
        else:
            seal(path, {'invocation': invocation})
        return props

    def _responses(self, job, b):
        raw = read(job / 'receipt.json')
        receipt = load(job / 'receipt.json')
        require(receipt.get('stage') == 'MODEL-LAB-07D-G-I-J-TDD-WAVE'
                and receipt.get('completed') is True and receipt.get('error') is None
                and receipt.get('production_modified') is False and receipt.get('model_promoted') is False,
                'worker did not complete safely')
        rows = receipt.get('agents')
        cases = b['manifest']['cases']
        require(type(rows) is list and len(rows) == len(cases), 'incomplete wave receipt')
        responses = {}
        for i, (case, row, task) in enumerate(zip(cases, rows, b['wave']['tasks']), 1):
            agent = f'agent-{i}'
            d = job / 'run' / agent
            complete = row.get('complete_submission')
            require(type(complete) is bool and row.get('quality_graded') is False
                    and row.get('case') == case['case'] and row.get('agent') == agent
                    and row.get('assignment_sha256') == case['sha256']
                    and row.get('finish_reason') == ('stop' if complete else 'length'),
                    'worker response identity mismatch')
            payload = read(d / '01-independent-review.request.json')
            req = load(d / '01-independent-review.request.json')
            require(digest(payload) == row.get('request_sha256')
                    and req.get('messages') == [{'role': 'user', 'content': read(job / f"prompt-{case['case']}.txt").decode()}]
                    and req.get('max_tokens') == 4096 and req.get('cache_prompt') is False
                    and not req.get('tools'), 'worker request mismatch')
            file = d / '01-independent-review' / ('response.json' if complete else 'partial-response.json')
            response = read(file)
            require(digest(response) == row.get('response_sha256'), 'worker response hash mismatch')
            responses[task] = {'response': response, 'complete': complete}
        return digest(raw), responses

    def poll(self, request, wave):
        try:
            self.guard()
        except Exception:
            self.cancel(request, wave)
            raise
        job, control, unit, b = self._bound(request, wave)
        if (control / 'cancelled.json').exists():
            raise RuntimeError('wave cancelled; operator reconciliation required')
        closed = control / 'closed.json'
        if not closed.exists():
            props = self._unit(unit, b, control)
            require(props is not None, 'launch not found; operator reconciliation required')
            if props['ActiveState'] in ('active', 'activating') and props['SubState'] != 'exited':
                return None
            require(props['ActiveState'] == 'active' and props['SubState'] == 'exited'
                    and props['MainPID'] == '0' and props['Result'] == 'success'
                    and props['ExecMainStatus'] == '0', 'inference service failed')
            receipt_sha, responses = self._responses(job, b)
            seal(closed, {'receipt_sha256': receipt_sha, 'invocation': props['InvocationID']})
        closure = load(closed)
        props = self._properties(unit, self._expected(b))
        if props is not None and props.get('ActiveState') != 'inactive':
            props = self._unit(unit, b, control)
            require(props['InvocationID'] == closure['invocation'] and props['SubState'] == 'exited'
                    and props['MainPID'] == '0', 'closed unit identity changed')
            self.run(['sudo', '-n', 'systemctl', 'stop', unit])
        self._verify_stopped(unit, b)
        receipt_sha, responses = self._responses(job, b)
        require(receipt_sha == closure['receipt_sha256'], 'archived receipt changed')
        # Hold the same global lease through independent isolated grading.
        # The trusted grader must not reacquire it; raw output is data only.
        with (self.base / 'fbm-coder-19/worker.lock').open('rb') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.guard()
            records = self.grade(request, copy.deepcopy(wave), copy.deepcopy(responses))
        require(type(records) is dict and set(records) == set(responses), 'incomplete grade')
        for task, row in records.items():
            response = responses[task]
            require(row['response'] == response['response'] and row['response_sha'] == digest(response['response']),
                    'grader response binding mismatch')
            require(response['complete'] or not any(row['receipt'][k] for k in
                    ('tests_passed', 'review_passed', 'integration_passed')), 'incomplete generation credited')
        self.guard()
        return records

    def _verify_stopped(self, unit, b):
        props = self._properties(unit, self._expected(b))
        require(props is None or (props.get('ActiveState') == 'inactive'
                                  and props.get('MainPID') == '0'), 'unit not stopped')

    def cancel(self, request, wave):
        # A cancellation must not be defeated by an unrelated resource/pause guard.
        _, _, control, _ = self._identity(request, wave)
        if not (control / 'launch.json').exists():
            return
        _, control, unit, b = self._bound(request, wave)
        props = self._properties(unit, self._expected(b))
        if props is not None and props.get('ActiveState') != 'inactive':
            self._unit(unit, b, control)
            self.run(['sudo', '-n', 'systemctl', 'stop', unit])
        self._verify_stopped(unit, b)
        if not (control / 'cancelled.json').exists():
            seal(control / 'cancelled.json', {'unit': unit, 'cancelled': True})
