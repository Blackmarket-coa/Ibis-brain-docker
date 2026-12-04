"""Form oracle binding; verify transaction is byte-identical to qualified CODER-60."""
import json
import subprocess as sp
import form_verifier as checks
import qualify_fresh_csv as historical
import qualify_model_tools as isolation
from csv_runtime import CsvRuntime, CsvProtocol, RuntimeFailure, failure_report


class FormRuntime(CsvRuntime):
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
