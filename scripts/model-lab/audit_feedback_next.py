"""CODER-73: replay saved repairs and probe NUL identity collisions without inference."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import tempfile

import repair_next as prior
from reservation_verifier import Protocol

acquisition, reuse, isolation, benchmark = prior.acquisition, prior.reuse, prior.isolation, prior.benchmark
sha = prior.sha
PATH = 'coder-tools/next-feedback.vdu_8d6s/manifest.json'
SHA = 'fa76bf163da5a0c3455b22eeb6c58089b234c38246f61ad405f4a10553b572a6'
EXPECTED = ({'conservation'}, {'rollback_interleaving'})
PAIRS = ({'owner': 'a\x00b', 'requestId': 'c'}, {'owner': 'a', 'requestId': 'b\x00c'})


def failures(result):
    prior.complete_report(result)
    return {g['name'] for g in result['groups'] if not g['passed']}


def bind_saved(base):
    raw = reuse.read_artifact(base, PATH)
    if sha(raw) != SHA:
        raise ValueError('Saved CODER-72 receipt changed')
    value = json.loads(raw)
    required = {'stage':'coder-next-feedback-repair-72', 'passed':False, 'models_evaluated':True,
        'owned_containers_cleaned':True, 'task_checks_passed':False, 'assisted_development':True,
        'repair_generations_started':2, 'max_repair_generations':2, 'max_review_generations':0,
        'status':'blocked', 'original_first_attempt_passed':False, 'unseen_task_qualified':False}
    if (any(type(value.get(k)) is not type(v) or value.get(k) != v for k,v in required.items())
            or any(value.get(k) for k in ('error_type','cleanup_error_type','guard_error_type'))
            or value.get('stop_reason') != 'Two-repair development budget ended'
            or len(value.get('repairs', [])) != 2
            or 'held_sequence' in value or 'expanded_identity' in value):
        raise ValueError('Expected the completed two-repair failed development result')
    _, seeds, checkpoint = prior.bind_checkpoint(base)
    if value.get('checkpoint') != checkpoint or failures(value['opening']) != prior.FAILURES:
        raise ValueError('Opening checkpoint lineage differs')
    root = (base/PATH).parent
    def read(name):
        data = reuse.read_artifact(root, name)
        if sha(data) != value.get('files', {}).get(name):
            raise ValueError('Saved repair artifact changed')
        return data
    if json.loads(read('opening/host-verification.json')) != value['opening']:
        raise ValueError('Opening runtime report differs')
    candidates = []
    for number, expected in enumerate(EXPECTED, 1):
        repair = value['repairs'][number-1]
        if (repair.get('number') != number or failures(repair['development']) != expected
                or json.loads(read(f'repair-{number}/host-verification.json')) != repair['development']):
            raise ValueError('Saved nine-group repair result differs')
        files = {n:read(f'candidate-{number}/'+n).decode() for n in sorted(prior.contracts.NAMES)}
        raw_response = read(f'author-{number}/response.json')
        response = json.loads(raw_response)
        metadata = repair['author']
        if (prior.contracts.candidate(response) != files
                or metadata.get('response_sha256') != sha(raw_response)
                or metadata.get('request_sha256') != sha(read(f'author-{number}/request.json'))
                or metadata.get('usage') != response.get('usage')):
            raise ValueError('Saved source and model transport differ')
        prior.validate_packet(json.loads(read(f'author-{number}/request.json')))
        slots = json.loads(read(f'author-{number}/sampling-slots.json'))
        prior.previous.previous.sampler.verify_sampling_slots(slots, prior.previous.sampling())
        candidates.append(files)
    return candidates, seeds[0], {'path':str(base/PATH), 'sha256':SHA, 'checkpoint':checkpoint,
        'source_sha256':[{n:sha(t.encode()) for n,t in c.items()} for c in candidates]}


def nul_probe(protocol):
    protocol.call('reset', stock={'tea':20,'coffee':20}, mode='immediate')
    keys = [protocol.call('key', **pair) for pair in PAIRS]
    if any(type(k) is not str for k in keys):
        raise ValueError('Expected string keys for this saved-source diagnostic')
    return {'completed':True, 'distinct_inputs':True, 'collision':keys[0] == keys[1],
        'pairs':list(PAIRS), 'keys':keys,
        'scope':'Two disclosed diagnostic inputs; not a proof of injectivity'}


class SavedAudit(prior.RepairBenchmark):
    def __init__(self, base, work):
        super().__init__(base, work)
        self.session.owner = 'coder-next-73'
        self.session.label = 'bmc.owner=coder-next-73'
        self.session.prefix = 'bmc-coder-next-73-' + work.name.rsplit('.',1)[-1]

    def probe(self, label, gate):
        directory = self.work/label
        identifier = self.session.create(label, isolation.NODE, ['-i','--mount',
            f'type=bind,src={gate.cache},dst=/candidate,readonly','--mount',
            f'type=bind,src={self.runner},dst=/runner.mjs,readonly'],
            ['node','--experimental-vm-modules','/runner.mjs','/candidate'],
            mounts={'/candidate':(str(gate.cache),False),'/runner.mjs':(str(self.runner),False)},
            memory=512*1024**2, cpus=2)
        process = None
        try:
            with (directory/'runtime.log').open('wb') as err:
                process = sp.Popen(['docker','start','--attach','--interactive',identifier],
                    stdin=sp.PIPE,stdout=sp.PIPE,stderr=err,bufsize=0)
                result = nul_probe(Protocol(process,self.session.guard))
                process.stdin.close()
                self.session.wait(process,15)
            state = json.loads(isolation.docker('inspect',identifier))[0]['State']
            if state['Running'] or state.get('OOMKilled') or state['ExitCode'] != 0:
                raise ValueError('Diagnostic runtime did not exit cleanly')
        finally:
            isolation.docker('stop','-t','2',identifier)
            if process is not None and process.poll() is None:
                try:process.wait(timeout=10)
                except sp.TimeoutExpired:process.kill();process.wait(timeout=5)
        self.session.guard()
        (directory/'nul-probe.json').write_text(json.dumps(result,indent=2)+'\n')
        print(label+': collision='+str(result['collision']),flush=True)
        return result


def replay(controller, candidates, seed, report):
    reference = prior.previous.previous.REFERENCE
    report['reference'] = controller.verify('reference',controller.gate('reference',reference),seed)
    if failures(report['reference']):
        raise ValueError('Unchanged trusted reference control failed')
    report['reference_nul'] = controller.probe('reference-nul',controller.gate('reference-nul',reference))
    if report['reference_nul'].get('collision') is not False:
        raise ValueError('Reference NUL control failed')
    report['repairs'] = []
    for number, files in enumerate(candidates,1):
        label = f'replay-{number}'
        result = controller.verify(label,controller.gate(label,files),seed)
        entry = {'number':number,'development':result}
        report['repairs'].append(entry)
        if failures(result) != EXPECTED[number-1]:
            raise ValueError('Saved development failure did not reproduce')
        label = f'nul-{number}'
        entry['nul_probe'] = controller.probe(label,controller.gate(label,files))
        if entry['nul_probe'].get('collision') is not True:
            raise ValueError('Predicted saved-key collision did not reproduce')
    report.update(completed=True, diagnostic_verified=True)


def evaluate(base,work,candidates,seed,binding):
    scripts = Path(benchmark.__file__).resolve().parent
    harness = work/'harness';harness.mkdir()
    for name in [p.name for p in scripts.glob('*.py')]+['reservation-benchmark/worker.mjs']:
        target=harness/name;target.parent.mkdir(exist_ok=True);target.write_bytes((scripts/name).read_bytes())
    report = {'stage':'coder-next-saved-audit-73','passed':False,'completed':False,
        'models_evaluated':False,'model_generations':0,'model_qualified':False,
        'candidate_qualified':False,'automatic_coding_enabled':False,'production_services_changed':False,
        'saved_binding':binding,'scope':'Offline diagnostic replay; original failed model results remain unchanged'}
    controller = None
    try:
        controller = SavedAudit(base,work)
        original = controller.session.source_guard
        def guard():
            acquisition.guard(base,base/'models');original()
        controller.session.source_guard=guard
        replay(controller,candidates,seed,report)
    except BaseException as error:
        report['error_type']=type(error).__name__
    finally:
        try:
            if controller is not None:controller.close()
            report['owned_containers_cleaned']=True
        except BaseException as error:
            report['owned_containers_cleaned']=False;report['cleanup_error_type']=type(error).__name__
        try:
            acquisition.guard(base,base/'models');reuse.verify_oracle(scripts)
            if bind_saved(base) != (candidates,seed,binding):
                raise ValueError('Saved input changed during audit')
        except BaseException as error:report['guard_error_type']=type(error).__name__
        report['passed'] = (report.get('diagnostic_verified') is True and report['owned_containers_cleaned'] is True
            and not any(k in report for k in ('error_type','cleanup_error_type','guard_error_type')))
        if not report['passed']:report['completed']=False
        report['files']={str(p.relative_to(work)):sha(p.read_bytes()) for p in work.rglob('*')
            if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
        print('Manifest:',work/'manifest.json',flush=True)
        print('Offline diagnostic verified:',report['passed'],flush=True)
        print('No inference or candidate edit. Both pauses remain required.',flush=True)
    return report


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--base',required=True,type=Path)
    base=parser.parse_args().base.absolute()
    acquisition.guard(base,base/'models')
    candidates,seed,binding=bind_saved(base)
    reuse.verify_oracle(Path(benchmark.__file__).resolve().parent)
    with os.fdopen(acquisition.private_open(base/'fbm-coder-19/worker.lock',os.O_RDWR|os.O_CREAT),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (base/'coder-tools/coder-73-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='next-saved-audit.',dir=base/'coder-tools'))
            marker.write(str(work)+'\n')
        print('=== CODER-73: saved candidate replay and NUL probe; no inference ===',flush=True)
        print('Evidence:',work,flush=True)
        if evaluate(base,work,candidates,seed,binding)['passed'] is not True:raise SystemExit(1)


if __name__=='__main__':
    def stopped(*_):raise InterruptedError('Saved-source audit interrupted')
    signal.signal(signal.SIGTERM,stopped)
    main()
