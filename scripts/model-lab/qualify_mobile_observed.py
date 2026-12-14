"""CODER-106: actual bounded continuation with qualified import/flag observations."""
import argparse
import difflib
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import tempfile
import time
import audit_mobile_entry as previous
import qualify_mobile_model as transport
from mobile_observed_episode import ObservedTool,ObservedEpisode,observation_failures,bounded_observation,OBSERVATION_PROFILE,PROFILE
from mobile_bundle_episode import terminal_receipt,independent,bundle_hash,file_hashes,PATHS
from mobile_bundle_request import packet
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME
from diagnostic_native_episode import process_choice
from episode_diagnostics import Trace
from reservation_verifier import Protocol
from mobile_bundle_episode import read_bundle
import required_tool_policy as policy

old=previous.old;task=previous.task;ROOT=Path(__file__).resolve().parent
PATH='coder-tools/mobile-entry-audit.g2vy6hxw/manifest.json'
SHA='11c62424a2a1004db17b441b85594756e980be62242d0e4d20a2096e32af5d4b'
PROFILE_SHA='7d1ce2a2ef26343f1c03166454677ae2216c02e49b26f8c9d18622818f8bfe22'


def bind_causal(base):
    raw=old.reuse.read_artifact(base,PATH)
    if old.sha(raw)!=SHA:raise ValueError('Exact causal audit receipt differs')
    r=json.loads(raw);root=(base/PATH).parent;bundles,binding=previous.bind_saved(base);files=previous.snapshot()
    profile=old.sha(json.dumps({'files':files,'historical_binding':binding},sort_keys=True).encode())
    wanted={'stage':'offline-mobile-entry-audit-105','passed':True,'audit_completed':True,'causal_diagnosis_verified':True,
        'models_evaluated':False,'model_requests_started':0,'model_generations':0,'candidate_qualified':False,'model_qualified':False,
        'automatic_coding_enabled':False,'worker_connected':False,'production_services_changed':False,'original_source_edited':False,
        'historical_attempt_changed':False,'diagnostic_derivatives_created':True,'derivatives_are_model_repairs':False,
        'private_tests_run':False,'status':'offline_causal_diagnosis_only','owned_containers_cleaned':True}
    if (any(type(r.get(k)) is not type(v) or r.get(k)!=v for k,v in wanted.items())
        or any(r.get(k) for k in ('error_type','cleanup_error_type','guard_error_type')) or r['source_sha256']!=files
        or r['historical_binding']!=binding or r['profile_sha256']!=profile or profile!=PROFILE_SHA
        or r['actual_execution_counts']!={'syntax_runs':6,'modules_parsed':12,'public':6,'independent':0,'observation_runs':3,'observation_calls':12}):raise ValueError('Causal audit lineage differs')
    def read(name):
        data=old.reuse.read_artifact(root,name)
        if old.sha(data)!=r['files'].get(name):raise ValueError('Causal audit artifact changed')
        return data
    derivatives=previous.diagnostic_derivatives(bundles[1]);cases=[('reference',task.reference()),('saved-1',bundles[0]),('saved-2',bundles[1]),*derivatives.items()]
    expected={'reference':[],'saved-1':['cli_validation','wiring'],'saved-2':previous.FAILURES,'guard-only':['cli_validation'],'flag-only':previous.FAILURES,'both':[]}
    if set(r['results'])!=set(expected):raise ValueError('Missing causal audit case')
    for index,(label,source) in enumerate(cases,1):
        case=r['results'][label]
        if any(read(label+'/source/'+p).decode()!=source[p] for p in PATHS):raise ValueError('Causal probe source differs')
        syntax=json.loads(read('parse-'+label+'/syntax.json'))
        if previous.previous.verified_syntax(syntax,source)!=case['syntax'] or not all(d['syntax_valid'] for d in syntax['files'].values()):raise ValueError('Causal compiler evidence differs')
        public=case['public'];host=json.loads(read('bundle-test-'+str(index)+'/host-verification.json'))
        if (task.complete(host) is not (not expected[label]) or sorted(g['name'] for g in host['groups'] if not g['passed'])!=expected[label]
            or public['kind']!='behavioral' or public['passed'] is not (not expected[label]) or public['failed_groups']!=expected[label]
            or public['source_sha256']!=file_hashes(source) or public['bundle_sha256']!=bundle_hash(source) or public['profile_sha256']!=profile):raise ValueError('Causal public outcomes differ')
        if label in ('saved-2','guard-only','both'):
            observed=json.loads(read('observe-'+label+'/observations.json'))
            if previous.verified_observations(observed,source)!=case['observations']:raise ValueError('Causal fixed observations differ')
    previous.check_causality(r['results'])
    # Return the exact rejected model source. Never substitute the human diagnostic derivatives.
    return bundles[1],{'path':str(base/PATH),'sha256':SHA,'profile_sha256':profile,'initial_bundle_sha256':bundle_hash(bundles[1]),
        'task_contract_sha256':old.sha(task.CONTRACT.encode()),'historical_attempts_preserved':True,'human_derivative_used_as_initial':False}


def snapshot():return {**previous.snapshot(),**{n:old.sha((ROOT/n).read_bytes()) for n in ('mobile_observed_episode.py','qualify_mobile_observed.py')}}

class Benchmark(previous.Benchmark):
    def __init__(self,base,work):
        super().__init__(base,work);self.session.owner='coder-mobile-observed-106';self.session.label='bmc.owner=coder-mobile-observed-106';self.session.prefix='bmc-coder-mobile-observed-106-'+work.name.rsplit('.',1)[-1]

    def observe(self,label,gate):
        gate.current();gate.verify_copy();self.session.guard();files=read_bundle(gate);directory=self.work/label;directory.mkdir();self.observation_runs+=1
        identifier=self.session.create(label,old.isolation.NODE,['-i','--entrypoint=node','--mount',f'type=bind,src={gate.cache},dst=/candidate,readonly','--mount',f'type=bind,src={self.runner},dst=/runner.mjs,readonly'],
            ['--max-old-space-size=128','--experimental-vm-modules','/runner.mjs','/candidate'],memory=256*1024**2,cpus=1,mounts={'/candidate':(str(gate.cache),False),'/runner.mjs':(str(self.runner),False)})
        process=None
        try:
            with (directory/'runtime.log').open('wb') as err:
                process=sp.Popen(['docker','start','--attach','--interactive',identifier],stdin=sp.PIPE,stdout=sp.PIPE,stderr=err,bufsize=0);protocol=Protocol(process,self.session.guard);out={}
                for key,params in previous.probe_requests():
                    self.observation_calls+=1;out[key]=bounded_observation(key,protocol.call('run',**params))
                process.stdin.close();self.session.wait(process,15)
            state=json.loads(old.isolation.docker('inspect',identifier))[0]['State']
            if state['Running'] or state.get('OOMKilled') or state['ExitCode']!=0:raise ValueError('Observation runtime failed')
        finally:
            old.isolation.docker('stop','-t','2',identifier)
            if process is not None and process.poll() is None:process.kill();process.wait(timeout=5)
        gate.current();gate.verify_copy();self.session.guard();result={'source_sha256':file_hashes(files),'bundle_sha256':bundle_hash(files),'scope':OBSERVATION_PROFILE,'observations':out}
        (directory/'observations.json').write_text(json.dumps(result,indent=2)+'\n');return result


run_model=transport.run_model


def counts(tool,controller):return dict(zip(('snapshots','parses','behavioral','independent','modules_parsed','observation_runs','observation_calls'),(tool.executions,tool.parse_executions,tool.behavioral_executions,controller.counts['independent'],controller.modules_parsed,controller.observation_runs,controller.observation_calls)))


def native(name,args,ident):return previous.previous.previous.native(name,args,ident)


def controls(controller,tool,work,initial):
    cases={}
    for label,repair in (('one-fix',False),('helper-repair',True)):
        e=ObservedEpisode(controller,tool,'ob-'+label,initial);history=[];packets=[];ids=set();turn=0
        def send(choice):
            nonlocal turn
            turn+=1;p,_=packet(e);policy.require_native_choice(choice,e.available())
            if process_choice(choice,e,ids,history,{},turn):raise ValueError('Unexpected fixture final prose')
            packets.append(p)
        first=native(READ,{'snapshot_id':e.sid},label+'-read');first['message']['tool_calls']+=native(NAME,{'snapshot_id':e.sid},label+'-test-initial')['message']['tool_calls'];send(first)
        if e.last['passed'] or e.last['observations']['import-wire']['status']!=2 or e.last['observations']['unknown-cli']['project_writes']!=2:raise ValueError('Initial import/flag observations did not discriminate')
        for source in ([task.mutations()['unknown-flag'],task.reference()] if repair else [task.reference()]):
            send(native(SUBMIT,{'parent_snapshot_id':e.sid,'files':source},label+'-submit-'+str(e.edits+1)));send(native(NAME,{'snapshot_id':e.sid},label+'-test-'+str(e.edits)))
            if source!=task.reference() and (e.last['passed'] or e.last['observations']['import-wire']['status']!=0 or 'unknown-cli' not in e.last['observation_failures']):raise ValueError('Remaining flag failure not exposed')
        final,private=independent(controller,e,terminal_receipt(e),'ob-'+label+'-private')
        if not final['development_passed'] or not final['independent_passed']:raise ValueError('Observed native fixture failed')
        if repair and e.submissions[-1]['changed_files']!=[task.HELPER]:raise ValueError('Expected complete helper-only repair')
        if any(g in json.dumps({'history':history,'packets':packets}) for g in task.PRIVATE_GROUPS):raise ValueError('Private fixture data entered model-shaped requests')
        (work/('controlled-'+label+'-history.json')).write_text(json.dumps(history,indent=2)+'\n');(work/('controlled-'+label+'-packets.json')).write_text(json.dumps(packets,indent=2)+'\n')
        cases[label]={'models_evaluated':False,'scope':'trusted controlled native fixtures, not generated repair','turns':turn,'native_calls':len(history),'submissions':e.edits,'terminal':final,'independent':private}
    return {'passed':True,'cases':cases}


def ready_engine(controller,base,report):
    session=controller.session
    with Trace(report).phase('bind_evidence'):
        report['engine_phase']='verify-existing-shards';directory=old.compatibility.verify_model(base,session.guard)
        report['available_ram_before_start']=old.compatibility.memory_available();first=old.acquisition.artifacts()[0]['name'];report['engine_phase']='create-engine'
        engine=session.create('engine',old.isolation.ENGINE,['--mount',f'type=bind,src={directory},dst=/models,readonly'],
            ['-m','/models/'+first,'--alias','Qwen-Coder-Tools','--host','127.0.0.1','--port','8080','-t','16','-c','8192','-np','1','-b','128','-ub','128','--jinja'],
            memory=96*1024**3,cpus=None,mounts={'/models':(str(directory),False)})
        print('Emergency stop (isolated CODER-106 engine): docker stop -t 3',engine,flush=True);old.isolation.docker('start',engine)
        client=session.create('http',old.isolation.NODE,[],['sleep','2700'],network='container:'+engine,memory=192*1024**2,cpus=1,uid='65534:65534');old.isolation.docker('start',client)
        report['engine_phase']='load-engine';deadline=time.monotonic()+600
        while True:
            session.guard()
            if not json.loads(old.isolation.docker('inspect',engine))[0]['State']['Running']:raise ValueError('Owned continuation engine exited')
            result=old.compatibility.request(session,client,'/health','health')
            if result.get('status')==200 and result.get('body')=={'status':'ok'}:
                report['engine_phase']='ready';print('Next ready: bounded observation-assisted continuation',flush=True);return client
            if time.monotonic()>=deadline:raise TimeoutError('Continuation engine readiness deadline exceeded')
            time.sleep(5)


def evaluate(base,work):
    r={'stage':'observed-mobile-continuation-106','passed':False,'integration_controls_passed':False,'episode_completed':False,
        'development_passed':False,'independent_acceptance_passed':False,'models_evaluated':False,'model_final_requested':False,
        'model_qualified':False,'candidate_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
        'production_services_changed':False,'repository_files_edited':False,'real_native_files_modified':False,'historical_attempt_changed':False,
        'known_assisted_continuation':True,'fresh_task_in_recorded_lab':False,'original_first_attempt_passed':False,'original_trial_passed':False,
        'previous_model_attempt_on_this_task':True,'previous_assisted_trial_passed':False,'supplemental_observations_required':True,'unseen_task_qualified':False,'max_model_requests':8,'max_submissions':2,'max_repairs':1,
        'runtime_image':old.isolation.NODE,'scoped_paths':list(PATHS),'test_profile':PROFILE,'task_contract_sha256':old.sha(task.CONTRACT.encode()),'request_profile':transport.REQUEST_PROFILE,'status':'blocked'}
    frozen=snapshot();controller=None;tool=None;e=None;trace=Trace(r);before=None;initial=None
    try:
        with trace.phase('bind_evidence'):
            initial,binding=bind_causal(base);r['qualified_causal_binding']=binding;r['initial_source_sha256']=file_hashes(initial);r['initial_bundle_sha256']=bundle_hash(initial)
            controller=Benchmark(base,work);controller.runner.write_bytes((ROOT/'mobile-policy-worker.mjs').read_bytes());original=controller.session.source_guard
            def guard():
                old.acquisition.guard(base,base/'models');original()
                if snapshot()!=frozen or old.sha(controller.runner.read_bytes())!=frozen['mobile-policy-worker.mjs'] or old.sha(controller.syntax_worker.read_bytes())!=frozen['mobile-syntax-worker.mjs']:raise ValueError('Continuation source/runtime changed')
            controller.session.source_guard=guard;r['profile_sha256']=old.sha(json.dumps({'files':frozen,'qualified_causal':binding},sort_keys=True).encode());tool=ObservedTool(controller,r['profile_sha256'])
        with trace.phase('development_tests'):
            r['offline_native_controls']=controls(controller,tool,work,initial);r['integration_controls_passed']=True
            before=counts(tool,controller);r['controlled_execution_counts']=before
        with trace.phase('bind_evidence'):e=ObservedEpisode(controller,tool,'actual-agent',initial)
        client=ready_engine(controller,base,r);run_model(controller.session,client,e,work,r)
        with trace.phase('independent_acceptance',submission=e.edits):
            final,private=independent(controller,e,r['terminal_receipt'],'final-independent');r['terminal_receipt']=final;r['status']=final['status']
            if private is not None:r['independent_acceptance']=private;r['independent_acceptance_passed']=final['independent_passed']
            if not final['development_passed']:r['stop_reason']='Two-submission assisted development budget ended'
    except BaseException as error:r['error_type']=type(error).__name__
    finally:
        r['model_requests_started']=len(list(work.glob('turn-*/request.json')));responses=0
        for p in work.glob('turn-*/response.json'):
            try:
                tokens=json.loads(p.read_text()).get('usage',{}).get('completion_tokens')
                if type(tokens) is int and tokens>0:responses+=1
            except Exception:pass
        r['model_responses_with_usage']=responses;r['models_evaluated']=responses>0
        if tool is not None:
            total=counts(tool,controller);r['total_execution_counts']=total
            if e is not None and before is not None:r['actual_model_execution_counts']={k:total[k]-before[k] for k in total}
        if e is not None:
            r.update(submissions=e.submissions,submissions_started=e.edits,repairs_used=max(0,e.edits-1),development_reports=e.development_reports,
                final_snapshot_id=e.sid,final_source_sha256=file_hashes(e.files),final_bundle_sha256=bundle_hash(e.files),
                first_submission_development_passed=e.development_reports[0]['result']['passed'] if e.development_reports else None)
            for name,previous_files in (('continuation.patch',initial),('candidate.patch',task.baseline())):
                patch=''.join(''.join(difflib.unified_diff(previous_files[p].splitlines(True),e.files[p].splitlines(True),fromfile='/dev/null' if name=='candidate.patch' and p==task.HELPER else 'a/'+p,tofile='b/'+p)) for p in PATHS)
                (work/name).write_text(patch)
        try:
            with trace.phase('cleanup'):
                if controller is not None:controller.close()
                r['owned_containers_cleaned']=True
        except BaseException as error:r['owned_containers_cleaned']=False;r['cleanup_error_type']=type(error).__name__
        try:
            with trace.phase('final_guards'):
                old.acquisition.guard(base,base/'models');check_initial,check_binding=bind_causal(base)
                if check_initial!=initial or check_binding!=r.get('qualified_causal_binding') or snapshot()!=frozen:raise ValueError('Final continuation lineage differs')
                for gate in getattr(controller,'gates',[]):gate.current()
        except BaseException as error:r['guard_error_type']=type(error).__name__
        r['passed']=(r['integration_controls_passed'] and r['models_evaluated'] and r['episode_completed'] and r['development_passed']
            and r['independent_acceptance_passed'] and r.get('owned_containers_cleaned') is True and not any(k in r for k in ('error_type','cleanup_error_type','guard_error_type')))
        if not r['passed']:r['status']='blocked'
        if 'terminal_receipt' in r:
            r['terminal_receipt']['acceptance_finalized']=r['passed']
            if not r['passed']:r['terminal_receipt']['status']='blocked'
            (work/'host-terminal.json').write_text(json.dumps(r['terminal_receipt'],indent=2)+'\n')
        r['source_sha256']=frozen;r['files']={str(p.relative_to(work)):old.sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(r,indent=2)+'\n');print('Manifest:',work/'manifest.json',flush=True)
        print('Observed mobile continuation passed:',r['passed'],'| status:',r['status'],'| both pauses remain required.',flush=True)
    return r


def main():
    os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);base=p.parse_args().base.absolute()
    old.acquisition.guard(base,base/'models');bind_causal(base);old.compatibility.read_acquisition(base);old.compatibility.verify_images()
    with os.fdopen(old.acquisition.private_open(base/'fbm-coder-19/worker.lock',os.O_RDWR|os.O_CREAT),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (base/'coder-tools/coder-106-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='mobile-observed-continuation.',dir=base/'coder-tools'));marker.write(str(work)+'\n')
        print('=== CODER-106: actual bounded observation-assisted continuation ===',flush=True);print('Evidence:',work,flush=True)
        if not evaluate(base,work)['passed']:raise SystemExit(1)

if __name__=='__main__':
    def stopped(*_):raise InterruptedError('Mobile continuation interrupted')
    signal.signal(signal.SIGTERM,stopped);main()
