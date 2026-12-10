"""CODER-82: offline syntax, unchanged-source and phase diagnostics; no model or new repair."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import tempfile
import qualify_coding_episode as old
from episode_diagnostics import Trace, DiagnosticStop, require_changed, syntax_reply, runtime_category

ROOT = Path(__file__).resolve().parent
RECEIPT = 'coder-tools/native-coding-episode.da_71p24/manifest.json'
RECEIPT_SHA = '12a8e1acd68162951774825c9a2c10dfa930bc1042a571bbb958d7cfbc8f8dcd'
SOURCE_SHA = 'fbc684271eebc4d17fa77b068cd8d58d0a53511ec45f85ea2dd3c43c44015a94'


def bind_saved(base):
    raw = old.reuse.read_artifact(base, RECEIPT)
    if old.sha(raw) != RECEIPT_SHA: raise ValueError('Exact failed episode receipt differs')
    r = json.loads(raw); root = (base / RECEIPT).parent
    required = {'stage':'bounded-native-coding-80-81','passed':False,'submit_gateway_qualified':True,
        'episode_completed':False,'models_evaluated':True,'owned_containers_cleaned':True,
        'submissions_started':1,'repairs_used':0,'model_requests_started':5,'error_type':'ValueError'}
    if any(type(r.get(k)) is not type(v) or r.get(k) != v for k,v in required.items()):
        raise ValueError('Unexpected historical episode result')
    if r.get('cleanup_error_type') or r.get('guard_error_type') or r['source_sha256'] != old.snapshot():
        raise ValueError('Historical cleanup or code lineage differs')
    def read(name):
        data = old.reuse.read_artifact(root, name)
        if old.sha(data) != r['files'].get(name): raise ValueError('Historical artifact hash differs')
        return data
    sources=[]
    for n in (2,4):
        choice=json.loads(read(f'turn-{n}/response.json'))['choices'][0]
        calls=choice['message']['tool_calls']
        if choice['finish_reason']!='tool_calls' or len(calls)!=1 or calls[0]['function']['name']!='submit_candidate':
            raise ValueError('Expected historical native submission')
        args=json.loads(calls[0]['function']['arguments'],object_pairs_hook=old.prior.contracts.unique)
        if set(args)!={'parent_snapshot_id','source'}: raise ValueError('Unexpected submission fields')
        sources.append(args['source'])
    if sources[0]!=sources[1] or old.sha(sources[0].encode())!=SOURCE_SHA:
        raise ValueError('Expected byte-identical failed repair')
    read('test-run-5/runtime.log'); host=json.loads(read('test-run-5/host-verification.json'))
    if host.get('passed') is not False or host.get('runtime_error')!='Candidate runtime exited':
        raise ValueError('Expected historical runtime failure')
    return sources[0], {'receipt_sha256':RECEIPT_SHA,'source_sha256':SOURCE_SHA,'repair_unchanged':True}


class Benchmark(old.EpisodeBenchmark):
    def __init__(self,base,work):
        super().__init__(base,work)
        self.session.owner='coder-diagnostics-82';self.session.label='bmc.owner=coder-diagnostics-82'
        self.session.prefix='bmc-coder-diagnostics-82-'+work.name.rsplit('.',1)[-1]
        self.diagnostic=work/'syntax-diagnostic.mjs';self.diagnostic.write_bytes((ROOT/'syntax-diagnostic.mjs').read_bytes())
    def parse(self,label,gate,source):
        gate.current();gate.verify_copy();self.session.guard()
        identifier=self.session.create(label,old.isolation.NODE,
            ['--mount',f'type=bind,src={gate.cache},dst=/candidate,readonly','--mount',f'type=bind,src={self.diagnostic},dst=/diagnostic.mjs,readonly'],
            ['node','--max-old-space-size=128','--experimental-vm-modules','/diagnostic.mjs'],
            memory=256*1024**2,cpus=1,mounts={'/candidate':(str(gate.cache),False),'/diagnostic.mjs':(str(self.diagnostic),False)})
        with (self.work/(label+'.stdout')).open('wb') as out,(self.work/(label+'.stderr')).open('wb') as err:
            process=sp.Popen(['docker','start','--attach',identifier],stdout=out,stderr=err)
            try:self.session.wait(process,20)
            finally:
                old.isolation.docker('stop','-t','2',identifier)
                if process.poll() is None:process.kill();process.wait(timeout=5)
        state=json.loads(old.isolation.docker('inspect',identifier))[0]['State']
        if state['Running'] or state.get('OOMKilled') or state['ExitCode']!=0:raise ValueError('Diagnostic runtime failed')
        gate.current();gate.verify_copy();self.session.guard()
        return syntax_reply((self.work/(label+'.stdout')).read_bytes(),source)


def evaluate(base,work):
    report={'stage':'offline-episode-diagnostics-82','passed':False,'models_evaluated':False,'model_requests_started':0,
        'candidate_qualified':False,'automatic_coding_enabled':False,'production_services_changed':False,
        'historical_attempt_changed':False,'diagnostic_profile_qualified':False,'actual_parse_executions':0}
    trace=Trace(report);controller=None
    names=('episode_diagnostics.py','syntax-diagnostic.mjs','qualify_episode_diagnostics.py')
    frozen={n:old.sha((ROOT/n).read_bytes()) for n in names}
    try:
        with trace.phase('bind_evidence'):source,binding=bind_saved(base);report['historical_binding']=binding
        (work/'harness').mkdir()
        (work/'cache-worker.mjs').write_bytes((ROOT/'cache-worker.mjs').read_bytes())
        controller=Benchmark(base,work);original=controller.session.source_guard
        def guard():
            old.acquisition.guard(base,base/'models');original()
            if frozen!={n:old.sha((ROOT/n).read_bytes()) for n in names} or old.sha(controller.diagnostic.read_bytes())!=frozen['syntax-diagnostic.mjs']:
                raise ValueError('Diagnostic code changed')
        controller.session.source_guard=guard
        cases=[('reference',old.task.REFERENCE,'none'),('saved-duplicate',source,'duplicate_binding'),
            ('unexpected-token','export class FreshCache {\n','syntax_error'),
            ('never-evaluate','throw new Error("DO_NOT_RELEASE"); while(true) {}','none'),
            ('missing-api','new MissingAPI();','none'),
            ('spoof-log','console.error("SyntaxError: SECRET_SENTINEL");','none')]
        report['results']=[]
        with trace.phase('syntax_preflight'):
            for label,text,expected in cases:
                gate=controller.gate(label,{old.task.NAME:text});result=controller.parse(label,gate,text)
                report['actual_parse_executions']+=1
                if result['category']!=expected:raise ValueError('Syntax control differs')
                report['results'].append({'label':label,'diagnostic':result})
        probe={};probe_trace=Trace(probe)
        try:
            with probe_trace.phase('validate_submission',turn=5,submission=2):require_changed(source,source)
        except DiagnosticStop:pass
        else:raise ValueError('No-op diagnostic was not rejected')
        if probe['failure']!={'phase':'validate_submission','turn':5,'submission':2,'code':'unchanged_source'}:
            raise ValueError('Failure phase differs')
        report['unchanged_submission_control']=probe
        report['runtime_categories']={
            'deadline':runtime_category(timed_out=True),'oom':runtime_category(oom_killed=True,exit_code=137),
            'signal':runtime_category(exit_code=-9),'nonzero':runtime_category(exit_code=1),
            'unknown':runtime_category(),'zero':runtime_category(exit_code=0)}
        report['runtime_categories_scope']='trusted observation fixtures only; no live OOM/timeout induced here'
        report['diagnostic_profile_qualified']=True
    except BaseException as error:report['error_type']=type(error).__name__
    finally:
        try:
            with trace.phase('cleanup'):
                if controller is not None:controller.close()
                report['owned_containers_cleaned']=True
        except BaseException as error:report['owned_containers_cleaned']=False;report['cleanup_error_type']=type(error).__name__
        try:
            with trace.phase('final_guards'):
                old.acquisition.guard(base,base/'models');bind_saved(base)
                if frozen!={n:old.sha((ROOT/n).read_bytes()) for n in names}:raise ValueError('Final code mismatch')
                for gate in getattr(controller,'gates',[]):gate.current()
        except BaseException as error:report['guard_error_type']=type(error).__name__
        report['passed']=report['diagnostic_profile_qualified'] and report.get('owned_containers_cleaned') is True and not any(k in report for k in ('error_type','cleanup_error_type','guard_error_type'))
        report['source_sha256']=frozen
        report['files']={str(p.relative_to(work)):old.sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
        print('Manifest:',work/'manifest.json',flush=True);print('Offline diagnostics passed:',report['passed'],flush=True)
    return report


def main():
    os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);base=p.parse_args().base.absolute()
    old.acquisition.guard(base,base/'models');bind_saved(base)
    with os.fdopen(old.acquisition.private_open(base/'fbm-coder-19/worker.lock',os.O_RDWR|os.O_CREAT),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (base/'coder-tools/coder-82-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='episode-diagnostics.',dir=base/'coder-tools'));marker.write(str(work)+'\n')
        print('=== CODER-82: offline diagnostic bundle; no inference or candidate edits ===',flush=True)
        print('Evidence:',work,flush=True)
        if not evaluate(base,work)['passed']:raise SystemExit(1)


if __name__=='__main__':
    def stopped(*_):raise InterruptedError('Diagnostic qualification interrupted')
    signal.signal(signal.SIGTERM,stopped);main()
