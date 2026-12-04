"""CODER-58: no-inference replay of CODER-57 against separate expanded identity checks."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import tempfile

import aider_adapter as adapter
import identity_diagnostic as diagnostic
import install_foundation as foundation
import qualify_model_tools as isolation
import qualify_reservation_benchmark as benchmark
import qualify_sampling_comparison as reuse
import reservation_contracts as contracts
import review_guided_identity as repair
import staged_environment as environment
from reservation_benchmark import BASELINE, REFERENCE
from reservation_verifier import Protocol, Verifier
from source_gate import file_bytes, sha


def canonical(value): return json.dumps(value, sort_keys=True, separators=(',', ':'))


def load_repair(base, path):
    root = path.parent
    if path.name != 'manifest.json' or not root.is_relative_to(base / 'coder-tools'):
        raise ValueError('Saved repair receipt is outside coder-tools')
    raw = reuse.read_artifact(root, 'manifest.json'); value = json.loads(raw)
    if (value.get('stage') != 'review-guided-identity-repair' or value.get('experiment') != 'CODER-57'
            or value.get('passed') is not True or value.get('identity_repair_passed') is not True
            or value.get('full_package_passed') is not False or value.get('models_evaluated') is not True
            or value.get('owned_containers_cleaned') is not True
            or value.get('worker_connected') is not False or value.get('automatic_coding_enabled') is not False
            or value.get('max_repair_generations') != 1 or value.get('max_new_review_generations') != 0
            or value.get('max_later_stage_generations') != 0 or value.get('model_sha256') != isolation.MODEL_SHA
            or value.get('engine') != isolation.ENGINE or value.get('runtime') != isolation.NODE
            or any(value.get(k) for k in ('error', 'cleanup_error', 'guard_error'))):
        raise ValueError('Expected the cleaned CODER-57 fixed-case pass, with whole package still failed')
    def bound(name):
        data = reuse.read_artifact(root, name)
        if sha(data) != value.get('files', {}).get(name): raise ValueError('Changed repair artifact: ' + name)
        return data
    prerequisites = json.loads(bound('prerequisites.json')); component = prerequisites['component']
    if environment.qualified_application(base, Path(component['path'])) != component:
        raise ValueError('Qualified adapter/component changed')
    opening, opening_binding = repair.load_failed_stage(base, Path(value['opening_binding']['failed_manifest']), component)
    if (canonical(opening_binding) != canonical(value['opening_binding'])
            or canonical(prerequisites.get('opening_binding')) != canonical(opening_binding)):
        raise ValueError('Repair opening lineage differs from the failed CODER-56 snapshot')
    marker = json.loads(reuse.read_artifact(base / 'coder-tools/coder-57-once', 'attempt.json'))
    if (marker.get('experiment') != 'CODER-57' or marker.get('evidence') != str(root) or marker.get('component') != component
            or canonical(marker.get('opening_binding')) != canonical(opening_binding)):
        raise ValueError('CODER-57 durable marker differs')
    for label, field in (('opening', 'opening'), ('repaired-development', 'development'), ('repaired-unrevealed', 'unrevealed_sequence')):
        report = json.loads(bound(label + '/host-verification.json'))
        if report != value.get(field): raise ValueError('Saved host report differs: ' + label)
        if repair.identity_passed(report) is not (label != 'opening'):
            raise ValueError('Historical identity outcomes differ')
    files = {n: bound('edits/' + n).decode() for n in sorted(BASELINE)}
    contracts.candidate({'choices': [{'finish_reason': 'stop', 'message': {'role': 'assistant', 'content': json.dumps({'files': files})}}]})
    if (files['keys.mjs'] == opening['keys.mjs'] or any(files[n] != opening[n] for n in ('inventory.mjs', 'reservations.mjs'))
            or value.get('author', {}).get('files') != {n: sha(t.encode()) for n, t in files.items()}):
        raise ValueError('Saved repair snapshot differs from its keys-only application')
    receipt = json.loads(bound('repair-author/state/adapter-receipt.json'))
    if (receipt != value['author'].get('receipt') or receipt.get('completed') is not True
            or receipt.get('models_evaluated') is not True or receipt.get('editable_files') != ['keys.mjs']
            or receipt.get('observed_changed_files') != ['keys.mjs'] or receipt.get('denied_edits')
            or len(receipt.get('model_calls', [])) != 1):
        raise ValueError('Saved repair application differs')
    call = receipt['model_calls'][0]
    for field, name in (('request_sha256', 'request.json'), ('response_sha256', 'response.json')):
        if sha(bound('repair-author/state/' + name)) != call.get(field): raise ValueError('Repair transport hash differs')
    return files, {'repair_manifest': str(path), 'repair_manifest_sha256': sha(raw),
        'historical_fixed_case_pass': True, 'opening_binding': opening_binding,
        'component': component, 'source_sha256': {n: sha(t.encode()) for n, t in files.items()}}


class AuditBenchmark(benchmark.Benchmark):
    def audit(self, label, gate):
        directory = self.work / label
        identifier = self.session.create(label, isolation.NODE, ['-i', '--mount',
            f'type=bind,src={gate.cache},dst=/candidate,readonly', '--mount',
            f'type=bind,src={self.runner},dst=/runner.mjs,readonly'],
            ['node', '--experimental-vm-modules', '/runner.mjs', '/candidate'],
            mounts={'/candidate': (str(gate.cache), False), '/runner.mjs': (str(self.runner), False)},
            memory=512 * 1024**2, cpus=2)
        process = None; result = {'runtime_exit': None}
        try:
            with (directory / 'runtime.log').open('wb') as err:
                process = sp.Popen(['docker', 'start', '--attach', '--interactive', identifier],
                    stdin=sp.PIPE, stdout=sp.PIPE, stderr=err, bufsize=0)
                protocol = Protocol(process, self.session.guard); legacy = Verifier(protocol, 0)
                try:
                    legacy.keys(); result['historical_fixed_cases'] = {'passed': True, 'assertions': legacy.checks}
                except AssertionError as error:
                    result['historical_fixed_cases'] = {'passed': False, 'assertions': legacy.checks, 'error': str(error)[:300]}
                result['expanded'] = diagnostic.IdentityAudit(protocol).run()
                process.stdin.close(); self.session.wait(process, 15)
            state = json.loads(isolation.docker('inspect', identifier))[0]['State']
            if state['Running'] or state.get('OOMKilled') or state['ExitCode'] != 0:
                raise ValueError('Audit runtime did not exit cleanly')
            result['runtime_exit'] = 0
        except (ValueError, AssertionError, TimeoutError) as error:
            result['runtime_error'] = str(error)[:500]
        finally:
            isolation.docker('stop', '-t', '2', identifier)
            if process is not None and process.poll() is None:
                try: process.wait(timeout=10)
                except sp.TimeoutExpired: process.kill(); process.wait(timeout=5)
        self.session.guard()
        (directory / 'identity-audit.json').write_text(json.dumps(result, indent=2) + '\n')
        print(label + ': fixed cases=' + str(result.get('historical_fixed_cases', {}).get('passed'))
              + ' | expanded=' + str(result.get('expanded', {}).get('passed')), flush=True)
        for group in result.get('expanded', {}).get('groups', []):
            if group.get('counterexample'):
                print(label + ' collision: ' + json.dumps(group['counterexample'], ensure_ascii=True), flush=True)
                break
        return result


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--base', type=Path, required=True)
    parser.add_argument('--repair-receipt', type=Path, required=True); args = parser.parse_args()
    os.umask(0o077); base = args.base.resolve(strict=True); foundation.guard(base)
    if (os.getuid(), os.getgid()) != (1001, 1001): raise ValueError('Qualified runtime requires 1001:1001')
    scripts = Path(__file__).resolve().parent; reuse.verify_oracle(scripts)
    files, binding = load_repair(base, args.repair_receipt)
    def stop(signum, frame): raise KeyboardInterrupt('Offline identity audit interrupted')
    signal.signal(signal.SIGTERM, stop); signal.signal(signal.SIGINT, stop)
    with (base / 'fbm-coder-19/worker.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        work = Path(tempfile.mkdtemp(prefix='identity-audit.', dir=base / 'coder-tools'))
        print('=== CODER-58: expanded identity audit; no inference ===', flush=True); print('Evidence:', work, flush=True)
        result = {'stage': 'expanded-identity-audit', 'experiment': 'CODER-58', 'completed': False,
            'models_evaluated': False, 'worker_connected': False, 'automatic_coding_enabled': False,
            'repair_binding': binding, 'candidate_identity_passed': False,
            'scope': 'Separate post-generation diagnostic; original CODER-57 result remains unchanged'}
        controller = None
        try:
            harness = work / 'harness'; harness.mkdir()
            for name in [p.name for p in scripts.glob('*.py')] + ['reservation-benchmark/worker.mjs']:
                target = harness / name; target.parent.mkdir(exist_ok=True); target.write_bytes((scripts / name).read_bytes())
            controller = AuditBenchmark(base, work)
            results = {}
            for label, source in (('reference', REFERENCE), ('original', BASELINE), ('saved-repair', files)):
                results[label] = controller.audit(label, controller.gate(label, source))
                if results[label].get('runtime_exit') != 0: raise ValueError('Audit runtime error: ' + label)
            result['results'] = results
            result['audit_controls_passed'] = (results['reference']['historical_fixed_cases']['passed'] is True
                and results['reference']['expanded']['passed'] is True
                and results['original']['historical_fixed_cases']['passed'] is False
                and results['original']['expanded']['passed'] is False
                and results['saved-repair']['historical_fixed_cases']['passed'] is True)
            if not result['audit_controls_passed']: raise ValueError('Expected reference/original/historical controls differ')
            result['candidate_identity_passed'] = results['saved-repair']['expanded']['passed']
            result['completed'] = True
        except (Exception, KeyboardInterrupt) as error:
            result.update(completed=False, error=str(error)[:1000])
        finally:
            try:
                if controller is not None: controller.close()
                result['owned_containers_cleaned'] = True; foundation.guard(base); reuse.verify_oracle(scripts)
            except (Exception, KeyboardInterrupt) as error: result.update(completed=False, cleanup_or_guard_error=str(error)[:1000])
            result['files'] = {str(p.relative_to(work)): sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
            (work / 'manifest.json').write_text(json.dumps(result, indent=2) + '\n')
        for key in ('error', 'cleanup_or_guard_error'):
            if result.get(key): print(key + ':', result[key], flush=True)
        print('Expanded saved-patch identity checks:', result['candidate_identity_passed'], flush=True)
        print('Manifest:', work / 'manifest.json', flush=True)
        print('No inference or production changes. Both coding pauses remain required.', flush=True)
        if not result['completed']: raise SystemExit('CODER-58 ERROR: audit incomplete; inspect the saved error')
        print('=== CODER-58 COMPLETE: saved patch ' + ('PASSED' if result['candidate_identity_passed'] else 'FAILED') + ' expanded identity checks ===', flush=True)


if __name__ == '__main__': main()
