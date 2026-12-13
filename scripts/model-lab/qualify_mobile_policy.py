"""CODER-99: pinned two-file mobile policy task controls; no model or live native files."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import tempfile
import qualify_repo_native as previous
import mobile_policy_task as task
from mobile_policy_verifier import Verifier
from source_gate import SourceGate
from reservation_verifier import Protocol
from episode_diagnostics import Trace

old=previous.old;ROOT=Path(__file__).resolve().parent
PATH='coder-tools/repo-update-native.8vmit2n3/manifest.json'
SHA='25971d32bc7a7ad40cae218cae2fcb95aa8afc62fc367af1649d9b59f99c4289'
SOURCE_SHA='bb6d408a2b2b9c79a4b4bbe33c928ee21f6199b6778fc572711fb922f3c37a3e'


def bind_previous(base):
    raw=old.reuse.read_artifact(base,PATH)
    if old.sha(raw)!=SHA:raise ValueError('Exact repaired repository trial receipt differs')
    r=json.loads(raw);root=(base/PATH).parent;binding=previous.bind_component(base);files=previous.snapshot()
    profile=old.sha(json.dumps({'files':files,'qualified_repository':binding},sort_keys=True).encode())
    wanted={'stage':'real-repository-native-trial-98','passed':True,'integration_controls_passed':True,'episode_completed':True,
        'development_passed':True,'first_submission_development_passed':False,'independent_acceptance_passed':True,
        'models_evaluated':True,'model_requests_started':6,'model_responses_with_usage':6,'submissions_started':2,'repairs_used':1,
        'model_final_requested':False,'model_qualified':False,'candidate_qualified':False,'worker_connected':False,
        'automatic_coding_enabled':False,'production_services_changed':False,'real_docker_compose_executed':False,
        'repository_files_edited':False,'owned_containers_cleaned':True,'status':'awaiting_review'}
    if (any(type(r.get(k)) is not type(v) or r.get(k)!=v for k,v in wanted.items())
            or any(r.get(k) for k in ('error_type','cleanup_error_type','guard_error_type'))
            or r['source_sha256']!=files or r['qualified_repository_binding']!=binding or r['profile_sha256']!=profile
            or r['final_source_sha256']!=SOURCE_SHA
            or r['actual_model_execution_counts']!={'snapshots':3,'parses':0,'behavioral':3,'independent':1}):raise ValueError('Repaired repository trial lineage differs')
    def read(name):
        data=old.reuse.read_artifact(root,name)
        if old.sha(data)!=r['files'].get(name):raise ValueError('Saved repaired trial source/report differs')
        return data
    if old.sha(read('actual-agent-revision-2/source/scripts/update_all.sh'))!=SOURCE_SHA:raise ValueError('Reviewed source differs')
    terminal=json.loads(read('host-terminal.json'))
    if (terminal!=r['terminal_receipt'] or terminal['snapshot_id']!=r['final_snapshot_id'] or terminal['source_sha256']!=SOURCE_SHA
            or terminal['profile_sha256']!=profile or terminal['submissions']!=2 or terminal['acceptance_finalized'] is not True
            or terminal['development_passed'] is not True or terminal['independent_passed'] is not True
            or terminal['model_final_requested'] is not False):raise ValueError('Repaired host terminal differs')
    for name,private,wanted_pass in (('update-test-7/host-verification.json',False,False),('update-test-8/host-verification.json',False,True),('final-independent/host-verification.json',True,True)):
        if previous.task.complete(json.loads(read(name)),private) is not wanted_pass:raise ValueError('First/final/private trial result differs')
    for turn in range(1,7):
        packet=json.loads(read(f'turn-{turn}/request.json'));response=json.loads(read(f'turn-{turn}/response.json'))
        tokens=response.get('usage',{}).get('completion_tokens')
        if type(tokens) is not int or not 1<=tokens<=packet['max_tokens'] or len(response.get('choices',[]))!=1:raise ValueError('Trial model usage differs')
    return {'path':str(base/PATH),'sha256':SHA,'source_sha256':SOURCE_SHA,'profile_sha256':profile,
        'repaired_success':True,'first_submission_passed':False,'historical_attempts_preserved':True}


def snapshot():return {**previous.snapshot(),**{n:old.sha((ROOT/n).read_bytes()) for n in ('mobile_policy_task.py','mobile_policy_verifier.py','mobile-policy-worker.mjs','qualify_mobile_policy.py','fixtures/mobile-version-99.json')}}


class Benchmark(previous.Benchmark):
    def __init__(self,base,work):
        super().__init__(base,work);self.runner=work/'mobile-policy-worker.mjs';self.counts={'public':0,'independent':0}
        self.session.owner='coder-mobile-policy-99';self.session.label='bmc.owner=coder-mobile-policy-99'
        self.session.prefix='bmc-coder-mobile-policy-99-'+work.name.rsplit('.',1)[-1]
    def gate(self,label,files):
        if set(files)!={task.ENTRY,task.HELPER}:raise ValueError('Only the pinned real repository script is in scope')
        if sum(len(text.encode()) for text in files.values())>9000:raise ValueError('Bundle exceeds aggregate budget')
        directory=self.work/label;directory.mkdir();root=directory/'source'
        for name,text in files.items():
            if not isinstance(text,str) or len(text.encode())>6000:raise ValueError('Source exceeds per-file budget')
            dest=root/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(text.encode())
        policy=directory/'scope.json';policy.write_text(json.dumps({'scope_id':'mobile-policy-'+label,'active':True,'encrypted':False,
            'kind':'source_code','revision':'git-'+task.REVISION+'-'+label,'files':{n:old.sha(t.encode()) for n,t in files.items()}}))
        gate=SourceGate(root,policy,directory,self.identity,self.tools.scan,self.tools.search);self.gates.append(gate)
        (directory/'scan-receipt.json').write_text(json.dumps(gate.receipt,indent=2)+'\n');return gate
    def verify_mobile(self,label,gate,private=False):
        gate.current();gate.verify_copy();self.session.guard();directory=self.work/label;directory.mkdir();self.counts['independent' if private else 'public']+=1
        identifier=self.session.create(label,old.isolation.NODE,['-i','--entrypoint=node','--mount',f'type=bind,src={gate.cache},dst=/candidate,readonly',
            '--mount',f'type=bind,src={self.runner},dst=/runner.mjs,readonly'],
            ['--max-old-space-size=128','--experimental-vm-modules','/runner.mjs','/candidate'],memory=256*1024**2,cpus=1,
            mounts={'/candidate':(str(gate.cache),False),'/runner.mjs':(str(self.runner),False)})
        process=None
        try:
            with (directory/'runtime.log').open('wb') as err:
                process=sp.Popen(['docker','start','--attach','--interactive',identifier],stdin=sp.PIPE,stdout=sp.PIPE,stderr=err,bufsize=0)
                result=Verifier(Protocol(process,self.session.guard),private).run()
                process.stdin.close();self.session.wait(process,15)
            state=json.loads(old.isolation.docker('inspect',identifier))[0]['State']
            if state['Running'] or state.get('OOMKilled') or state['ExitCode']!=0:raise ValueError('Isolated mobile runtime did not exit cleanly')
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
    bundles=[('baseline',task.baseline()),('reference',task.reference()),*task.mutations().items()]
    results={'public':{},'independent':{}}
    for label,files in bundles:
        gate=controller.gate('source-'+label,files)
        for private,field,prefix in ((False,'public','public'),(True,'independent','private')):
            result=controller.verify_mobile(prefix+'-'+label,gate,private);results[field][label]=result
            if task.complete(result,private) is not (label=='reference'):raise ValueError('Multi-file control did not discriminate: '+label)
    intended={'unwired':'wiring','coercion':'version_types','unsafe-build':'build_bounds','unknown-flag':'cli_validation',
        'partial-write':'no_write_on_failure','first-config':'cli_success'}
    for label,group in intended.items():
        if next(g['passed'] for g in results['public'][label]['groups'] if g['name']==group):raise ValueError('Intended multi-file mutation survived')
    return {**results,'intended_mutations_rejected':True,'scope':'captured original plus planned empty helper and trusted control bundles; no model or real native files'}


def evaluate(base,work,binding):
    r={'stage':'multi-file-mobile-policy-controls-99','passed':False,'component_qualified':False,'models_evaluated':False,
        'model_requests_started':0,'model_generations':0,'runtime_image':old.isolation.NODE,'scoped_paths':[task.ENTRY,task.HELPER],'repository_files_edited':False,'historical_attempt_changed':False,
        'model_qualified':False,'candidate_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
        'production_services_changed':False,'real_docker_compose_executed':False,'real_native_files_modified':False,'known_mobile_task_family':True,'previous_episode_binding':binding,'status':'blocked'}
    frozen=snapshot();controller=None;trace=Trace(r)
    try:
        with trace.phase('bind_evidence'):
            r['repository_source']=task.origin();controller=Benchmark(base,work);controller.runner.write_bytes((ROOT/'mobile-policy-worker.mjs').read_bytes());original=controller.session.source_guard
            def guard():
                old.acquisition.guard(base,base/'models');original()
                if snapshot()!=frozen or old.sha(controller.runner.read_bytes())!=frozen['mobile-policy-worker.mjs'] or task.origin()!=r['repository_source']:raise ValueError('Repository task source/runtime changed')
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
        if r['passed']:r['status']='offline_multi_file_task_controls_only'
        r['source_sha256']=frozen;r['files']={str(p.relative_to(work)):old.sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(r,indent=2)+'\n');print('Manifest:',work/'manifest.json',flush=True)
        print('Multi-file mobile controls passed:',r['passed'],flush=True);print('In-memory native fixtures only; no inference, live source repair or production change. Both pauses remain required.',flush=True)
    return r


def main():
    os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);args=p.parse_args();base=args.base.absolute()
    old.acquisition.guard(base,base/'models');binding=bind_previous(base);task.origin();old.compatibility.verify_images()
    with os.fdopen(old.acquisition.private_open(base/'fbm-coder-19/worker.lock',os.O_RDWR|os.O_CREAT),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (base/'coder-tools/coder-99-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='mobile-policy-controls.',dir=base/'coder-tools'));marker.write(str(work)+'\n')
        print('=== CODER-99: pinned two-file mobile policy controls; no model ===',flush=True);print('Evidence:',work,flush=True)
        if not evaluate(base,work,binding)['passed']:raise SystemExit(1)


if __name__=='__main__':
    def stopped(*_):raise InterruptedError('Repository update controls interrupted')
    signal.signal(signal.SIGTERM,stopped);main()
