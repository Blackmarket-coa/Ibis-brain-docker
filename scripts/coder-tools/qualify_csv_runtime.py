"""CODER-60: offline runtime controls and hash-bound replay; zero inference."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import tempfile

import csv_runtime
import csv_task
import csv_verifier
import install_foundation as foundation
import qualify_fresh_csv as historical
import qualify_sampling_comparison as reuse
from source_gate import sha

PINNED = {'csv_runtime.py', 'csv-runtime/worker.mjs', 'qualify_csv_runtime.py'}


def verify_pins(scripts):
    pins = json.loads(reuse.read_artifact(scripts, 'csv-runtime-pins.json'))
    if set(pins) != PINNED: raise ValueError('Runtime pin inventory differs')
    for name, expected in pins.items():
        if sha(reuse.read_artifact(scripts, name)) != expected: raise ValueError('Runtime source changed: ' + name)
    historical.verify_pins(scripts)
    return pins


def saved_candidate(base, receipt):
    root = receipt.parent
    if receipt.name != 'manifest.json' or not root.is_relative_to(base / 'coder-tools'):
        raise ValueError('Saved CSV receipt is outside coder-tools')
    raw = reuse.read_artifact(root, 'manifest.json'); value = json.loads(raw)
    if (value.get('experiment') != 'CODER-59' or value.get('passed') is not False
            or value.get('models_evaluated') is not True or value.get('owned_containers_cleaned') is not True
            or value.get('repair_used') is not False or value.get('author_generations_started') != 1
            or value.get('error') != 'Incomplete or inconsistent CSV host report'
            or value.get('worker_connected') is not False or value.get('automatic_coding_enabled') is not False):
        raise ValueError('Expected the failed single-author CODER-59 runtime attempt')
    names = ['edits/'+n for n in csv_task.BASELINE] + ['candidate-1/host-verification.json', 'candidate-1/runtime.log', 'cases/dev.json']
    originals = {'manifest.json': sha(raw)}; source = {}
    for name in names:
        data = reuse.read_artifact(root, name)
        if sha(data) != value.get('files', {}).get(name): raise ValueError('Saved evidence changed: ' + name)
        originals[name] = sha(data)
        if name.startswith('edits/'): source[name.removeprefix('edits/')] = data.decode()
    report = json.loads(reuse.read_artifact(root, 'candidate-1/host-verification.json'))
    log = reuse.read_artifact(root, 'candidate-1/runtime.log')
    if report != {'passed': False, 'runtime_error': 'Candidate runtime exited'}:
        raise ValueError('Historical CSV runtime result differs')
    if b'FATAL ERROR:' not in log or b'heap out of memory' not in log:
        raise ValueError('Historical heap failure is not established')
    if any(source[n] != csv_task.BASELINE[n] for n in ('inventory.mjs', 'reservations.mjs')):
        raise ValueError('Saved read-only source changed')
    data = json.loads(reuse.read_artifact(root, 'cases/dev.json'))
    if data.get('split') != 'dev' or data != csv_verifier.bundle(data.get('seed'), 'dev'):
        raise ValueError('Saved development dataset differs from its independent reconstruction')
    if sorted(csv_verifier.input_ids(data)) != value.get('dataset_ids', {}).get('dev'):
        raise ValueError('Saved development input binding differs')
    return source, data, {'path': str(receipt), 'sha256': sha(raw), 'files': originals}


def unchanged(binding):
    root = Path(binding['path']).parent
    for name, digest in binding['files'].items():
        if sha(reuse.read_artifact(root, name)) != digest: raise ValueError('Original CODER-59 evidence changed')


def controls():
    def parser(body):
        return {**csv_task.BASELINE, 'keys.mjs': 'export function parseRecord(text) { '+body+' }\n'}
    return [
        ('reference', csv_task.REFERENCE, 'pass'),
        ('baseline', csv_task.BASELINE, 'behavioral_failure'),
        ('infinite-call', parser('while (true) {}'), 'candidate_call_timeout'),
        ('infinite-output', parser("return new Proxy([], { get() { while (true) {} } });"), 'candidate_call_timeout'),
        # Exercise heap diagnostics during separately bounded startup, so the shorter
        # call deadline does not race the intended memory-exhaustion control.
        ('heap-growth', {**csv_task.BASELINE, 'keys.mjs':
            'const held=[]; while(true) held.push(new Array(100000).fill(1));\n'
            'export function parseRecord(text) { return []; }\n'}, 'memory_failure'),
        ('syntax-error', parser('this is not valid javascript @'), 'initialization_failed'),
    ]


def accepted(report, expectation):
    if expectation in ('pass', 'behavioral_failure'):
        return (report.get('outcome') == 'completed' and report.get('checks_completed') is True
                and csv_task.validate_report(report) is (expectation == 'pass'))
    kind = report.get('runtime_failure', {}).get('kind')
    expected = {'node_heap_exhausted', 'container_oom_killed'} if expectation == 'memory_failure' else {expectation}
    return (report.get('outcome') == 'runtime_failure' and report.get('passed') is False
            and report.get('checks_completed') is False and 'groups' not in report and kind in expected)


def evaluate(base, work, source, data, binding):
    scripts = Path(__file__).resolve().parent; controller = None
    result = {'experiment': 'CODER-60', 'passed': False, 'models_evaluated': False,
              'worker_connected': False, 'automatic_coding_enabled': False, 'original': binding,
              'results': {}, 'scope': 'Offline runtime qualification/replay only; no candidate acceptance or new repair'}
    try:
        harness = work / 'harness'; harness.mkdir()
        for name in [p.name for p in scripts.glob('*.py')] + ['csv-runtime/worker.mjs', 'reservation-benchmark/worker.mjs']:
            target = harness / name; target.parent.mkdir(exist_ok=True); target.write_bytes((scripts/name).read_bytes())
        (work/'cases').mkdir(); (work/'cases/dev.json').write_bytes(historical.serialized(data))
        controller = csv_runtime.CsvRuntime(base, work, (data,))
        for label, files, expectation in controls() + [('saved-candidate', source, 'candidate_call_timeout')]:
            unchanged(binding)
            report = controller.verify(label, controller.gate(label, files), data)
            result['results'][label] = report
            if not accepted(report, expectation): raise ValueError('Unexpected offline runtime outcome: ' + label)
        result['runtime_qualified'] = True
        result['saved_candidate_passed'] = False
        result['passed'] = True
    except (Exception, KeyboardInterrupt) as error: result.update(passed=False, error=str(error)[:1000])
    finally:
        try:
            if controller is not None: controller.close()
            result['owned_containers_cleaned'] = True
        except (Exception, KeyboardInterrupt) as error: result.update(passed=False, cleanup_error=str(error)[:1000])
        try: unchanged(binding); foundation.guard(base); verify_pins(scripts)
        except (Exception, KeyboardInterrupt) as error: result.update(passed=False, guard_error=str(error)[:1000])
        result['files'] = {str(p.relative_to(work)): sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(result, indent=2)+'\n')
    return result


def main():
    parser = argparse.ArgumentParser()
    for name in ('base', 'failed-receipt'): parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args(); os.umask(0o077); base = args.base.resolve(strict=True)
    foundation.guard(base)
    if (os.getuid(), os.getgid()) != (1001,1001): raise ValueError('Qualified runtime requires 1001:1001')
    verify_pins(Path(__file__).resolve().parent)
    source, data, binding = saved_candidate(base, args.failed_receipt)
    def stopped(signum, frame): raise KeyboardInterrupt('Owner interrupted offline runtime qualification')
    signal.signal(signal.SIGTERM, stopped); signal.signal(signal.SIGINT, stopped)
    with (base/'fbm-coder-19/worker.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        once = base/'coder-tools/coder-60-once'
        try: once.mkdir(mode=0o700)
        except FileExistsError: raise ValueError('CODER-60 already has an attempt; inspect it instead of relaunching') from None
        work = Path(tempfile.mkdtemp(prefix='csv-runtime.', dir=base/'coder-tools'))
        (once/'attempt.json').write_text(json.dumps({'evidence': str(work), 'experiment': 'CODER-60', 'models_evaluated': False}, indent=2)+'\n')
        print('=== CODER-60: offline bounded runtime controls and unchanged CSV replay ===', flush=True)
        print('Evidence:', work, flush=True)
        result = evaluate(base, work, source, data, binding)
        print('Manifest:', work/'manifest.json', flush=True)
        print('Both pauses remain set. No inference, new candidate, worker enablement or production change.', flush=True)
        if not result['passed']: raise SystemExit('CODER-60 FAILED: inspect the offline runtime receipt')
        print('=== CODER-60 PASS: runtime controls qualified; saved candidate remains failed ===', flush=True)


if __name__ == '__main__': main()
