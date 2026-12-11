"""CODER-89: offline exact saved-candidate syntax evidence, no model call or source repair."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import tempfile
import qualify_snapshot_episode as previous
import qualify_episode_diagnostics as component
from episode_diagnostics import Trace
from syntax_evidence import evidence_reply

old=previous.old;ROOT=Path(__file__).resolve().parent
PATH='coder-tools/snapshot-native-episode.836o6h8t/manifest.json'
SHA='b29c269762ba759abb9bccb0599a8c93ed6951e3e2413cad91f2ab0d7d9d7c77'
HASHES=['fbc684271eebc4d17fa77b068cd8d58d0a53511ec45f85ea2dd3c43c44015a94',
    'f3ea61c7fcde277ed8594484ff20b3a1bbabaee4add493c12f99257fc4d79a89',
    '810ba4c45e489aa12b1a0625c0fd08797bcfb3a9bec3ca36325f0f4100d4ad40']


def bind_saved(base):
    raw=old.reuse.read_artifact(base,PATH)
    if old.sha(raw)!=SHA:raise ValueError('Exact failed two-submission receipt differs')
    r=json.loads(raw);root=(base/PATH).parent;prior,_=previous.bind_failed(base)
    required={'stage':'snapshot-bound-native-continuation-87-88','passed':False,'snapshot_schema_controls_passed':True,
        'episode_completed':False,'models_evaluated':True,'model_requests_started':7,'model_responses_with_usage':7,
        'submissions_started':2,'repairs_used':1,'actual_snapshot_executions':3,'actual_parse_executions':3,
        'actual_behavioral_executions':0,'owned_containers_cleaned':True,'error_type':'ValueError'}
    if (any(type(r.get(k)) is not type(v) or r.get(k)!=v for k,v in required.items())
            or r.get('cleanup_error_type') or r.get('guard_error_type') or r['source_sha256']!=previous.snapshot()
            or r['failed_attempt_binding']!=prior
            or r['failure']!={'phase':'development_tests','turn':7,'submission':2,'code':'phase_failed'}):
        raise ValueError('Expected exact failed syntax-only episode')
    def read(name):
        data=old.reuse.read_artifact(root,name)
        if old.sha(data)!=r['files'].get(name):raise ValueError('Saved candidate evidence changed')
        return data
    initial,_=component.bind_saved(base);sources=[initial]
    submissions=r['submissions'];reports=r['development_reports']
    if len(submissions)!=2 or len(reports)!=2:raise ValueError('Incomplete accepted source history')
    for i,turn in enumerate((3,5),1):
        choice=json.loads(read(f'turn-{turn}/response.json'))['choices'][0];calls=choice['message']['tool_calls']
        if choice['finish_reason']!='tool_calls' or len(calls)!=1 or calls[0]['function']['name']!='submit_candidate':
            raise ValueError('Expected real accepted native source submission')
        args=json.loads(calls[0]['function']['arguments'],object_pairs_hook=old.prior.contracts.unique)
        if set(args)!={'parent_snapshot_id','source'} or args['parent_snapshot_id']!=submissions[i-1]['parent_snapshot_id']:
            raise ValueError('Accepted parent binding differs')
        source=args['source'];applied=read(f'actual-agent-revision-{i}/source/fresh-cache.mjs').decode()
        result=reports[i-1]['result']
        if (source!=applied or old.sha(source.encode())!=HASHES[i] or submissions[i-1]['source_sha256']!=HASHES[i]
                or reports[i-1]['submission']!=i or result['snapshot_id']!=submissions[i-1]['snapshot_id']
                or result['passed'] is not False or result['failure_code']!='candidate_syntax_invalid'
                or result['syntax']['category']!='duplicate_binding' or result['syntax']['source_sha256']!=HASHES[i]
                or result['syntax']['line']!=(64 if i==1 else 65)):
            raise ValueError('Saved source, application or syntax verdict differs')
        sources.append(source)
    if [old.sha(s.encode()) for s in sources]!=HASHES or submissions[1]['parent_snapshot_id']!=submissions[0]['snapshot_id']:
        raise ValueError('Source lineage differs')
    final=json.loads(read('turn-7/response.json'))['choices'][0]
    if final['finish_reason']!='length' or final['message'].get('tool_calls'):raise ValueError('Expected rejected truncated final text only')
    if r['final_source_sha256']!=HASHES[-1] or r['final_snapshot_id']!=submissions[-1]['snapshot_id']:
        raise ValueError('Unapplied final text changed source')
    return sources,{'path':str(base/PATH),'sha256':SHA,'source_sha256':HASHES,'prior_failure_binding':prior,
        'final_text_applied':False,'historical_outcome':'failed; two syntax-invalid submissions; final response truncated'}


def snapshot():
    return {**previous.snapshot(),**{n:old.sha((ROOT/n).read_bytes()) for n in ('syntax-evidence.mjs','syntax_evidence.py','qualify_syntax_evidence.py')}}


class Benchmark(component.Benchmark):
    def __init__(self,base,work):
        super().__init__(base,work);self.session.owner='coder-syntax-evidence-89';self.session.label='bmc.owner=coder-syntax-evidence-89'
        self.session.prefix='bmc-coder-syntax-evidence-89-'+work.name.rsplit('.',1)[-1]
        self.evidence_worker=work/'syntax-evidence.mjs';self.evidence_worker.write_bytes((ROOT/'syntax-evidence.mjs').read_bytes())
    def parse_evidence(self,label,gate,source):
        gate.current();gate.verify_copy();self.session.guard()
        identifier=self.session.create(label,old.isolation.NODE,
            ['--mount',f'type=bind,src={gate.cache},dst=/candidate,readonly','--mount',f'type=bind,src={self.evidence_worker},dst=/evidence.mjs,readonly'],
            ['node','--max-old-space-size=128','--experimental-vm-modules','/evidence.mjs'],memory=256*1024**2,cpus=1,
            mounts={'/candidate':(str(gate.cache),False),'/evidence.mjs':(str(self.evidence_worker),False)})
        with (self.work/(label+'.stdout')).open('wb') as out,(self.work/(label+'.stderr')).open('wb') as err:
            process=sp.Popen(['docker','start','--attach',identifier],stdout=out,stderr=err)
            try:self.session.wait(process,20)
            finally:
                old.isolation.docker('stop','-t','2',identifier)
                if process.poll() is None:process.kill();process.wait(timeout=5)
        state=json.loads(old.isolation.docker('inspect',identifier))[0]['State']
        if state['Running'] or state.get('OOMKilled') or state['ExitCode']!=0:raise ValueError('Syntax evidence runtime failed')
        gate.current();gate.verify_copy();self.session.guard()
        return evidence_reply((self.work/(label+'.stdout')).read_bytes(),source)


def evaluate(base,work):
    report={'stage':'offline-syntax-evidence-89','passed':False,'diagnostic_evidence_qualified':False,'models_evaluated':False,
        'model_requests_started':0,'actual_parse_executions':0,'candidate_qualified':False,'model_qualified':False,
        'automatic_coding_enabled':False,'worker_connected':False,'production_services_changed':False,'historical_attempt_changed':False}
    controller=None;trace=Trace(report);frozen=snapshot()
    try:
        with trace.phase('bind_evidence'):
            sources,binding=bind_saved(base);report['historical_binding']=binding
            (work/'harness').mkdir();(work/'cache-worker.mjs').write_bytes((ROOT/'cache-worker.mjs').read_bytes())
            controller=Benchmark(base,work);original=controller.session.source_guard
            def guard():
                old.acquisition.guard(base,base/'models');original()
                if snapshot()!=frozen or old.sha(controller.evidence_worker.read_bytes())!=frozen['syntax-evidence.mjs']:
                    raise ValueError('Evidence code changed')
            controller.session.source_guard=guard
        cases=[('initial',sources[0],'duplicate_binding','pendingsMap',64),
            ('submission-1',sources[1],'duplicate_binding','*parser-identifier*',64),
            ('submission-2',sources[2],'duplicate_binding','pendingsMap',65),
            ('reference',old.task.REFERENCE,'none',None,None),
            ('syntax-other','export class FreshCache {\n','syntax_error',None,2),
            ('never-evaluate','throw new Error("RAW_ERROR_SENTINEL"); while(true) {}','none',None,None)]
        report['results']=[]
        with trace.phase('syntax_preflight'):
            for label,source,category,name,line in cases:
                gate=controller.gate(label,{old.task.NAME:source});result=controller.parse_evidence(label+'-parse',gate,source)
                report['actual_parse_executions']+=1
                if (result['category']!=category or (not result['identifier'] if name=='*parser-identifier*' else result['identifier']!=name)
                        or result['line']!=line or result['source_sha256']!=old.sha(source.encode())):
                    raise ValueError('Exact parser evidence differs')
                report['results'].append({'label':label,'diagnostic':result})
        report['diagnostic_evidence_qualified']=True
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
                if snapshot()!=frozen:raise ValueError('Final evidence code changed')
                for gate in getattr(controller,'gates',[]):gate.current()
        except BaseException as error:report['guard_error_type']=type(error).__name__
        report['passed']=report['diagnostic_evidence_qualified'] and report.get('owned_containers_cleaned') is True and not any(k in report for k in ('error_type','cleanup_error_type','guard_error_type'))
        report['source_sha256']=frozen
        report['files']={str(p.relative_to(work)):old.sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
        print('Manifest:',work/'manifest.json',flush=True);print('Offline syntax evidence passed:',report['passed'],flush=True)
    return report


def main():
    os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);base=p.parse_args().base.absolute()
    old.acquisition.guard(base,base/'models');bind_saved(base)
    with os.fdopen(old.acquisition.private_open(base/'fbm-coder-19/worker.lock',os.O_RDWR|os.O_CREAT),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (base/'coder-tools/coder-89-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='syntax-evidence.',dir=base/'coder-tools'));marker.write(str(work)+'\n')
        print('=== CODER-89: exact saved-source syntax evidence offline; no model or repair ===',flush=True)
        print('Evidence:',work,flush=True)
        if not evaluate(base,work)['passed']:raise SystemExit(1)


if __name__=='__main__':
    def stopped(*_):raise InterruptedError('Offline syntax evidence interrupted')
    signal.signal(signal.SIGTERM,stopped);main()
