"""CODER-59: fresh CSV task, independent oracle, one bounded development repair."""
import argparse
import difflib
import fcntl
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess as sp
import tempfile

import aider_adapter as adapter
import compare_aider_reservations as sampler
import csv_task as task
import csv_verifier as checks
import install_foundation as foundation
import qualify_aider
import qualify_model_tools as isolation
import qualify_reservation_benchmark as base_runtime
import qualify_sampling_comparison as reuse
import reservation_contracts as contracts
import staged_environment as environment
from reservation_verifier import Protocol
from source_gate import sha, file_bytes

PROFILE = 'qwen-publisher-v1'
PINNED = {'csv_task.py', 'csv_verifier.py', 'csv-benchmark/worker.mjs'}


def verify_pins(scripts):
    pins = json.loads(reuse.read_artifact(scripts, 'csv-pins.json'))
    if set(pins) != PINNED: raise ValueError('Fresh CSV pin inventory differs')
    for name, expected in pins.items():
        if sha(reuse.read_artifact(scripts, name)) != expected: raise ValueError('Fresh CSV oracle/task changed: ' + name)
    return pins


def prior_audit(base, path):
    root = path.parent
    if path.name != 'manifest.json' or not root.is_relative_to(base / 'coder-tools'):
        raise ValueError('Audit receipt is outside coder-tools')
    raw = reuse.read_artifact(root, 'manifest.json'); value = json.loads(raw)
    if (value.get('experiment') != 'CODER-58' or value.get('completed') is not True
            or value.get('audit_controls_passed') is not True or value.get('candidate_identity_passed') is not False
            or value.get('models_evaluated') is not False or value.get('owned_containers_cleaned') is not True
            or value.get('worker_connected') is not False or value.get('automatic_coding_enabled') is not False):
        raise ValueError('Expected the completed CODER-58 saved-candidate rejection')
    expected = {'reference': (True, True), 'original': (False, False), 'saved-repair': (True, False)}
    for name in expected:
        data = reuse.read_artifact(root, name + '/identity-audit.json')
        if sha(data) != value.get('files', {}).get(name + '/identity-audit.json') or json.loads(data) != value['results'][name]:
            raise ValueError('Audit result changed: ' + name)
        report = value['results'][name]
        if (type(report.get('runtime_exit')) is not int or report['runtime_exit'] != 0
                or report.get('historical_fixed_cases', {}).get('passed') is not expected[name][0]
                or report.get('expanded', {}).get('passed') is not expected[name][1]):
            raise ValueError('Audit outcomes differ: ' + name)
    return {'path': str(path), 'sha256': sha(raw)}


def serialized(data): return json.dumps(data, sort_keys=True, ensure_ascii=True).encode()


class CsvRuntime(base_runtime.Benchmark):
    def __init__(self, base, work, datasets):
        self.dataset_hashes = {d['split']: sha(serialized(d)) for d in datasets}
        super().__init__(base, work)
        self.runner = work / 'harness/csv-benchmark/worker.mjs'

    def check(self):
        super().check()
        for split, digest in self.dataset_hashes.items():
            if sha(reuse.read_artifact(self.work, 'cases/' + split + '.json')) != digest:
                raise ValueError('Frozen CSV dataset changed')

    def verify(self, label, gate, data):
        if sha(serialized(data)) != self.dataset_hashes.get(data['split']): raise ValueError('Unexpected CSV dataset')
        directory = self.work / label
        identifier = self.session.create(label, isolation.NODE, ['-i', '--mount',
            f'type=bind,src={gate.cache},dst=/candidate,readonly', '--mount',
            f'type=bind,src={self.runner},dst=/runner.mjs,readonly'],
            ['node', '--experimental-vm-modules', '/runner.mjs', '/candidate'],
            mounts={'/candidate': (str(gate.cache), False), '/runner.mjs': (str(self.runner), False)}, memory=512*1024**2, cpus=2)
        process = None
        try:
            with (directory / 'runtime.log').open('wb') as err:
                process = sp.Popen(['docker', 'start', '--attach', '--interactive', identifier], stdin=sp.PIPE, stdout=sp.PIPE, stderr=err, bufsize=0)
                result = checks.Verifier(Protocol(process, self.session.guard), data).run()
                process.stdin.close(); self.session.wait(process, 15)
            state = json.loads(isolation.docker('inspect', identifier))[0]['State']
            if state['Running'] or state.get('OOMKilled') or state['ExitCode'] != 0: raise ValueError('CSV runtime did not exit cleanly')
            result['runtime_exit'] = 0
        except (ValueError, AssertionError, TimeoutError) as error:
            result = {'passed': False, 'runtime_error': str(error)[:500]}
        finally:
            isolation.docker('stop', '-t', '2', identifier)
            if process is not None and process.poll() is None:
                try: process.wait(timeout=10)
                except sp.TimeoutExpired: process.kill(); process.wait(timeout=5)
        self.session.guard(); (directory / 'host-verification.json').write_text(json.dumps(result, indent=2) + '\n')
        print(label + ': ' + ('passed' if result['passed'] else 'failed'), flush=True)
        return result


def request_review(controller, client, work, files):
    directory = work / 'review'; directory.mkdir()
    messages = task.review_messages(files)
    gate = controller.gate('review-input', {'message-' + str(i) + '.txt': m['content'] for i, m in enumerate(messages)})
    messages = [{**m, 'content': file_bytes(gate.cache, 'message-' + str(i) + '.txt').decode()} for i, m in enumerate(messages)]
    packet = {'model': 'Qwen-Coder-Tools', 'messages': messages, 'temperature': 0, 'seed': 1,
              'max_tokens': 1024, 'stream': False, 'cache_prompt': False, 'response_format': task.review_schema()}
    data = json.dumps(packet).encode()
    if len(data) > 48000: raise ValueError('CSV review context exceeded its bound')
    (directory / 'request.json').write_bytes(data)
    with (directory / 'request.json').open('rb') as inp, (directory / 'response.json').open('wb') as out, (directory / 'http.log').open('wb') as err:
        process = sp.Popen(['docker', 'exec', '-i', client, 'node', '-e', isolation.HTTP, 'post'], stdin=inp, stdout=out, stderr=err)
        try: controller.session.wait(process, 620)
        finally:
            if process.poll() is None: process.kill(); process.wait(timeout=10)
    controller.session.guard()
    if process.returncode != 0: raise ValueError('CSV reviewer transport failed')
    if (directory / 'response.json').stat().st_size > 2*1024**2: raise ValueError('Oversized CSV review response')
    return json.loads((directory / 'response.json').read_text())


def evaluate(base, work, dev, held, evidence):
    scripts = Path(__file__).resolve().parent; controller = None; returned = None; client = None; engine = None
    try:
        reuse.verify_image(json.loads(isolation.docker('image', 'inspect', reuse.IMAGE))[0])
        harness = work / 'harness'; harness.mkdir()
        for name in [p.name for p in scripts.glob('*.py')] + ['reservation-benchmark/worker.mjs', 'csv-benchmark/worker.mjs']:
            target = harness / name; target.parent.mkdir(exist_ok=True); target.write_bytes((scripts / name).read_bytes())
        script = work / 'aider_adapter.py'; script.write_bytes(Path(adapter.__file__).read_bytes())
        controller = CsvRuntime(base, work, (dev, held))
        for label, source, data in (('baseline', task.BASELINE, dev), ('reference', task.REFERENCE, dev), ('reference-holdout', task.REFERENCE, held)):
            report = controller.verify(label, controller.gate(label, source), data); evidence[label] = report
            passed = task.validate_report(report)
            if passed is not (label != 'baseline'): raise ValueError('CSV baseline/reference controls differ; no model call')
        mutations = {
            'mutation-trim': task.REFERENCE['keys.mjs'].replace('return fields;', 'return fields.map(value => value.trim());'),
            'mutation-quote-boundary': task.REFERENCE['keys.mjs'].replace("if (character !== delimiter) throw new Error('garbage after quote');", "if (false) throw new Error('garbage after quote');"),
        }
        for label, source in mutations.items():
            result = controller.verify(label, controller.gate(label, {**task.REFERENCE, 'keys.mjs': source}), dev)
            evidence[label] = result
            if task.validate_report(result): raise ValueError('CSV sentinel mutation survived; no model call')
        root = work / 'edits'; base_runtime.write_sources(root, task.BASELINE)
        def author(number, message, before):
            nonlocal client, engine
            if any(file_bytes(root, n).decode() != text for n, text in before.items()): raise ValueError('CSV author input differs from accepted snapshot')
            controller.gate('input-' + str(number), before)
            prompt_gate = controller.gate('prompt-' + str(number), {'prompt.txt': message})
            message = file_bytes(prompt_gate.cache, 'prompt.txt').decode()
            if client is None:
                client = base_runtime.ready_engine(controller, base)
                network = json.loads(isolation.docker('inspect', client))[0]['HostConfig']['NetworkMode']
                if not network.startswith('container:') or network[len('container:'):] not in controller.session.owned: raise ValueError('Owned engine namespace missing')
                engine = network[len('container:'):]
            directory = work / ('author-' + str(number)); directory.mkdir(); path = directory / 'message.txt'; path.write_text(message)
            print('Qwen CSV author ' + str(number) + ': one completion; keys.mjs only', flush=True)
            receipt = qualify_aider.run_adapter(controller.session, reuse.IMAGE, root, directory / 'state', script,
                'author-' + str(number), message=path, engine=engine, sampling_profile=PROFILE, writable_file='keys.mjs')
            effective = sampler.effective_sampling(controller.session, client, directory, adapter.sampling_settings(PROFILE))
            return {n: file_bytes(root, n).decode() for n in sorted(before)}, {'receipt': receipt, 'effective_sampling': effective}
        def verify(label, source, data): return controller.verify(label, controller.gate(label, source), data)
        def review(source):
            evidence['review_generations_started'] = 1
            print('Qwen CSV review: fresh context; no test feedback or author history', flush=True)
            return request_review(controller, client, work, source)
        returned = task.workflow(author, verify, review, dev, held, evidence)
    except (Exception, KeyboardInterrupt) as error: evidence.update(passed=False, error=str(error)[:1000])
    finally:
        try:
            if controller is not None: controller.close()
            evidence['owned_containers_cleaned'] = True
        except (Exception, KeyboardInterrupt) as error: evidence.update(passed=False, cleanup_error=str(error)[:1000])
        paths = [*work.glob('author-*/state/response.json'), work / 'review/response.json']
        evidence['models_evaluated'] = False
        for path in paths:
            if path.is_file():
                try:
                    tokens = json.loads(path.read_text()).get('usage', {}).get('completion_tokens')
                    if type(tokens) is int and tokens > 0: evidence['models_evaluated'] = True
                except (ValueError, TypeError): pass
        if returned is not None:
            patch = ''.join(''.join(difflib.unified_diff(task.BASELINE[n].splitlines(True), returned[n].splitlines(True), fromfile='a/'+n, tofile='b/'+n)) for n in sorted(returned))
            (work / 'candidate.patch').write_text(patch)
        try: foundation.guard(base); verify_pins(scripts); reuse.verify_oracle(scripts)
        except (Exception, KeyboardInterrupt) as error: evidence.update(passed=False, guard_error=str(error)[:1000])
        evidence['passed'] = (evidence.get('passed') is True and evidence['models_evaluated'] is True
            and evidence.get('owned_containers_cleaned') is True and not any(evidence.get(k) for k in ('error','cleanup_error','guard_error')))
        evidence['files'] = {str(p.relative_to(work)): sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work / 'manifest.json').write_text(json.dumps(evidence, indent=2) + '\n')
    return evidence


def main():
    parser = argparse.ArgumentParser()
    for name in ('base','tool-receipt','application-receipt','prior-receipt','audit-receipt'): parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args(); os.umask(0o077); base = args.base.resolve(strict=True); foundation.guard(base)
    if (os.getuid(), os.getgid()) != (1001,1001): raise ValueError('Qualified runtime requires 1001:1001')
    scripts = Path(__file__).resolve().parent; pins = verify_pins(scripts); reuse.verify_oracle(scripts)
    prior = reuse.verified_prior(base, args.tool_receipt)
    component = environment.qualified_application(base, args.application_receipt)
    if component.get('fixture_count') != 7: raise ValueError('Seven-case scoped receipt required')
    navigation = contracts.prior_receipt(base, args.prior_receipt); audit = prior_audit(base, args.audit_receipt)
    def stop(signum, frame): raise KeyboardInterrupt('Fresh CSV trial interrupted')
    signal.signal(signal.SIGTERM, stop); signal.signal(signal.SIGINT, stop)
    with (base/'fbm-coder-19/worker.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
        once = base/'coder-tools/coder-59-once'
        try: once.mkdir(mode=0o700)
        except FileExistsError: raise ValueError('CODER-59 already has an attempt; inspect it instead of relaunching') from None
        work = Path(tempfile.mkdtemp(prefix='fresh-csv.', dir=base/'coder-tools'))
        dev_seed = secrets.randbits(53); held_seed = secrets.randbits(53)
        if held_seed == dev_seed: raise ValueError('Duplicate random dataset seed; no generation started')
        dev, held = checks.independent_bundles(dev_seed, held_seed)
        (work/'cases').mkdir()
        for data in (dev,held): (work/'cases'/ (data['split']+'.json')).write_bytes(serialized(data))
        evidence = {'experiment':'CODER-59','stage':'fresh-synthetic-csv','passed':False,'models_evaluated':False,
            'worker_connected':False,'automatic_coding_enabled':False,'component':component,'original_tool':prior,
            'navigation':navigation,'prior_audit':audit,'task_pins':pins,'sampling_profile':PROFILE,
            'max_author_generations':2,'max_feedback_repairs':1,'max_review_generations':1,
            'model_sha256':isolation.MODEL_SHA,'engine':isolation.ENGINE,'runtime':isolation.NODE,
            'dataset_ids':{d['split']:sorted(checks.input_ids(d)) for d in (dev,held)},
            'scope':'Fresh synthetic CSV task; same-model review; not repository or broad worker qualification'}
        (once/'attempt.json').write_text(json.dumps({'evidence':str(work),'experiment':'CODER-59','max_author_generations':2,'max_review_generations':1},indent=2)+'\n')
        print('=== CODER-59: fresh CSV evaluation; first attempt and bounded repair recorded separately ===',flush=True)
        print('Evidence:',work,flush=True)
        result = evaluate(base,work,dev,held,evidence)
        print('First-attempt development pass:',result.get('first_attempt_development_passed'),flush=True)
        print('Repair used:',result.get('repair_used'),flush=True)
        print('Holdout pass:',result.get('holdout',{}).get('passed'),flush=True)
        print('Review:',result.get('review',{}).get('disposition'),flush=True)
        for key in ('error','cleanup_error','guard_error'):
            if result.get(key): print(key+':',result[key],flush=True)
        print('Manifest:',work/'manifest.json',flush=True)
        print('Both coding pauses remain required. No worker enabled or production change.',flush=True)
        if not result['passed']: raise SystemExit('CODER-59 FAILED: fixed budget ended; inspect saved evidence')
        print('=== CODER-59 PASS: one fresh synthetic task; repository/repeated-run acceptance remains open ===',flush=True)


if __name__ == '__main__': main()
