"""CODER-57: one review-guided identity repair; no stage continuation or fresh review."""
import argparse
import difflib
import fcntl
import json
import os
from pathlib import Path
import signal
import tempfile

import aider_adapter as adapter
import compare_aider_reservations as sampler
import install_foundation as foundation
import qualify_aider
import qualify_model_tools as isolation
import qualify_reservation_benchmark as benchmark
import qualify_sampling_comparison as reuse
import reservation_contracts as contracts
import review_guided_identity as repair
import staged_environment as environment
import staged_reservations as stages
from reservation_benchmark import REFERENCE
from source_gate import file_bytes, sha

PROFILE = 'qwen-publisher-v1'


def evaluate(base, work, opening, binding, sequences):
    scripts = Path(__file__).resolve().parent
    harness = work / 'harness'; harness.mkdir()
    for name in [p.name for p in scripts.glob('*.py')] + ['reservation-benchmark/worker.mjs']:
        target = harness / name; target.parent.mkdir(exist_ok=True)
        target.write_bytes((scripts / name).read_bytes())
    script = work / 'aider_adapter.py'; script.write_bytes(Path(adapter.__file__).read_bytes())
    evidence = {'stage': 'review-guided-identity-repair', 'experiment': 'CODER-57', 'passed': False,
        'identity_repair_passed': False, 'full_package_passed': False, 'models_evaluated': False,
        'worker_connected': False, 'automatic_coding_enabled': False, 'opening_binding': binding,
        'max_repair_generations': 1, 'max_new_review_generations': 0, 'max_later_stage_generations': 0,
        'model_sha256': isolation.MODEL_SHA, 'engine': isolation.ENGINE, 'runtime': isolation.NODE,
        'sampling_profile': PROFILE, 'sampling_request': adapter.sampling_settings(PROFILE),
        'scope': 'Known-task identity repair only; no whole-package, unseen-task or worker qualification'}
    controller = None; returned = None
    try:
        reuse.verify_image(json.loads(isolation.docker("image", "inspect", reuse.IMAGE))[0])
        controller = benchmark.Benchmark(base, work)
        for label, seed in (('reference', sequences[0]), ('reference-unrevealed', sequences[1])):
            result = controller.verify(label, controller.gate(label, REFERENCE), seed)
            evidence[label] = result
            if not stages.checks.host_passed(result): raise ValueError('Reference control failed; no model call allowed')
        root = work / 'edits'; benchmark.write_sources(root, opening)
        def author(message, before):
            if any(file_bytes(root, n).decode() != text for n, text in before.items()):
                raise ValueError('Repair input differs from the bound opening snapshot')
            prompt_gate = controller.gate('repair-prompt', {'repair-prompt.txt': message})
            message = file_bytes(prompt_gate.cache, 'repair-prompt.txt').decode()
            client = benchmark.ready_engine(controller, base)
            network = json.loads(isolation.docker('inspect', client))[0]['HostConfig']['NetworkMode']
            if not network.startswith('container:') or network[len('container:'):] not in controller.session.owned:
                raise ValueError('Owned inference namespace not established')
            engine = network[len('container:'):]
            directory = work / 'repair-author'; directory.mkdir()
            path = directory / 'message.txt'; path.write_text(message)
            print('Qwen: one keys.mjs repair using saved identity finding and reproduced host failure', flush=True)
            receipt = qualify_aider.run_adapter(controller.session, reuse.IMAGE, root, directory / 'state', script,
                'repair-author', message=path, engine=engine, sampling_profile=PROFILE, writable_file='keys.mjs')
            effective = sampler.effective_sampling(controller.session, client, directory, adapter.sampling_settings(PROFILE))
            files = {n: file_bytes(root, n).decode() for n in sorted(opening)}
            return files, {'receipt': receipt, 'effective_sampling': effective,
                           'files': {n: sha(text.encode()) for n, text in files.items()}}
        def verify(label, files, seed):
            return controller.verify(label, controller.gate(label, files), seed)
        returned = repair.workflow(author, verify, opening, binding, *sequences, evidence)
    except (Exception, KeyboardInterrupt) as error:
        evidence.update(passed=False, error=str(error)[:1000])
    finally:
        try:
            if controller is not None: controller.close()
            evidence['owned_containers_cleaned'] = True
        except (Exception, KeyboardInterrupt) as error:
            evidence.update(passed=False, cleanup_error=str(error)[:1000])
        response = work / 'repair-author/state/response.json'
        if response.is_file():
            try:
                usage = json.loads(response.read_text()).get('usage', {})
                evidence['models_evaluated'] = type(usage.get('completion_tokens')) is int and usage['completion_tokens'] > 0
            except (ValueError, TypeError): pass
        if returned is not None:
            patch = ''.join(''.join(difflib.unified_diff(opening[n].splitlines(True), returned[n].splitlines(True),
                fromfile='a/' + n, tofile='b/' + n)) for n in sorted(opening))
            (work / 'repair.patch').write_text(patch)
        try:
            foundation.guard(base); reuse.verify_oracle(scripts)
        except (Exception, KeyboardInterrupt) as error:
            evidence.update(passed=False, guard_error=str(error)[:1000])
        evidence['passed'] = (evidence['identity_repair_passed'] is True and evidence['models_evaluated'] is True
                              and evidence.get('owned_containers_cleaned') is True
                              and not any(evidence.get(k) for k in ('error', 'cleanup_error', 'guard_error')))
        evidence['files'] = {str(p.relative_to(work)): sha(p.read_bytes()) for p in work.rglob('*')
                             if p.is_file() and not p.is_symlink()}
        (work / 'manifest.json').write_text(json.dumps(evidence, indent=2) + '\n')
    print('Identity repair checks:', evidence['identity_repair_passed'], flush=True)
    print('Whole package passed:', evidence['full_package_passed'], flush=True)
    for key in ('error', 'cleanup_error', 'guard_error'):
        if evidence.get(key): print(key + ':', evidence[key], flush=True)
    print('Manifest:', work / 'manifest.json', flush=True)
    return evidence


def main():
    parser = argparse.ArgumentParser()
    for name in ('base', 'tool-receipt', 'application-receipt', 'prior-receipt', 'failed-receipt'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args(); os.umask(0o077)
    base = args.base.resolve(strict=True); foundation.guard(base)
    if (os.getuid(), os.getgid()) != (1001, 1001): raise ValueError('Qualified profile requires 1001:1001')
    reuse.verify_oracle(Path(__file__).resolve().parent)
    prior = reuse.verified_prior(base, args.tool_receipt)
    component = environment.qualified_application(base, args.application_receipt)
    if component.get('fixture_count') != 7: raise ValueError('Seven-case scoped component required')
    navigation = contracts.prior_receipt(base, args.prior_receipt)
    opening, binding = repair.load_failed_stage(base, args.failed_receipt, component)
    if binding['sequences'] != tuple(prior['sequences']): raise ValueError('Retained sequence identities differ')
    def stop(signum, frame): raise KeyboardInterrupt('Identity repair interrupted')
    signal.signal(signal.SIGTERM, stop); signal.signal(signal.SIGINT, stop)
    with (base / 'fbm-coder-19/worker.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        once = base / 'coder-tools/coder-57-once'
        try: once.mkdir(mode=0o700)
        except FileExistsError: raise ValueError('CODER-57 already has a recorded attempt; inspect it instead of relaunching') from None
        work = Path(tempfile.mkdtemp(prefix='review-guided-identity.', dir=base / 'coder-tools'))
        (once / 'attempt.json').write_text(json.dumps({'experiment': 'CODER-57', 'evidence': str(work),
            'opening_binding': binding, 'component': component, 'max_repair_generations': 1}, indent=2) + '\n')
        (work / 'prerequisites.json').write_text(json.dumps({'component': component, 'original_comparison': prior,
            'navigation_receipt': navigation, 'opening_binding': binding}, indent=2) + '\n')
        print('=== CODER-57: one separately budgeted reviewer-guided identity repair ===', flush=True)
        print('Evidence:', work, flush=True)
        result = evaluate(base, work, opening, binding, tuple(prior['sequences']))
        print('Both coding pauses remain required. No worker enabled or production change.', flush=True)
        if not result['passed']: raise SystemExit('CODER-57 FAILED: one repair budget ended; inspect saved evidence')
        print('=== CODER-57 PASS: assisted identity repair only; coding model remains unqualified ===', flush=True)


if __name__ == '__main__': main()
