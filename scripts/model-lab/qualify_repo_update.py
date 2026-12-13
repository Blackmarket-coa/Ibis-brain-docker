"""CODER-97: pinned real-repository Bash update task controls, fake Docker only, no model."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import tempfile
import qualify_plan_native as previous
import repo_update_task as task
import repo_update_runtime as runtime
from source_gate import SourceGate
from reservation_verifier import Protocol
from episode_diagnostics import Trace

old=previous.old;ROOT=Path(__file__).resolve().parent
PATH='coder-tools/fresh-plan-native.zt08p3md/manifest.json'
SHA='328b667a8fb3e9aec4582e488ccbdf837ea72313f75a1aeea3cc4c599811145b'
SOURCE_SHA='2ead7da26c23b507f2c6f2fa88cfb8dff5f3ec59534def5e3ba7a6846bf1ff52'


def bind_previous(base):
    raw=old.reuse.read_artifact(base,PATH)
    if old.sha(raw)!=SHA:raise ValueError('Exact fresh planner model receipt differs')
    r=json.loads(raw);root=(base/PATH).parent;binding=previous.bind_planner(base);files=previous.snapshot()
    profile=old.sha(json.dumps({'files':files,'qualified_planner':binding},sort_keys=True).encode())
    wanted={'stage':'fresh-planner-native-trial-96','passed':True,'integration_controls_passed':True,'episode_completed':True,
        'development_passed':True,'first_submission_development_passed':True,'independent_acceptance_passed':True,
        'models_evaluated':True,'model_requests_started':4,'model_responses_with_usage':4,'submissions_started':1,'repairs_used':0,
        'model_final_requested':False,'model_final_reporting_qualified':False,'model_qualified':False,'candidate_qualified':False,
        'worker_connected':False,'automatic_coding_enabled':False,'production_services_changed':False,
        'owned_containers_cleaned':True,'status':'awaiting_review'}
    if (any(type(r.get(k)) is not type(v) or r.get(k)!=v for k,v in wanted.items())
            or any(r.get(k) for k in ('error_type','cleanup_error_type','guard_error_type')) or r['source_sha256']!=files
            or r['qualified_planner_binding']!=binding or r['profile_sha256']!=profile or r['final_source_sha256']!=SOURCE_SHA
            or r['actual_model_execution_counts']!={'snapshots':2,'parses':2,'behavioral':2,'independent':1}):raise ValueError('Fresh planner episode lineage differs')
    def read(name):
        data=old.reuse.read_artifact(root,name)
        if old.sha(data)!=r['files'].get(name):raise ValueError('Fresh planner accepted source/host evidence changed')
        return data
    if old.sha(read('actual-agent-revision-1/source/fresh-plan.mjs'))!=SOURCE_SHA:raise ValueError('Reviewed planner source differs')
    terminal=json.loads(read('host-terminal.json'))
    if (terminal!=r['terminal_receipt'] or terminal['snapshot_id']!=r['final_snapshot_id'] or terminal['profile_sha256']!=profile
            or terminal['source_sha256']!=SOURCE_SHA or terminal['acceptance_finalized'] is not True
            or terminal['development_passed'] is not True or terminal['independent_passed'] is not True
            or terminal['model_final_requested'] is not False):raise ValueError('Fresh planner host terminal differs')
    if not previous.task.complete(json.loads(read('plan-test-7/host-verification.json'))) or not previous.task.complete(json.loads(read('final-independent/host-verification.json')),True):raise ValueError('Fresh planner host acceptance differs')
    return {'path':str(base/PATH),'sha256':SHA,'source_sha256':SOURCE_SHA,'profile_sha256':profile,'historical_attempts_preserved':True}


def snapshot():return {**previous.snapshot(),**{n:old.sha((ROOT/n).read_bytes()) for n in ('repo_update_task.py','update-worker.mjs','qualify_repo_update.py','repo_update_runtime.py')}}


class Benchmark(previous.Benchmark):
    def __init__(self,base,work):
        super().__init__(base,work);self.runner=work/'update-worker.mjs';self.counts={'public':0,'independent':0}
        self.session.owner='coder-repo-update-97';self.session.label='bmc.owner=coder-repo-update-97'
        self.session.prefix='bmc-coder-repo-update-97-'+work.name.rsplit('.',1)[-1]
    def gate(self,label,files):
        if set(files)!={task.TARGET}:raise ValueError('Only the pinned real repository script is in scope')
        directory=self.work/label;directory.mkdir();root=directory/'source'
        for name,text in files.items():
            dest=root/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(text.encode())
        policy=directory/'scope.json';policy.write_text(json.dumps({'scope_id':'repo-update-'+label,'active':True,'encrypted':False,
            'kind':'source_code','revision':'git-'+task.REVISION+'-'+label,'files':{n:old.sha(t.encode()) for n,t in files.items()}}))
        gate=SourceGate(root,policy,directory,self.identity,self.tools.scan,self.tools.search);self.gates.append(gate)
        (directory/'scan-receipt.json').write_text(json.dumps(gate.receipt,indent=2)+'\n');return gate
    def verify_update(self,label,gate,private=False):
        gate.current();gate.verify_copy();self.session.guard();directory=self.work/label;directory.mkdir();self.counts['independent' if private else 'public']+=1
        identifier=self.session.create(label,runtime.IMAGE,['-i','--entrypoint=node',*runtime.scratch_options(),'--mount',f'type=bind,src={gate.cache},dst=/candidate,readonly',
            '--mount',f'type=bind,src={self.runner},dst=/runner.mjs,readonly'],
            ['--max-old-space-size=128','/runner.mjs','/candidate',runtime.SCRATCH],memory=256*1024**2,cpus=1,
            mounts={'/candidate':(str(gate.cache),False),'/runner.mjs':(str(self.runner),False)})
        runtime.verify_scratch(json.loads(old.isolation.docker('inspect',identifier))[0])
        process=None
        try:
            with (directory/'runtime.log').open('wb') as err:
                process=sp.Popen(['docker','start','--attach','--interactive',identifier],stdin=sp.PIPE,stdout=sp.PIPE,stderr=err,bufsize=0)
                source=old.reuse.read_artifact(gate.cache,task.TARGET).decode();result=task.Verifier(Protocol(process,self.session.guard),source,private).run()
                process.stdin.close();self.session.wait(process,15)
            state=json.loads(old.isolation.docker('inspect',identifier))[0]['State']
            if state['Running'] or state.get('OOMKilled') or state['ExitCode']!=0:raise ValueError('Isolated shell runtime did not exit cleanly')
            result['runtime_exit']=0
        except (Exception,KeyboardInterrupt) as error:
            if isinstance(error,KeyboardInterrupt):raise
            result={'passed':False,'runtime_error_type':type(error).__name__}
        finally:
            old.isolation.docker('stop','-t','2',identifier)
            if process is not None and process.poll() is None:process.kill();process.wait(timeout=5)
        gate.current();gate.verify_copy();self.session.guard()
        (directory/'host-verification.json').write_text(json.dumps(result,indent=2)+'\n');print(label+': '+str(result['passed']),flush=True);return result


def controls(controller):
    raw=task.source().decode();sources=[('original',raw),('original-lf-diagnostic',raw.replace('\r\n','\n')),('reference',task.REFERENCE),*task.MUTATIONS.items()]
    results={'public':{},'independent':{}}
    for label,source in sources:
        gate=controller.gate('source-'+label,{task.TARGET:source})
        for private,field,prefix in ((False,'public','public'),(True,'independent','private')):
            result=controller.verify_update(prefix+'-'+label,gate,private);results[field][label]=result
            if task.complete(result,private) is not (label=='reference'):raise ValueError('Repository shell control failed to discriminate: '+label)
    intended={'original-lf-diagnostic':'build_failure','continue-after-build':'build_failure','caller-cwd':'caller_directory',
        'mask-up-failure':'up_failure','unquoted-root':'caller_directory','accept-arguments':'arguments'}
    for label,group in intended.items():
        if next(g['passed'] for g in results['public'][label]['groups'] if g['name']==group):raise ValueError('Intended update failure escaped')
    return {**results,'intended_mutations_rejected':True,'scope':'original pinned source and trusted controls; no model candidates; fake Docker only'}


def evaluate(base,work,binding):
    r={'stage':'real-repository-update-controls-97','passed':False,'component_qualified':False,'models_evaluated':False,
        'model_requests_started':0,'model_generations':0,'shell_runtime_image':runtime.IMAGE,'shell_scratch_tmpfs':runtime.SCRATCH+':'+runtime.SCRATCH_OPTIONS,'repository_files_edited':False,'historical_attempt_changed':False,
        'model_qualified':False,'candidate_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
        'production_services_changed':False,'real_docker_compose_executed':False,'previous_episode_binding':binding,'status':'blocked'}
    frozen=snapshot();controller=None;trace=Trace(r)
    try:
        with trace.phase('bind_evidence'):
            r['repository_source']=task.origin();controller=Benchmark(base,work);controller.runner.write_bytes((ROOT/'update-worker.mjs').read_bytes());original=controller.session.source_guard
            def guard():
                old.acquisition.guard(base,base/'models');original()
                if snapshot()!=frozen or old.sha(controller.runner.read_bytes())!=frozen['update-worker.mjs'] or old.sha(task.source())!=task.SOURCE_SHA:raise ValueError('Repository task source/runtime changed')
            controller.session.source_guard=guard
            r['profile_sha256']=old.sha(json.dumps({'files':frozen,'repository_source':r['repository_source'],'previous_episode_binding':binding},sort_keys=True).encode())
            r['task_contract_sha256']=old.sha(task.CONTRACT.encode())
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
                if bind_previous(base)!=binding or snapshot()!=frozen or task.origin()!=r.get('repository_source'):raise ValueError('Final repository task provenance differs')
                for gate in getattr(controller,'gates',[]):gate.current()
        except BaseException as error:r['guard_error_type']=type(error).__name__
        r['passed']=r['component_qualified'] and r['owned_containers_cleaned'] and not any(k in r for k in ('error_type','cleanup_error_type','guard_error_type'))
        if r['passed']:r['status']='offline_repository_task_controls_only'
        r['source_sha256']=frozen;r['files']={str(p.relative_to(work)):old.sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(r,indent=2)+'\n');print('Manifest:',work/'manifest.json',flush=True)
        print('Repository update controls passed:',r['passed'],flush=True);print('Fake Docker only; no inference, source repair or production change. Both pauses remain required.',flush=True)
    return r


def main():
    os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);args=p.parse_args();base=args.base.absolute()
    old.acquisition.guard(base,base/'models');binding=bind_previous(base);task.origin();old.compatibility.verify_images();runtime.verify_image(old.isolation.docker)
    with os.fdopen(old.acquisition.private_open(base/'fbm-coder-19/worker.lock',os.O_RDWR|os.O_CREAT),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (base/'coder-tools/coder-97-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='repo-update-controls.',dir=base/'coder-tools'));marker.write(str(work)+'\n')
        print('=== CODER-97: pinned real repository Bash controls; no model ===',flush=True);print('Evidence:',work,flush=True)
        if not evaluate(base,work,binding)['passed']:raise SystemExit(1)


if __name__=='__main__':
    def stopped(*_):raise InterruptedError('Repository update controls interrupted')
    signal.signal(signal.SIGTERM,stopped);main()
