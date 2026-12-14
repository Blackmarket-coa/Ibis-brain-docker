"""CODER-104: bounded actual local-model continuation with qualified compiler feedback."""
import argparse
import difflib
import fcntl
import json
import os
from pathlib import Path
import signal
import tempfile
import time
import qualify_mobile_compiler as previous
import qualify_mobile_model as transport
from mobile_compiler_episode import CompilerTool,CompilerEpisode,verified_syntax
from mobile_bundle_episode import terminal_receipt,independent,bundle_hash,file_hashes,PATHS
from episode_diagnostics import Trace

old=previous.old;task=previous.task;ROOT=Path(__file__).resolve().parent
PATH='coder-tools/mobile-compiler-integration.gb73ijy1/manifest.json'
SHA='e60c347c0f259ea9a3ddea2f09c03988e54cb93d29bfb8a9b9c5ba87808c71d2'
PROFILE_SHA='56fb5b587e83183dc03b4f85f0f8465784872b9323acc9f07dd462bc37c2edd9'


def bind_compiler(base):
    raw=old.reuse.read_artifact(base,PATH)
    if old.sha(raw)!=SHA:raise ValueError('Exact native compiler integration receipt differs')
    r=json.loads(raw);root=(base/PATH).parent;initial,binding=previous.bind_audit(base);files=previous.snapshot()
    profile=old.sha(json.dumps({'files':files,'qualified_audit':binding},sort_keys=True).encode())
    wanted={'stage':'controlled-native-mobile-compiler-103','passed':True,'native_compiler_integration_passed':True,
        'models_evaluated':False,'model_requests_started':0,'model_generations':0,'model_qualified':False,'candidate_qualified':False,
        'automatic_coding_enabled':False,'worker_connected':False,'production_services_changed':False,'historical_attempt_changed':False,
        'generated_repair':False,'repository_files_edited':False,'real_native_files_modified':False,'known_assisted_task':True,
        'status':'offline_compiler_native_integration_only','max_submissions_per_episode':2,'max_repairs_per_episode':1,
        'max_native_calls_per_episode':8,'controlled_native_turns':8,'controlled_native_calls':10,'controlled_submissions':3,'owned_containers_cleaned':True}
    if (any(type(r.get(k)) is not type(v) or r.get(k)!=v for k,v in wanted.items())
        or any(r.get(k) for k in ('error_type','cleanup_error_type','guard_error_type')) or r['source_sha256']!=files
        or r['qualified_audit_binding']!=binding or r['profile_sha256']!=profile or profile!=PROFILE_SHA
        or r['actual_execution_counts']!={'snapshots':5,'parses':5,'behavioral':3,'independent':2,'modules_parsed':10}
        or r['task_contract_sha256']!=old.sha(task.CONTRACT.encode()) or r['runtime_image']!=old.isolation.NODE
        or r['scoped_paths']!=list(PATHS) or r['test_profile']!=previous.PROFILE or r['controls']['passed'] is not True
        or set(r['controls']['cases'])!={'one-fix','helper-repair'}):raise ValueError('Qualified compiler integration lineage differs')
    def read(name):
        data=old.reuse.read_artifact(root,name)
        if old.sha(data)!=r['files'].get(name):raise ValueError('Compiler integration artifact changed')
        return data
    ref=task.reference();compiler_observations=[]
    for label,submissions,turns,calls,first_pass in (('one-fix',1,3,4,True),('helper-repair',2,5,6,False)):
        case=r['controls']['cases'][label];terminal=case['terminal'];history=json.loads(read('controlled-'+label+'-history.json'));packets=json.loads(read('controlled-'+label+'-packets.json'))
        if (case['models_evaluated'] is not False or case['submissions']!=submissions or case['turns']!=turns or case['native_calls']!=calls
            or case['first_submission_passed'] is not first_pass or case['private_repeat_rejected'] is not True
            or len(history)!=calls or len(packets)!=turns or any(len(p['messages'])!=2 for p in packets)
            or terminal['origin']!='host-derived-bundle-terminal-v1' or terminal['profile_sha256']!=profile
            or terminal['source_sha256']!=file_hashes(ref) or terminal['bundle_sha256']!=bundle_hash(ref) or terminal['submissions']!=submissions
            or terminal['development_passed'] is not True or terminal['independent_passed'] is not True
            or terminal['acceptance_finalized'] is not True or terminal['model_final_requested'] is not False
            or history[-1]['result']['current_snapshot_id']!=terminal['snapshot_id']):raise ValueError('Controlled compiler terminal/history differs')
        tests=[h for h in history if h['tool']=='run_acceptance']
        if len(tests)!=submissions+1 or tests[0]['result']['result']['failure_code']!='candidate_syntax_invalid':raise ValueError('Missing executed initial compiler feedback')
        verified_syntax(tests[0]['result']['result']['syntax'],initial)
        if tests[0]['result']['result']['source_sha256']!=file_hashes(initial) or tests[0]['execution_performed'] is not True:raise ValueError('Initial rejected checkpoint differs')
        final=tests[-1]['result']['result']
        if final['source_sha256']!=file_hashes(ref) or final['bundle_sha256']!=bundle_hash(ref) or final['passed'] is not True or final['kind']!='behavioral':raise ValueError('Controlled public pass differs')
        verified_syntax(final['syntax'],ref)
        expected_sources=[initial,ref] if submissions==1 else [initial,task.mutations()['unknown-flag'],ref]
        for index,(test,source) in enumerate(zip(tests,expected_sources)):
            feedback=test['result']['result'];verified_syntax(feedback['syntax'],source);compiler_observations.append((source,feedback['syntax']))
            if feedback['source_sha256']!=file_hashes(source) or feedback['bundle_sha256']!=bundle_hash(source) or test['execution_performed'] is not True:raise ValueError('Executed compiler source differs')
            directory='cf-'+label+('-initial' if index==0 else '-revision-'+str(index))+'/source/'
            if any(read(directory+p).decode()!=source[p] for p in PATHS):raise ValueError('Controlled intermediate source differs')
        edits=[h for h in history if h['tool']=='submit_candidate']
        if len(edits)!=submissions or any(h['args']['files']!=source for h,source in zip(edits,expected_sources[1:])):raise ValueError('Controlled native applied bundle differs')
        private=json.loads(read('cf-'+label+'-private/host-verification.json'))
        if private!=case['independent'] or not task.complete(private,True):raise ValueError('Controlled private report differs')
        for p in PATHS:
            if read('cf-'+label+'-initial/source/'+p).decode()!=initial[p] or read('cf-'+label+'-revision-'+str(submissions)+'/source/'+p).decode()!=ref[p]:raise ValueError('Controlled initial/final source differs')
    for index,(source,diagnostic) in enumerate(compiler_observations,1):
        raw_diagnostic=json.loads(read('compiler-'+str(index)+'/syntax.json'))
        if verified_syntax(raw_diagnostic,source)!=diagnostic:raise ValueError('Controlled raw compiler report differs')
    for index,expected in ((2,True),(4,False),(5,True)):
        if task.complete(json.loads(read('bundle-test-'+str(index)+'/host-verification.json'))) is not expected:raise ValueError('Controlled behavior verdict differs')
    return initial,{'path':str(base/PATH),'sha256':SHA,'profile_sha256':profile,'task_contract_sha256':old.sha(task.CONTRACT.encode()),
        'initial_bundle_sha256':bundle_hash(initial),'historical_attempts_preserved':True,'original_trial_passed':False}


def snapshot():return {**previous.snapshot(),'qualify_mobile_continuation.py':old.sha((ROOT/'qualify_mobile_continuation.py').read_bytes())}

class Benchmark(previous.Benchmark):
    def __init__(self,base,work):
        super().__init__(base,work);self.session.owner='coder-mobile-continuation-104';self.session.label='bmc.owner=coder-mobile-continuation-104';self.session.prefix='bmc-coder-mobile-continuation-104-'+work.name.rsplit('.',1)[-1]

# Reuse the qualified actual native transport, compact packets, sampler/usage and phase checks.
run_model=transport.run_model


def ready_engine(controller,base,report):
    session=controller.session
    with Trace(report).phase('bind_evidence'):
        report['engine_phase']='verify-existing-shards';directory=old.compatibility.verify_model(base,session.guard)
        report['available_ram_before_start']=old.compatibility.memory_available();first=old.acquisition.artifacts()[0]['name'];report['engine_phase']='create-engine'
        engine=session.create('engine',old.isolation.ENGINE,['--mount',f'type=bind,src={directory},dst=/models,readonly'],
            ['-m','/models/'+first,'--alias','Qwen-Coder-Tools','--host','127.0.0.1','--port','8080','-t','16','-c','8192','-np','1','-b','128','-ub','128','--jinja'],
            memory=96*1024**3,cpus=None,mounts={'/models':(str(directory),False)})
        print('Emergency stop (isolated CODER-104 engine): docker stop -t 3',engine,flush=True);old.isolation.docker('start',engine)
        client=session.create('http',old.isolation.NODE,[],['sleep','2700'],network='container:'+engine,memory=192*1024**2,cpus=1,uid='65534:65534');old.isolation.docker('start',client)
        report['engine_phase']='load-engine';deadline=time.monotonic()+600
        while True:
            session.guard()
            if not json.loads(old.isolation.docker('inspect',engine))[0]['State']['Running']:raise ValueError('Owned continuation engine exited')
            result=old.compatibility.request(session,client,'/health','health')
            if result.get('status')==200 and result.get('body')=={'status':'ok'}:
                report['engine_phase']='ready';print('Next ready: bounded compiler-assisted continuation',flush=True);return client
            if time.monotonic()>=deadline:raise TimeoutError('Continuation engine readiness deadline exceeded')
            time.sleep(5)


def counts(tool,controller):return dict(zip(('snapshots','parses','behavioral','independent','modules_parsed'),(tool.executions,tool.parse_executions,tool.behavioral_executions,controller.counts['independent'],controller.modules_parsed)))


def evaluate(base,work):
    r={'stage':'compiler-assisted-mobile-continuation-104','passed':False,'integration_controls_passed':False,'episode_completed':False,
        'development_passed':False,'independent_acceptance_passed':False,'models_evaluated':False,'model_final_requested':False,
        'model_qualified':False,'candidate_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
        'production_services_changed':False,'repository_files_edited':False,'real_native_files_modified':False,'historical_attempt_changed':False,
        'known_assisted_continuation':True,'fresh_task_in_recorded_lab':False,'original_first_attempt_passed':False,'original_trial_passed':False,
        'previous_model_attempt_on_this_task':True,'unseen_task_qualified':False,'max_model_requests':8,'max_submissions':2,'max_repairs':1,
        'runtime_image':old.isolation.NODE,'scoped_paths':list(PATHS),'test_profile':previous.PROFILE,'task_contract_sha256':old.sha(task.CONTRACT.encode()),'request_profile':transport.REQUEST_PROFILE,'status':'blocked'}
    frozen=snapshot();controller=None;tool=None;e=None;trace=Trace(r);before=None;initial=None
    try:
        with trace.phase('bind_evidence'):
            initial,binding=bind_compiler(base);r['qualified_compiler_binding']=binding;r['initial_source_sha256']=file_hashes(initial);r['initial_bundle_sha256']=bundle_hash(initial)
            controller=Benchmark(base,work);controller.runner.write_bytes((ROOT/'mobile-policy-worker.mjs').read_bytes());original=controller.session.source_guard
            def guard():
                old.acquisition.guard(base,base/'models');original()
                if snapshot()!=frozen or old.sha(controller.runner.read_bytes())!=frozen['mobile-policy-worker.mjs'] or old.sha(controller.syntax_worker.read_bytes())!=frozen['mobile-syntax-worker.mjs']:raise ValueError('Continuation source/runtime changed')
            controller.session.source_guard=guard;r['profile_sha256']=old.sha(json.dumps({'files':frozen,'qualified_compiler':binding},sort_keys=True).encode());tool=CompilerTool(controller,r['profile_sha256'])
        with trace.phase('development_tests'):
            r['offline_native_controls']=previous.controls(controller,tool,work,initial);r['integration_controls_passed']=True
            before=counts(tool,controller);r['controlled_execution_counts']=before
        with trace.phase('bind_evidence'):e=CompilerEpisode(controller,tool,'actual-agent',initial)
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
                old.acquisition.guard(base,base/'models');check_initial,check_binding=bind_compiler(base)
                if check_initial!=initial or check_binding!=r.get('qualified_compiler_binding') or snapshot()!=frozen:raise ValueError('Final continuation lineage differs')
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
        print('Assisted mobile continuation passed:',r['passed'],'| status:',r['status'],'| both pauses remain required.',flush=True)
    return r


def main():
    os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);base=p.parse_args().base.absolute()
    old.acquisition.guard(base,base/'models');bind_compiler(base);old.compatibility.read_acquisition(base);old.compatibility.verify_images()
    with os.fdopen(old.acquisition.private_open(base/'fbm-coder-19/worker.lock',os.O_RDWR|os.O_CREAT),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (base/'coder-tools/coder-104-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='mobile-compiler-continuation.',dir=base/'coder-tools'));marker.write(str(work)+'\n')
        print('=== CODER-104: actual bounded compiler-assisted continuation ===',flush=True);print('Evidence:',work,flush=True)
        if not evaluate(base,work)['passed']:raise SystemExit(1)

if __name__=='__main__':
    def stopped(*_):raise InterruptedError('Mobile continuation interrupted')
    signal.signal(signal.SIGTERM,stopped);main()
