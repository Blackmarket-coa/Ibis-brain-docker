"""Separate CODER-60 runtime; CODER-59's frozen worker and verdicts stay unchanged."""
import json
import secrets
import subprocess as sp

import csv_verifier as checks
import qualify_fresh_csv as historical
import qualify_model_tools as isolation
from reservation_verifier import Protocol


class RuntimeFailure(ValueError):
    def __init__(self, kind):
        super().__init__(kind)
        self.kind = kind


class GuardFailure(RuntimeError):
    pass


class CsvProtocol(Protocol):
    def __init__(self, process, guard=lambda: None):
        self.process, self.buffer, self.ready = process, b'', False
        def checked_guard():
            try: guard()
            except Exception as error: raise GuardFailure('Runtime authority/guard check failed') from error
        self.guard = checked_guard
        if self.read(5) != {'ready': True}: raise RuntimeFailure('initialization_failed')
        self.ready = True

    def read(self, timeout):
        try: return super().read(timeout)
        except TimeoutError as error: raise RuntimeFailure('host_deadline_exceeded') from error
        except (ValueError, OSError) as error:
            kind = 'runtime_exited' if str(error) == 'Candidate runtime exited' else 'protocol_error'
            raise RuntimeFailure(kind) from error

    def call(self, op, **params):
        identifier = secrets.token_hex(12)
        try:
            self.process.stdin.write((json.dumps({'id': identifier, 'op': op, **params}) + '\n').encode())
            self.process.stdin.flush()
        except (BrokenPipeError, OSError) as error: raise RuntimeFailure('runtime_exited') from error
        frame = self.read(2)
        if (not isinstance(frame, dict) or frame.get('id') != identifier or type(frame.get('ok')) is not bool):
            raise RuntimeFailure('protocol_error')
        if not frame['ok']:
            raise RuntimeFailure('candidate_call_timeout' if frame.get('error') == 'candidate_call_timeout' else 'protocol_error')
        return frame.get('value')


def failure_report(kind, state, log_tail, ready):
    """Use observed state and a bounded log tail; never call all crashes OOM."""
    if state.get('OOMKilled') is True: kind = 'container_oom_killed'
    elif b'FATAL ERROR:' in log_tail and (b'heap out of memory' in log_tail or b'heap limit' in log_tail):
        kind = 'node_heap_exhausted'
    elif not ready and kind == 'runtime_exited': kind = 'initialization_failed'
    return {'passed': False, 'outcome': 'runtime_failure', 'checks_completed': False,
            'runtime_failure': {'kind': kind}, 'runtime_state': state,
            'note': 'Behavioral groups are incomplete; no repair, review or acceptance is authorized.'}


class CsvRuntime(historical.CsvRuntime):
    def __init__(self, base, work, datasets):
        super().__init__(base, work, datasets)
        self.runner = work / 'harness/csv-runtime/worker.mjs'

    def owned_state(self, identifier):
        info = json.loads(isolation.docker('inspect', identifier))[0]
        if info.get('Config', {}).get('Labels', {}).get('bmc.owner') != self.session.owner:
            raise ValueError('Runtime ownership changed; refusing stop')
        return info['State']

    def verify(self, label, gate, data):
        if historical.sha(historical.serialized(data)) != self.dataset_hashes.get(data['split']):
            raise ValueError('Unexpected CSV dataset')
        directory = self.work / label
        identifier = self.session.create(label, isolation.NODE, ['-i', '--mount',
            f'type=bind,src={gate.cache},dst=/candidate,readonly', '--mount',
            f'type=bind,src={self.runner},dst=/runner.mjs,readonly'],
            ['node', '--max-old-space-size=128', '--experimental-vm-modules', '/runner.mjs', '/candidate'],
            mounts={'/candidate': (str(gate.cache), False), '/runner.mjs': (str(self.runner), False)},
            memory=512*1024**2, cpus=2)
        process = None; protocol = None; result = None; failed = None
        try:
            with (directory / 'runtime.log').open('wb') as err:
                process = sp.Popen(['docker', 'start', '--attach', '--interactive', identifier],
                    stdin=sp.PIPE, stdout=sp.PIPE, stderr=err, bufsize=0)
                protocol = CsvProtocol(process, self.session.guard)
                result = checks.Verifier(protocol, data).run()
                process.stdin.close()
                # session.wait rejects nonzero process exits; those must remain runtime failures.
                try: self.session.wait(process, 15)
                except (ValueError, TimeoutError): failed = 'runtime_exit_or_shutdown_deadline'
        except RuntimeFailure as error: failed = error.kind
        finally:
            # Save state before a forced stop, so an induced stop cannot masquerade as the cause.
            before = self.owned_state(identifier)
            (directory / 'state-before-stop.json').write_text(json.dumps(before, indent=2) + '\n')
            isolation.docker('stop', '-t', '2', identifier)
            if process is not None:
                if process.poll() is None:
                    try: process.wait(timeout=10)
                    except sp.TimeoutExpired: process.kill(); process.wait(timeout=5)
                for stream in (process.stdin, process.stdout):
                    if stream is not None: stream.close()
            after = self.owned_state(identifier)
            (directory / 'state-after-stop.json').write_text(json.dumps(after, indent=2) + '\n')
        self.session.guard()
        if after['Running']: raise ValueError('Owned runtime did not stop')
        if failed or before['Running'] or before.get('OOMKilled') or before['ExitCode'] != 0:
            with (directory / 'runtime.log').open('rb') as log:
                log.seek(0, 2); log.seek(max(0, log.tell()-8192)); tail = log.read(8192)
            result = failure_report(failed or 'nonzero_runtime_exit', before, tail, bool(protocol and protocol.ready))
        else:
            result.update(runtime_exit=0, outcome='completed', checks_completed=True, runtime_state=before)
        (directory / 'host-verification.json').write_text(json.dumps(result, indent=2) + '\n')
        print(label + ': ' + (result.get('runtime_failure', {}).get('kind') or ('passed' if result['passed'] else 'behavioral_failure')), flush=True)
        return result
