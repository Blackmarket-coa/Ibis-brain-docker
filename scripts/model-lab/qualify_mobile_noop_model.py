"""CODER-108: actual counted no-op recovery continuation from exact rejected checkpoint."""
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
import qualify_mobile_noop as previous
from mobile_noop_episode import NoopEpisode,packet,completion,PROFILE
from mobile_observed_episode import ObservedTool,verified_report,observation_failures
from mobile_compiler_episode import verified_syntax
from mobile_bundle_episode import independent,bundle_hash,file_hashes,PATHS
from mobile_bundle_request import verify_usage
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME
from diagnostic_native_episode import process_choice
from episode_diagnostics import Trace
import required_tool_policy as policy

old=previous.old;task=previous.task;ROOT=Path(__file__).resolve().parent
PATH='coder-tools/mobile-noop-controls.g5u0sr8d/manifest.json'
SHA='194280eb031f412253b95d2306174863fd91248ffa504dec5b4d0de53dead64b'
PROFILE_SHA='97c0af3a9b39e21c77d7ce1e04de932b544d4d431fdab983a58894939938247a'


def bind_controls(base):
    raw=old.reuse.read_artifact(base,PATH)
    if old.sha(raw)!=SHA:raise ValueError('Exact successful no-op controls receipt differs')
    r=json.loads(raw);root=(base/PATH).parent;initial,binding=previous.bind_failed(base);frozen=previous.snapshot()
    profile=old.sha(json.dumps({'files':frozen,'failed_trial':binding},sort_keys=True).encode())
    wanted={'stage':'offline-mobile-noop-recovery-107','passed':True,'noop_recovery_controls_passed':True,
            'models_evaluated':False,'model_requests_started':0,'model_generations':0,'model_qualified':False,
            'candidate_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
            'production_services_changed':False,'repository_files_edited':False,'historical_attempt_changed':False,
            'generated_repair':False,'status':'offline_noop_recovery_only','max_submission_attempts':2,
            'noops_consume_attempts':True,'owned_containers_cleaned':True}
    if (any(type(r.get(k)) is not type(v) or r.get(k)!=v for k,v in wanted.items())
        or any(r.get(k) for k in ('error_type','cleanup_error_type','guard_error_type')) or r['source_sha256']!=frozen
        or r['failed_trial_binding']!=binding or r['profile_sha256']!=profile or profile!=PROFILE_SHA
        or r['runtime_image']!=old.isolation.NODE or r['scoped_paths']!=list(PATHS)
        or r['actual_execution_counts']!={'snapshots':5,'parses':5,'behavioral':5,'independent':1,'modules_parsed':10,'observation_runs':5,'observation_calls':20}
        or r['controls']['passed'] is not True or set(r['controls']['cases'])!={'recover','exhaust','changed-then-noop'}):raise ValueError('Qualified no-op controls lineage differs')
    def read(name):
        data=old.reuse.read_artifact(root,name)
        if old.sha(data)!=r['files'].get(name):raise ValueError('Qualified no-op artifact changed')
        return data
    index=0
    for label,turns,calls,edits,noops in (('recover',4,5,1,1),('exhaust',3,4,0,2),('changed-then-noop',4,5,1,1)):
        case=r['controls']['cases'][label];saved=json.loads(read('controlled-'+label+'.json'));history=saved['history'];terminal=saved['terminal']
        if (case['models_evaluated'] is not False or case['turns']!=turns or case['native_calls']!=calls or case['attempts']!=2
            or case['submissions']!=edits or case['unchanged_rejections']!=noops or case['terminal']!=terminal
            or len(history)!=calls or len(saved['packets'])!=turns):raise ValueError('Controlled recovery accounting differs')
        current=dict(initial);sid=history[0]['args']['snapshot_id'];attempts=0;seen=set()
        for item in history:
            ident=item['id'];name=item['tool'];args=item['args'];reply=item['result'];result=reply['result']
            if ident in seen:raise ValueError('Duplicate native control ID')
            seen.add(ident)
            if name in (READ,NAME):
                if args!={'snapshot_id':sid} or reply['current_snapshot_id']!=sid:raise ValueError('Controlled current snapshot differs')
                if name==READ:
                    if result['files']!=current:raise ValueError('Controlled read source differs')
                else:
                    index+=1;syntax=json.loads(read('compiler-'+str(index)+'/syntax.json'))
                    report=json.loads(read('bundle-test-'+str(index)+'/host-verification.json'))
                    observed=verified_report(json.loads(read('observe-test-'+str(index)+'/observations.json')),current)['observations']
                    if (verified_syntax(syntax,current)!=result['syntax'] or not all(d['syntax_valid'] for d in syntax['files'].values())
                        or result['profile_sha256']!=profile or result['source_sha256']!=file_hashes(current) or result['bundle_sha256']!=bundle_hash(current)
                        or result['observations']!=observed or result['observation_failures']!=observation_failures(observed)
                        or result['public_contract_passed'] is not task.complete(report)
                        or result['passed'] is not (task.complete(report) and not observation_failures(observed))
                        or item['execution_performed'] is not True):raise ValueError('Controlled compiler/public/observation truth differs')
            elif name==SUBMIT:
                attempts+=1
                if args['parent_snapshot_id']!=sid or set(args['files'])!=set(PATHS):raise ValueError('Controlled submission authority differs')
                if args['files']==current:
                    if (result['code']!='unchanged_source' or result['submitted'] is not False or result['candidate_applied'] is not False
                        or result['snapshot_id']!=sid or result['source_sha256']!=file_hashes(current) or result['bundle_sha256']!=bundle_hash(current)
                        or result['submission_attempt']!=attempts or result['attempts_remaining']!=2-attempts
                        or item['execution_performed'] is not False or reply['current_snapshot_id']!=sid):raise ValueError('Controlled no-op feedback differs')
                else:
                    expected=task.reference() if label=='recover' else task.mutations()['unknown-flag']
                    if args['files']!=expected or result['submitted'] is not True or item['execution_performed'] is not False:raise ValueError('Controlled changed source differs')
                    current=dict(expected);sid=result['snapshot_id']
                if reply['submission_attempts_used']!=attempts or reply['submission_attempts_remaining']!=2-attempts:raise ValueError('Controlled attempt counter differs')
            else:raise ValueError('Unexpected controlled action')
        if terminal['snapshot_id']!=sid or attempts!=2:raise ValueError('Controlled terminal snapshot differs')
        if label=='recover':
            private=json.loads(read('noop-recover-private/host-verification.json'))
            if (terminal['source_sha256']!=file_hashes(task.reference()) or terminal['profile_sha256']!=profile
                or terminal['development_passed'] is not True or terminal['independent_passed'] is not True
                or terminal['acceptance_finalized'] is not True or terminal['submission_attempts']!=2
                or terminal['unchanged_rejections']!=1 or saved['independent']!=private or not task.complete(private,True)):raise ValueError('Controlled changed acceptance differs')
        elif (terminal['status']!='blocked_unchanged_submission' or terminal['development_passed'] is not False
              or terminal['independent_allowed'] is not False or saved['independent'] is not None):raise ValueError('Exhausted control gained acceptance')
        if any(g in json.dumps(saved['packets']) for g in task.PRIVATE_GROUPS):raise ValueError('Private cases entered control packets')
    if index!=5:raise ValueError('Controlled execution count differs')
    return initial,{'path':str(base/PATH),'sha256':SHA,'profile_sha256':profile,'initial_bundle_sha256':bundle_hash(initial),
        'task_contract_sha256':old.sha(task.CONTRACT.encode()),'historical_failures_preserved':True,'human_derivative_used_as_initial':False}


def snapshot():return {**previous.snapshot(),**{n:old.sha((ROOT/n).read_bytes()) for n in ('qualify_mobile_noop_model.py',)}}

class Benchmark(previous.Benchmark):
    def __init__(self,base,work):
        super().__init__(base,work);self.session.owner='coder-mobile-noop-model-108';self.session.label='bmc.owner=coder-mobile-noop-model-108';self.session.prefix='bmc-coder-mobile-noop-model-108-'+work.name.rsplit('.',1)[-1]


counts=previous.previous.counts
controls=previous.controls


def run_model(session,client,e,work,report):
    history=[];ids=set();trace=Trace(report)
    def finish():
        with trace.phase('development_tests',submission=e.edits or None):
            receipt=completion(e)
            if receipt is None:return False
            report.update(episode_completed=True,development_passed=receipt['development_passed'],terminal_receipt=receipt,
                completion_origin=receipt['origin'],model_final_requested=False)
            report.update(submission_attempts_used=e.submission_attempts,unchanged_rejections=len(e.unchanged_rejections))
            (work/'host-terminal.json').write_text(json.dumps(receipt,indent=2)+'\n');return True
    for turn in range(1,9):
        if finish():return
        with trace.phase('model_request',turn=turn,submission=e.edits or None):
            request,state=packet(e);allowed=e.available();limit=request['max_tokens'];session.guard()
            directory=work/('turn-'+str(turn));directory.mkdir();(directory/'request.json').write_text(json.dumps(request,ensure_ascii=False))
            (directory/'request-state.json').write_text(json.dumps(state,ensure_ascii=False,indent=2)+'\n')
            print('Next mobile bundle turn',turn,'| allowed:',','.join(allowed),'| submissions:',e.edits,flush=True)
            with (directory/'request.json').open('rb') as inp,(directory/'response.json').open('wb') as out,(directory/'http.log').open('wb') as err:
                process=sp.Popen(['docker','exec','-i',client,'node','-e',old.isolation.HTTP,'post'],stdin=inp,stdout=out,stderr=err)
                try:session.wait(process,620)
                finally:
                    if process.poll() is None:process.kill();process.wait(timeout=10)
            raw=old.reuse.read_artifact(directory,'response.json')
            if len(raw)>2*1024**2:raise ValueError('Oversized model reply')
            response=json.loads(raw);usage=verify_usage(response,limit)
            (directory/'verified-usage.json').write_text(json.dumps(usage,indent=2)+'\n')
            old.effective_sampler(session,client,directory,limit);choice=response['choices'][0];policy.require_native_choice(choice,allowed)
        if process_choice(choice,e,ids,history,report,turn):raise ValueError('Model final cannot replace mandatory native work')
        (work/'tool-history.json').write_text(json.dumps(history,indent=2)+'\n')
    if not finish():raise ValueError('Eight-request budget exhausted before terminal state')


def ready_engine(controller,base,report):
    session=controller.session
    with Trace(report).phase('bind_evidence'):
        report['engine_phase']='verify-existing-shards';directory=old.compatibility.verify_model(base,session.guard)
        report['available_ram_before_start']=old.compatibility.memory_available();first=old.acquisition.artifacts()[0]['name'];report['engine_phase']='create-engine'
        engine=session.create('engine',old.isolation.ENGINE,['--mount',f'type=bind,src={directory},dst=/models,readonly'],
            ['-m','/models/'+first,'--alias','Qwen-Coder-Tools','--host','127.0.0.1','--port','8080','-t','16','-c','8192','-np','1','-b','128','-ub','128','--jinja'],
            memory=96*1024**3,cpus=None,mounts={'/models':(str(directory),False)})
        print('Emergency stop (isolated CODER-108 engine): docker stop -t 3',engine,flush=True);old.isolation.docker('start',engine)
        client=session.create('http',old.isolation.NODE,[],['sleep','2700'],network='container:'+engine,memory=192*1024**2,cpus=1,uid='65534:65534');old.isolation.docker('start',client)
        report['engine_phase']='load-engine';deadline=time.monotonic()+600
        while True:
            session.guard()
            if not json.loads(old.isolation.docker('inspect',engine))[0]['State']['Running']:raise ValueError('Owned continuation engine exited')
            result=old.compatibility.request(session,client,'/health','health')
            if result.get('status')==200 and result.get('body')=={'status':'ok'}:
                report['engine_phase']='ready';print('Next ready: bounded counted no-op recovery continuation',flush=True);return client
            if time.monotonic()>=deadline:raise TimeoutError('Continuation engine readiness deadline exceeded')
            time.sleep(5)


def evaluate(base,work):
    r={'stage':'counted-noop-mobile-continuation-108','passed':False,'integration_controls_passed':False,'episode_completed':False,
        'development_passed':False,'independent_acceptance_passed':False,'models_evaluated':False,'model_final_requested':False,
        'model_qualified':False,'candidate_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
        'production_services_changed':False,'repository_files_edited':False,'real_native_files_modified':False,'historical_attempt_changed':False,
        'known_assisted_continuation':True,'fresh_task_in_recorded_lab':False,'original_first_attempt_passed':False,'original_trial_passed':False,
        'previous_model_attempt_on_this_task':True,'previous_assisted_trial_passed':False,'supplemental_observations_required':True,'unseen_task_qualified':False,'max_model_requests':8,'max_submissions':2,'max_repairs':1,'max_submission_attempts':2,'noops_consume_attempts':True,
        'runtime_image':old.isolation.NODE,'scoped_paths':list(PATHS),'test_profile':PROFILE,'task_contract_sha256':old.sha(task.CONTRACT.encode()),'request_profile':PROFILE,'status':'blocked'}
    frozen=snapshot();controller=None;tool=None;e=None;trace=Trace(r);before=None;initial=None
    try:
        with trace.phase('bind_evidence'):
            initial,binding=bind_controls(base);r['qualified_noop_binding']=binding;r['initial_source_sha256']=file_hashes(initial);r['initial_bundle_sha256']=bundle_hash(initial)
            controller=Benchmark(base,work);controller.runner.write_bytes((ROOT/'mobile-policy-worker.mjs').read_bytes());original=controller.session.source_guard
            def guard():
                old.acquisition.guard(base,base/'models');original()
                if snapshot()!=frozen or old.sha(controller.runner.read_bytes())!=frozen['mobile-policy-worker.mjs'] or old.sha(controller.syntax_worker.read_bytes())!=frozen['mobile-syntax-worker.mjs']:raise ValueError('Continuation source/runtime changed')
            controller.session.source_guard=guard;r['profile_sha256']=old.sha(json.dumps({'files':frozen,'qualified_noop':binding},sort_keys=True).encode());tool=ObservedTool(controller,r['profile_sha256'])
        with trace.phase('development_tests'):
            r['offline_native_controls']=controls(controller,tool,work,initial);r['integration_controls_passed']=True
            before=counts(tool,controller);r['controlled_execution_counts']=before
        with trace.phase('bind_evidence'):e=NoopEpisode(controller,tool,'actual-agent',initial)
        client=ready_engine(controller,base,r);run_model(controller.session,client,e,work,r)
        with trace.phase('independent_acceptance',submission=e.edits or None):
            if r['terminal_receipt'].get('status')=='blocked_unchanged_submission':
                final,private=r['terminal_receipt'],None
                r['noop_budget_exhausted']=True
            else:final,private=independent(controller,e,r['terminal_receipt'],'final-independent')
            r['terminal_receipt']=final;r['status']=final['status']
            if private is not None:r['independent_acceptance']=private;r['independent_acceptance_passed']=final['independent_passed']
            if not final['development_passed']:r['stop_reason']='Two-attempt assisted development budget ended; no-op attempts included'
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
            r.update(submission_attempts_used=e.submission_attempts,unchanged_rejections=len(e.unchanged_rejections),rejected_submissions=e.unchanged_rejections,first_attempt_development_passed=(e.development_reports[0]['result']['passed'] if e.development_reports and not e.unchanged_rejections else False),submissions=e.submissions,submissions_started=e.edits,repairs_used=max(0,e.edits-1),development_reports=e.development_reports,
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
                old.acquisition.guard(base,base/'models');check_initial,check_binding=bind_controls(base)
                if check_initial!=initial or check_binding!=r.get('qualified_noop_binding') or snapshot()!=frozen:raise ValueError('Final continuation lineage differs')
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
        print('Counted no-op model continuation passed:',r['passed'],'| status:',r['status'],'| both pauses remain required.',flush=True)
    return r


def main():
    os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);base=p.parse_args().base.absolute()
    old.acquisition.guard(base,base/'models');bind_controls(base);old.compatibility.read_acquisition(base);old.compatibility.verify_images()
    with os.fdopen(old.acquisition.private_open(base/'fbm-coder-19/worker.lock',os.O_RDWR|os.O_CREAT),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (base/'coder-tools/coder-108-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='mobile-noop-model.',dir=base/'coder-tools'));marker.write(str(work)+'\n')
        print('=== CODER-108: actual counted no-op recovery continuation ===',flush=True);print('Evidence:',work,flush=True)
        if not evaluate(base,work)['passed']:raise SystemExit(1)

if __name__=='__main__':
    def stopped(*_):raise InterruptedError('Mobile continuation interrupted')
    signal.signal(signal.SIGTERM,stopped);main()
