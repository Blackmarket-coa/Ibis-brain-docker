"""CODER-95: freeze fresh dependency-planner controls offline; no inference or edits."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import tempfile
import qualify_host_terminal as previous
import fresh_plan_task as task
from reservation_verifier import Protocol
from episode_diagnostics import Trace

old=previous.old;ROOT=Path(__file__).resolve().parent
PATH='coder-tools/host-terminal-episode.sdh9lqjc/manifest.json'
SHA='9094948098194b5440dc0a943240a12823c35acb0768517aee188150fff53365'
SOURCE_SHA='cae632619ad1bddbc9f60571eac7bda0dac64fe413a831d9217d20a1cae90e17'


def bind_previous(base):
    raw=old.reuse.read_artifact(base,PATH)
    if old.sha(raw)!=SHA:raise ValueError('Exact CODER-94 receipt differs')
    r=json.loads(raw);root=(base/PATH).parent;_,binding=previous.bind_audit(base)
    required={'stage':'host-terminal-episode-93-94','passed':True,'integration_controls_passed':True,'actual_trial_enabled':True,
        'episode_completed':True,'development_passed':True,'independent_acceptance_passed':True,'models_evaluated':True,
        'model_requests_started':4,'model_responses_with_usage':4,'submissions_started':1,'repairs_used':0,
        'model_final_requested':False,'model_final_reporting_qualified':False,'model_qualified':False,'candidate_qualified':False,
        'automatic_coding_enabled':False,'worker_connected':False,'production_services_changed':False,'owned_containers_cleaned':True,
        'status':'awaiting_review'}
    frozen=previous.snapshot();profile=old.sha(json.dumps({'files':frozen,'audit_binding':binding},sort_keys=True).encode())
    if (any(type(r.get(k)) is not type(v) or r.get(k)!=v for k,v in required.items())
            or any(r.get(k) for k in ('error_type','cleanup_error_type','guard_error_type')) or r['source_sha256']!=frozen
            or r['audit_binding']!=binding or r['profile_sha256']!=profile or r['final_source_sha256']!=SOURCE_SHA
            or r['actual_model_execution_counts']!={'snapshots':2,'parses':2,'behavioral':1}):raise ValueError('Prior completed episode lineage differs')
    def read(name):
        data=old.reuse.read_artifact(root,name)
        if old.sha(data)!=r['files'].get(name):raise ValueError('Prior source or execution artifact changed')
        return data
    if old.sha(read('actual-agent-revision-1/source/fresh-cache.mjs'))!=SOURCE_SHA:raise ValueError('Prior reviewed source differs')
    terminal=json.loads(read('host-terminal.json'))
    if (terminal!=r['terminal_receipt'] or terminal['origin']!='host-derived-terminal-v1'
            or terminal['snapshot_id']!=r['final_snapshot_id'] or terminal['source_sha256']!=SOURCE_SHA
            or terminal['profile_sha256']!=profile or terminal['acceptance_finalized'] is not True
            or terminal['development_passed'] is not True or terminal['independent_passed'] is not True
            or terminal['model_final_requested'] is not False or terminal['failed_groups']!=[]):raise ValueError('Prior host terminal differs')
    if not old.task.complete(json.loads(read('test-run-7/host-verification.json'))) or not old.final.complete(json.loads(read('final-independent/host-verification.json'))):
        raise ValueError('Prior public/private host checks differ')
    return {'path':str(base/PATH),'sha256':SHA,'source_sha256':SOURCE_SHA,'profile_sha256':profile,'historical_failures_preserved':True}


def snapshot():return {**previous.snapshot(),**{n:old.sha((ROOT/n).read_bytes()) for n in ('fresh_plan_task.py','plan-worker.mjs','qualify_fresh_plan.py')}}


class Benchmark(previous.Benchmark):
    def __init__(self,base,work):
        super().__init__(base,work);self.runner=work/'plan-worker.mjs';self.counts={'public':0,'independent':0}
        self.session.owner='coder-fresh-plan-95';self.session.label='bmc.owner=coder-fresh-plan-95'
        self.session.prefix='bmc-coder-fresh-plan-95-'+work.name.rsplit('.',1)[-1]
    def verify_plan(self,label,gate,private=False):
        gate.current();gate.verify_copy();self.session.guard()
        directory=self.work/label;directory.mkdir();self.counts['independent' if private else 'public']+=1
        identifier=self.session.create(label,old.isolation.NODE,['-i','--mount',f'type=bind,src={gate.cache},dst=/candidate,readonly',
            '--mount',f'type=bind,src={self.runner},dst=/runner.mjs,readonly'],
            ['node','--max-old-space-size=128','--experimental-vm-modules','/runner.mjs','/candidate'],
            memory=256*1024**2,cpus=1,mounts={'/candidate':(str(gate.cache),False),'/runner.mjs':(str(self.runner),False)})
        process=None
        try:
            with (directory/'runtime.log').open('wb') as err:
                process=sp.Popen(['docker','start','--attach','--interactive',identifier],stdin=sp.PIPE,stdout=sp.PIPE,stderr=err,bufsize=0)
                result=task.Verifier(Protocol(process,self.session.guard),private).run()
                process.stdin.close();self.session.wait(process,15)
            state=json.loads(old.isolation.docker('inspect',identifier))[0]['State']
            if state['Running'] or state.get('OOMKilled') or state['ExitCode']!=0:raise ValueError('Planner runtime did not exit cleanly')
            result['runtime_exit']=0
        except (Exception,KeyboardInterrupt) as error:
            if isinstance(error,KeyboardInterrupt):raise
            result={'passed':False,'runtime_error_type':type(error).__name__}
        finally:
            old.isolation.docker('stop','-t','2',identifier)
            if process is not None and process.poll() is None:process.kill();process.wait(timeout=5)
        gate.current();gate.verify_copy();self.session.guard()
        (directory/'host-verification.json').write_text(json.dumps(result,indent=2)+'\n')
        print(label+': '+str(result['passed']),flush=True);return result


def controls(controller):
    public={};private={}
    for label,source in [('reference',task.REFERENCE),('baseline',task.BASELINE),*task.MUTATIONS.items()]:
        gate=controller.gate('source-'+label,{task.NAME:source})
        public[label]=controller.verify_plan('public-'+label,gate)
        private[label]=controller.verify_plan('private-'+label,gate,True)
        if task.complete(public[label]) is not (label=='reference') or task.complete(private[label],True) is not (label=='reference'):
            raise ValueError('Planner control failed to discriminate: '+label)
    intended={'lexical-ties':'stable_ready_order','duplicate-deps':'duplicate_dependencies','partial-cycle':'cycles',
        'case-fold':'identity','mutate-input':'nonmutation'}
    for label,group in intended.items():
        if next(g['passed'] for g in public[label]['groups'] if g['name']==group):raise ValueError('Mutation escaped intended group')
    return {'public':public,'independent':private,'intended_mutations_rejected':True,'scope':'trusted synthetic control sources, no model candidates'}


def evaluate(base,work,binding):
    r={'stage':'fresh-dependency-planner-controls-95','passed':False,'component_qualified':False,'models_evaluated':False,
        'model_requests_started':0,'model_generations':0,'source_edited':False,'historical_attempt_changed':False,
        'model_qualified':False,'candidate_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
        'production_services_changed':False,'previous_episode_binding':binding,'status':'blocked'}
    frozen=snapshot();controller=None;trace=Trace(r)
    try:
        with trace.phase('bind_evidence'):
            controller=Benchmark(base,work);controller.runner.write_bytes((ROOT/'plan-worker.mjs').read_bytes())
            original=controller.session.source_guard
            def guard():
                old.acquisition.guard(base,base/'models');original()
                if snapshot()!=frozen or old.sha(controller.runner.read_bytes())!=frozen['plan-worker.mjs']:raise ValueError('Planner source/runtime changed')
            controller.session.source_guard=guard
            r['profile_sha256']=old.sha(json.dumps({'files':frozen,'previous_episode_binding':binding},sort_keys=True).encode())
            r['task_contract_sha256']=old.sha(task.CONTRACT.encode());r['baseline_sha256']=old.sha(task.BASELINE.encode())
        with trace.phase('development_tests'):r['controls']=controls(controller);r['component_qualified']=True
    except BaseException as error:r['error_type']=type(error).__name__
    finally:
        r['actual_execution_counts']=getattr(controller,'counts',{'public':0,'independent':0})
        try:
            with trace.phase('cleanup'):
                if controller is not None:controller.close()
                r['owned_containers_cleaned']=True
        except BaseException as error:r['owned_containers_cleaned']=False;r['cleanup_error_type']=type(error).__name__
        try:
            with trace.phase('final_guards'):
                old.acquisition.guard(base,base/'models')
                if bind_previous(base)!=binding or snapshot()!=frozen:raise ValueError('Final planner lineage changed')
                for gate in getattr(controller,'gates',[]):gate.current()
        except BaseException as error:r['guard_error_type']=type(error).__name__
        r['passed']=r['component_qualified'] and r['owned_containers_cleaned'] and not any(k in r for k in ('error_type','cleanup_error_type','guard_error_type'))
        if r['passed']:r['status']='offline_task_controls_only'
        r['source_sha256']=frozen;r['files']={str(p.relative_to(work)):old.sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(r,indent=2)+'\n')
        print('Manifest:',work/'manifest.json',flush=True);print('Fresh planner controls passed:',r['passed'],flush=True)
        print('No inference or generated edits; both pauses remain required.',flush=True)
    return r


def main():
    os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);args=p.parse_args();base=args.base.absolute()
    old.acquisition.guard(base,base/'models');binding=bind_previous(base);old.compatibility.verify_images()
    with os.fdopen(old.acquisition.private_open(base/'fbm-coder-19/worker.lock',os.O_RDWR|os.O_CREAT),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (base/'coder-tools/coder-95-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='fresh-plan-controls.',dir=base/'coder-tools'));marker.write(str(work)+'\n')
        print('=== CODER-95: fresh graph task controls; no model ===',flush=True);print('Evidence:',work,flush=True)
        if not evaluate(base,work,binding)['passed']:raise SystemExit(1)


if __name__=='__main__':
    def stopped(*_):raise InterruptedError('Planner controls interrupted')
    signal.signal(signal.SIGTERM,stopped);main()
