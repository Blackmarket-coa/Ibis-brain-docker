"""CODER-64: fresh escaped-record task with the qualified explicit runtime."""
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
import escaped_task as task
import escaped_verifier as checks
import install_foundation as foundation
import qualify_aider
import qualify_model_tools as isolation
import qualify_reservation_benchmark as base_runtime
import qualify_sampling_comparison as reuse
import reservation_contracts as contracts
import staged_environment as environment
from escaped_runtime import EscapedRuntime
import record_runtime
import qualify_record_runtime as component63
from source_gate import sha, file_bytes

PROFILE = 'qwen-publisher-v1'
PINNED = {'escaped_task.py','escaped_verifier.py','escaped_runtime.py','qualify_fresh_escaped.py'}
EXPECTED_RUNTIME_SHA = 'd90476be752f098a7cc4963ff791b8565a02ee77fd9e1fe4e5cefd81d50741b7'


def verify_pins(scripts):
    pins=json.loads(reuse.read_artifact(scripts,'escaped-pins.json'))
    if set(pins)!=PINNED:raise ValueError('Escaped pin inventory differs')
    for name,expected in pins.items():
        if sha(reuse.read_artifact(scripts,name))!=expected:raise ValueError('Escaped source changed')
    component63.verify_pins(scripts)
    old=(scripts/'record_runtime.py').read_text().split('    def verify(self,label,gate,data):',1)[1]
    new=(scripts/'escaped_runtime.py').read_text().split('    def verify(self,label,gate,data):',1)[1]
    if old!=new:raise ValueError('Qualified record execution transaction changed')
    return pins


def bound_runtime(base,path):
    root=path.parent
    if path.name!='manifest.json' or not root.is_relative_to(base/'coder-tools'):
        raise ValueError('Expected saved coder-tools runtime receipt')
    raw=reuse.read_artifact(root,'manifest.json')
    if sha(raw)!=EXPECTED_RUNTIME_SHA:raise ValueError('CODER-63 manifest hash differs from owner receipt')
    value=json.loads(raw)
    required={'experiment':'CODER-63','passed':True,'component_qualified':True,'models_evaluated':False,
        'worker_connected':False,'automatic_coding_enabled':False,'installed_runtime_changed':False,
        'candidate_accepted':False,'owned_containers_cleaned':True}
    if any(type(value.get(k)) is not type(v) or value.get(k)!=v for k,v in required.items()) or any(value.get(k) for k in ('error','cleanup_error','guard_error')):
        raise ValueError('Expected successful offline CODER-63 component receipt')
    binding={'path':str(path),'files':{'manifest.json':sha(raw)},'prior_audit':value['prior_audit']}
    def read(name):
        data=reuse.read_artifact(root,name)
        if sha(data)!=value.get('files',{}).get(name):raise ValueError('Qualified component evidence changed')
        binding['files'][name]=sha(data);return data
    fixtures=component63.fixtures()
    if set(value.get('results',{}))!={n for n,_,_,_ in fixtures}:raise ValueError('Qualified runtime controls differ')
    for label,_,expectation,categories in fixtures:
        report=json.loads(read(label+'/host-verification.json'))
        if report!=value['results'][label]:raise ValueError('Qualified control report differs')
        component63.validate_fixture(report,expectation,categories)
        caps=json.loads(read(label+'/capabilities.json'));record_runtime.validate_capabilities(caps)
        before=json.loads(read(label+'/state-before-stop.json'));after=json.loads(read(label+'/state-after-stop.json'))
        if report.get('runtime_state')!=before or after.get('Running') is not False or type(after.get('ExitCode')) is not int:
            raise ValueError('Qualified runtime state differs')
        if component63.CANARY.encode() in read(label+'/runtime.log'):raise ValueError('Qualified exception redaction differs')
    contract=read('public-runtime-contract.txt').decode()
    if sha(contract.encode())!=value.get('public_contract_sha256'):raise ValueError('Qualified public contract differs')
    for name in ('record_runtime.py','record-runtime/worker.mjs','qualify_record_runtime.py'):
        if sha(read('harness/'+name))!=sha((Path(__file__).parent/name).read_bytes()):raise ValueError('Qualified runtime implementation differs')
    bound_current(binding)
    return binding


def bound_current(binding):
    for name,digest in binding['files'].items():
        if sha(reuse.read_artifact(Path(binding['path']).parent,name))!=digest:raise ValueError('Qualified component evidence changed')
    component63.unchanged(binding['prior_audit'])


def serialized(data): return json.dumps(data, sort_keys=True, ensure_ascii=True).encode()


def request_review(controller, client, work, files):
    directory = work / 'review'; directory.mkdir()
    messages = task.review_messages(files)
    gate = controller.gate('review-input', {'message-' + str(i) + '.txt': m['content'] for i, m in enumerate(messages)})
    messages = [{**m, 'content': file_bytes(gate.cache, 'message-' + str(i) + '.txt').decode()} for i, m in enumerate(messages)]
    packet = {'model': 'Qwen-Coder-Tools', 'messages': messages, 'temperature': 0, 'seed': 1,
              'max_tokens': 1024, 'stream': False, 'cache_prompt': False, 'response_format': task.review_schema()}
    data = json.dumps(packet).encode()
    if len(data) > 48000: raise ValueError('escaped-record review context exceeded its bound')
    (directory / 'request.json').write_bytes(data)
    with (directory / 'request.json').open('rb') as inp, (directory / 'response.json').open('wb') as out, (directory / 'http.log').open('wb') as err:
        process = sp.Popen(['docker', 'exec', '-i', client, 'node', '-e', isolation.HTTP, 'post'], stdin=inp, stdout=out, stderr=err)
        try: controller.session.wait(process, 620)
        finally:
            if process.poll() is None: process.kill(); process.wait(timeout=10)
    controller.session.guard()
    if process.returncode != 0: raise ValueError('escaped-record reviewer transport failed')
    if (directory / 'response.json').stat().st_size > 2*1024**2: raise ValueError('Oversized escaped-record review response')
    return json.loads((directory / 'response.json').read_text())


def evaluate(base, work, dev, held, evidence):
    scripts = Path(__file__).resolve().parent; controller = None; returned = None; client = None; engine = None
    try:
        reuse.verify_image(json.loads(isolation.docker('image', 'inspect', reuse.IMAGE))[0])
        harness = work / 'harness'; harness.mkdir()
        for name in [p.name for p in scripts.glob('*.py')] + ['reservation-benchmark/worker.mjs', 'record-runtime/worker.mjs']:
            target = harness / name; target.parent.mkdir(exist_ok=True); target.write_bytes((scripts / name).read_bytes())
        script = work / 'aider_adapter.py'; script.write_bytes(Path(adapter.__file__).read_bytes())
        controller = EscapedRuntime(base, work, (dev, held))
        for label, source, data in (('baseline', task.BASELINE, dev), ('reference', task.REFERENCE, dev), ('reference-holdout', task.REFERENCE, held)):
            report = controller.verify(label, controller.gate(label, source), data); evidence[label] = report
            passed = task.validate_report(report)
            if passed is not (label != 'baseline'): raise ValueError('escaped-record baseline/reference controls differ; no model call')
        frame=json.loads(reuse.read_artifact(work,'reference/capabilities.json'))
        evidence['runtime_contract']=record_runtime.public_contract(frame)
        mutations = {
            'mutation-trim': task.REFERENCE['keys.mjs'].replace('return fields;', 'return fields.map(v => v.trim());'),
            'mutation-empty': task.REFERENCE['keys.mjs'].replace('return fields;', 'return fields.filter(v => v.length);'),
        }
        for label, source in mutations.items():
            result = controller.verify(label, controller.gate(label, {**task.REFERENCE, 'keys.mjs': source}), dev)
            evidence[label] = result
            if task.validate_report(result): raise ValueError('Escaped sentinel mutation survived; no model call')
        root = work / 'edits'; base_runtime.write_sources(root, task.BASELINE)
        def author(number, message, before):
            nonlocal client, engine
            if any(file_bytes(root, n).decode() != text for n, text in before.items()): raise ValueError('escaped-record author input differs from accepted snapshot')
            controller.gate('input-' + str(number), before)
            prompt_gate = controller.gate('prompt-' + str(number), {'prompt.txt': message})
            message = file_bytes(prompt_gate.cache, 'prompt.txt').decode()
            if client is None:
                client = base_runtime.ready_engine(controller, base)
                network = json.loads(isolation.docker('inspect', client))[0]['HostConfig']['NetworkMode']
                if not network.startswith('container:') or network[len('container:'):] not in controller.session.owned: raise ValueError('Owned engine namespace missing')
                engine = network[len('container:'):]
            directory = work / ('author-' + str(number)); directory.mkdir(); path = directory / 'message.txt'; path.write_text(message)
            print('Qwen escaped-record author ' + str(number) + ': one completion; keys.mjs only', flush=True)
            receipt = qualify_aider.run_adapter(controller.session, reuse.IMAGE, root, directory / 'state', script,
                'author-' + str(number), message=path, engine=engine, sampling_profile=PROFILE, writable_file='keys.mjs')
            effective = sampler.effective_sampling(controller.session, client, directory, adapter.sampling_settings(PROFILE))
            return {n: file_bytes(root, n).decode() for n in sorted(before)}, {'receipt': receipt, 'effective_sampling': effective}
        def verify(label, source, data):
            gate = controller.gate(label, source)
            patch = ''.join(''.join(difflib.unified_diff(task.BASELINE[n].splitlines(True), source[n].splitlines(True), fromfile='a/'+n, tofile='b/'+n)) for n in sorted(source))
            (work/label/'candidate.patch').write_text(patch)
            return controller.verify(label, gate, data)
        def review(source):
            evidence['review_generations_started'] = 1
            print('Qwen escaped-record review: fresh context; no test feedback or author history', flush=True)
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
        try: foundation.guard(base); verify_pins(scripts); reuse.verify_oracle(scripts); bound_current(evidence['runtime_component'])
        except (Exception, KeyboardInterrupt) as error: evidence.update(passed=False, guard_error=str(error)[:1000])
        evidence['passed'] = (evidence.get('passed') is True and evidence['models_evaluated'] is True
            and evidence.get('owned_containers_cleaned') is True and not any(evidence.get(k) for k in ('error','cleanup_error','guard_error')))
        evidence['files'] = {str(p.relative_to(work)): sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work / 'manifest.json').write_text(json.dumps(evidence, indent=2) + '\n')
    return evidence


def main():
    parser = argparse.ArgumentParser()
    for name in ('base','tool-receipt','application-receipt','prior-receipt','runtime-receipt'): parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args(); os.umask(0o077); base = args.base.resolve(strict=True); foundation.guard(base)
    if (os.getuid(), os.getgid()) != (1001,1001): raise ValueError('Qualified runtime requires 1001:1001')
    scripts = Path(__file__).resolve().parent; pins = verify_pins(scripts); reuse.verify_oracle(scripts)
    prior = reuse.verified_prior(base, args.tool_receipt)
    component = environment.qualified_application(base, args.application_receipt)
    if component.get('fixture_count') != 7: raise ValueError('Seven-case scoped receipt required')
    navigation = contracts.prior_receipt(base, args.prior_receipt); runtime_component = bound_runtime(base, args.runtime_receipt)
    def stop(signum, frame): raise KeyboardInterrupt('Fresh escaped-record trial interrupted')
    signal.signal(signal.SIGTERM, stop); signal.signal(signal.SIGINT, stop)
    with (base/'fbm-coder-19/worker.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
        once = base/'coder-tools/coder-64-once'
        try: once.mkdir(mode=0o700)
        except FileExistsError: raise ValueError('CODER-64 already has an attempt; inspect it instead of relaunching') from None
        work = Path(tempfile.mkdtemp(prefix='fresh-escaped.', dir=base/'coder-tools'))
        dev_seed = secrets.randbits(53); held_seed = secrets.randbits(53)
        if held_seed == dev_seed: raise ValueError('Duplicate random dataset seed; no generation started')
        dev, held = checks.independent_bundles(dev_seed, held_seed)
        (work/'cases').mkdir()
        for data in (dev,held): (work/'cases'/ (data['split']+'.json')).write_bytes(serialized(data))
        evidence = {'experiment':'CODER-64','stage':'fresh-synthetic-escaped-record','passed':False,'models_evaluated':False,
            'worker_connected':False,'automatic_coding_enabled':False,'component':component,'original_tool':prior,
            'navigation':navigation,'runtime_component':runtime_component,'task_pins':pins,'sampling_profile':PROFILE,
            'max_author_generations':2,'max_feedback_repairs':1,'max_review_generations':1,
            'model_sha256':isolation.MODEL_SHA,'engine':isolation.ENGINE,'runtime':isolation.NODE,
            'dataset_ids':{d['split']:sorted(checks.input_ids(d)) for d in (dev,held)},
            'scope':'Fresh synthetic escaped-record task; same-model review; not repository or broad worker qualification'}
        (once/'attempt.json').write_text(json.dumps({'evidence':str(work),'experiment':'CODER-64','max_author_generations':2,'max_review_generations':1},indent=2)+'\n')
        print('=== CODER-64: fresh escaped-record evaluation; first attempt and bounded repair recorded separately ===',flush=True)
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
        if not result['passed']: raise SystemExit('CODER-64 FAILED: fixed budget ended; inspect saved evidence')
        print('=== CODER-64 PASS: one fresh synthetic task; repository/repeated-run acceptance remains open ===',flush=True)


if __name__ == '__main__': main()
