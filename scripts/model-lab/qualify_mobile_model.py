"""CODER-101: one bounded actual native two-file mobile model trial."""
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
import qualify_mobile_bundle as previous
from mobile_bundle_episode import BundleTool,BundleEpisode,independent,terminal_receipt,bundle_hash,file_hashes
from mobile_bundle_request import packet as compact_packet,verify_usage,PROFILE as REQUEST_PROFILE
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME
from diagnostic_native_episode import process_choice
from episode_diagnostics import Trace
import required_tool_policy as policy

task=previous.task;old=previous.old;ROOT=Path(__file__).resolve().parent
PATH='coder-tools/mobile-bundle-integration.gduvlful/manifest.json'
SHA='ab4a718f199c4afadc85b69f9ad9489f06301d7999121cb80a3073c5f6af34ee'
PROFILE_SHA='2e443365a112bea32a2a13d7c17ddb632fa215b3cc1df75316afe98e8b2d8924'


def bind_integration(base):
    raw=old.reuse.read_artifact(base,PATH)
    if old.sha(raw)!=SHA:raise ValueError('Exact qualified native bundle receipt differs')
    r=json.loads(raw);root=(base/PATH).parent;binding=previous.bind_component(base);files=previous.snapshot();origin=task.origin()
    profile=old.sha(json.dumps({'files':files,'repository_source':origin,'qualified_component':binding},sort_keys=True).encode())
    wanted={'stage':'controlled-native-mobile-bundle-100','passed':True,'native_integration_fixture_passed':True,
        'models_evaluated':False,'model_requests_started':0,'model_generations':0,'controlled_native_turns':8,
        'controlled_native_calls':10,'controlled_submissions':3,'repository_files_edited':False,'historical_attempt_changed':False,
        'model_qualified':False,'candidate_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
        'production_services_changed':False,'real_docker_compose_executed':False,'real_native_files_modified':False,
        'known_mobile_task_family':True,'owned_containers_cleaned':True,'status':'offline_native_bundle_integration_only',
        'max_submissions_per_episode':2,'max_repairs_per_episode':1,'max_native_calls_per_episode':8}
    if (any(type(r.get(k)) is not type(v) or r.get(k)!=v for k,v in wanted.items())
            or any(r.get(k) for k in ('error_type','cleanup_error_type','guard_error_type')) or r['source_sha256']!=files
            or r['qualified_component_binding']!=binding or r['repository_source']!=origin or r['profile_sha256']!=profile or profile!=PROFILE_SHA
            or r['task_contract_sha256']!=previous.CONTRACT_SHA or r['runtime_image']!=old.isolation.NODE
            or r['scoped_paths']!=[task.ENTRY,task.HELPER] or r['actual_execution_counts']!={'public':5,'independent':2}
            or r['controls']['passed'] is not True or set(r['controls']['cases'])!={'one-bundle','helper-repair'}):raise ValueError('Native bundle integration lineage differs')
    def read(name):
        data=old.reuse.read_artifact(root,name)
        if old.sha(data)!=r['files'].get(name):raise ValueError('Native integration artifact changed')
        return data
    ref=task.reference();expected_hashes=file_hashes(ref);expected_bundle=bundle_hash(ref)
    for label,submissions,turns,calls in (('one-bundle',1,3,4),('helper-repair',2,5,6)):
        case=r['controls']['cases'][label];terminal=case['terminal']
        if (case['models_evaluated'] is not False or case['submissions']!=submissions or case['turns']!=turns or case['native_calls']!=calls
                or case['denied_before_submission']!=['partial','outside','stale','unchanged'] or case['private_repeat_rejected'] is not True
                or terminal['origin']!='host-derived-bundle-terminal-v1' or terminal['profile_sha256']!=profile
                or terminal['source_sha256']!=expected_hashes or terminal['bundle_sha256']!=expected_bundle
                or terminal['submissions']!=submissions or terminal['development_passed'] is not True
                or terminal['independent_passed'] is not True or terminal['acceptance_finalized'] is not True
                or terminal['model_final_requested'] is not False):raise ValueError('Controlled native case differs')
        private=json.loads(read('controlled-'+label+'-private/host-verification.json'))
        if private!=case['independent'] or not task.complete(private,True):raise ValueError('Native private control differs')
        history=json.loads(read('controlled-'+label+'-history.json'))
        if len(history)!=calls or history[-1]['result']['current_snapshot_id']!=terminal['snapshot_id'] or history[-1]['result']['result']['bundle_sha256']!=expected_bundle:raise ValueError('Native history/terminal differs')
        for path in ref:
            if old.sha(read('control-'+label+'-revision-'+str(submissions)+'/source/'+path))!=expected_hashes[path]:raise ValueError('Native reference source differs')
    return {'path':str(base/PATH),'sha256':SHA,'profile_sha256':profile,'task_contract_sha256':previous.CONTRACT_SHA,
        'scoped_paths':[task.ENTRY,task.HELPER],'historical_attempts_preserved':True}


def snapshot():return {**previous.snapshot(),**{n:old.sha((ROOT/n).read_bytes()) for n in ('mobile_bundle_request.py','qualify_mobile_model.py')}}

class Benchmark(previous.Benchmark):
    def __init__(self,base,work):
        super().__init__(base,work);self.session.owner='coder-mobile-model-101';self.session.label='bmc.owner=coder-mobile-model-101'
        self.session.prefix='bmc-coder-mobile-model-101-'+work.name.rsplit('.',1)[-1]

def native(name,args,ident):return previous.native(name,args,ident)

def controls(controller,tool,work):
    cases={}
    for label,repair in (('one-bundle',False),('helper-repair',True)):
        e=BundleEpisode(controller,tool,'rq-'+label,task.baseline());history=[];ids=set();packets=[]
        for turn in range(1,9):
            if terminal_receipt(e) is not None:break
            packet,state=compact_packet(e)
            if any(g in json.dumps(packet) for g in task.PRIVATE_GROUPS):raise ValueError('Private groups leaked into compact request')
            if len(packet['messages'])!=2 or ('files' in state)!=e.read:raise ValueError('Unexpected request history/source release')
            allowed=e.available();ident=label+'-'+str(turn)
            if READ in allowed:
                choice=native(READ,{'snapshot_id':e.sid},ident+'-read')
                if NAME in allowed:choice['message']['tool_calls']+=native(NAME,{'snapshot_id':e.sid},ident+'-test')['message']['tool_calls']
            elif SUBMIT in allowed:
                files=task.mutations()['unsafe-build'] if repair and e.edits==0 else task.reference()
                choice=native(SUBMIT,{'parent_snapshot_id':e.sid,'files':files},ident+'-submit')
            else:choice=native(NAME,{'snapshot_id':e.sid},ident+'-test')
            policy.require_native_choice(choice,allowed)
            if process_choice(choice,e,ids,history,{},turn):raise ValueError('Unexpected fixture final response')
            packets.append({'snapshot_id':state['snapshot_id'],'wire_bytes':len(json.dumps(packet,ensure_ascii=False).encode()),'source_included':'files' in state,'max_tokens':packet['max_tokens']})
        receipt=terminal_receipt(e);final,private=independent(controller,e,receipt,'rq-'+label+'-private')
        if not final['development_passed'] or not final['independent_passed']:raise ValueError('Compact request integration failed')
        (work/('controlled-request-'+label+'.json')).write_text(json.dumps({'packets':packets,'history':history},indent=2)+'\n')
        cases[label]={'models_evaluated':False,'scope':'trusted native choices/current-state packet controls, not model work','packets':packets,'terminal':final,'independent':private}
    return {'passed':True,'cases':cases}

def run_model(session,client,e,work,report):
    history=[];ids=set();trace=Trace(report)
    def finish():
        with trace.phase('development_tests',submission=e.edits or None):
            receipt=terminal_receipt(e)
            if receipt is None:return False
            report.update(episode_completed=True,development_passed=receipt['development_passed'],terminal_receipt=receipt,
                completion_origin='host-derived-bundle-terminal-v1',model_final_requested=False)
            (work/'host-terminal.json').write_text(json.dumps(receipt,indent=2)+'\n');return True
    for turn in range(1,9):
        if finish():return
        with trace.phase('model_request',turn=turn,submission=e.edits or None):
            packet,state=compact_packet(e);allowed=e.available();limit=packet['max_tokens'];session.guard()
            directory=work/('turn-'+str(turn));directory.mkdir();(directory/'request.json').write_text(json.dumps(packet,ensure_ascii=False))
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
    # Same pinned engine, weights, sampler and resource/transport profile as CODER-81.
    # Replace only the operator label; the guards/code hash separately bind this wrapper.
    session=controller.session
    with Trace(report).phase('bind_evidence'):
        report['engine_phase']='verify-existing-shards'
        directory=old.compatibility.verify_model(base,session.guard)
        report['available_ram_before_start']=old.compatibility.memory_available();first=old.acquisition.artifacts()[0]['name']
        report['engine_phase']='create-engine'
        engine=session.create('engine',old.isolation.ENGINE,['--mount',f'type=bind,src={directory},dst=/models,readonly'],
            ['-m','/models/'+first,'--alias','Qwen-Coder-Tools','--host','127.0.0.1','--port','8080','-t','16','-c','8192','-np','1','-b','128','-ub','128','--jinja'],
            memory=96*1024**3,cpus=None,mounts={'/models':(str(directory),False)})
        print('Emergency stop (isolated CODER-101 engine): docker stop -t 3',engine,flush=True)
        old.isolation.docker('start',engine)
        client=session.create('http',old.isolation.NODE,[],['sleep','2700'],network='container:'+engine,memory=192*1024**2,cpus=1,uid='65534:65534')
        old.isolation.docker('start',client)
        report['engine_phase']='load-engine'
        deadline=time.monotonic()+600
        while True:
            session.guard()
            if not json.loads(old.isolation.docker('inspect',engine))[0]['State']['Running']:raise ValueError('Owned diagnostic engine exited')
            result=old.compatibility.request(session,client,'/health','health')
            if result.get('status')==200 and result.get('body')=={'status':'ok'}:
                report['engine_phase']='ready'
                print('Next ready: actual native two-file mobile trial',flush=True);return client
            if time.monotonic()>=deadline:raise TimeoutError('Diagnostic engine readiness deadline exceeded')
            time.sleep(5)



def evaluate(base,work,binding):
    r={'stage':'native-mobile-bundle-model-trial-101','passed':False,'integration_controls_passed':False,'episode_completed':False,
        'development_passed':False,'independent_acceptance_passed':False,'models_evaluated':False,'model_final_requested':False,
        'completion_origin':'host-derived-bundle-terminal-v1','model_final_reporting_qualified':False,'model_qualified':False,'candidate_qualified':False,
        'worker_connected':False,'automatic_coding_enabled':False,'production_services_changed':False,'known_assisted_continuation':False,
        'fresh_task_in_recorded_lab':True,'repository_files_edited':False,'real_docker_compose_executed':False,'previous_model_attempt_on_this_task':False,'unseen_task_qualified':False,
        'runtime_image':old.isolation.NODE,'scoped_paths':[task.ENTRY,task.HELPER],'qualified_bundle_integration':binding,'request_profile':REQUEST_PROFILE,'known_mobile_task_family':True,'real_native_files_modified':False,'max_model_requests':8,'max_submissions':2,'max_repairs':1,'status':'blocked'}
    frozen=snapshot();trace=Trace(r);controller=None;tool=None;e=None;before=(0,0,0,0)
    try:
        with trace.phase('bind_evidence'):
            r['repository_source']=task.origin();controller=Benchmark(base,work);controller.runner.write_bytes((ROOT/'mobile-policy-worker.mjs').read_bytes())
            original=controller.session.source_guard
            def guard():
                old.acquisition.guard(base,base/'models');original()
                if (snapshot()!=frozen or old.sha(controller.runner.read_bytes())!=frozen['mobile-policy-worker.mjs'] or task.origin()!=r['repository_source']):raise ValueError('Native repository profile/runtime changed')
            controller.session.source_guard=guard
            profile=old.sha(json.dumps({'files':frozen,'qualified_bundle_integration':binding},sort_keys=True).encode());r['profile_sha256']=profile
            tool=BundleTool(controller,profile)
        with trace.phase('development_tests'):
            r['offline_native_controls']=controls(controller,tool,work);r['integration_controls_passed']=True
            before=(tool.executions,tool.parse_executions,tool.behavioral_executions,controller.counts['independent'])
            r['controlled_execution_counts']=dict(zip(('snapshots','parses','behavioral','independent'),before))
        with trace.phase('bind_evidence'):e=BundleEpisode(controller,tool,'actual-agent',task.baseline())
        client=ready_engine(controller,base,r);run_model(controller.session,client,e,work,r)
        with trace.phase('independent_acceptance',submission=e.edits):
            final,private=independent(controller,e,r['terminal_receipt'],'final-independent')
            r['terminal_receipt']=final
            if private is not None:r['independent_acceptance']=private;r['independent_acceptance_passed']=final['independent_passed']
            r['status']=final['status']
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
            total=(tool.executions,tool.parse_executions,tool.behavioral_executions,controller.counts['independent'])
            r['total_execution_counts']=dict(zip(('snapshots','parses','behavioral','independent'),total))
            if e is not None:r['actual_model_execution_counts']=dict(zip(('snapshots','parses','behavioral','independent'),(a-b for a,b in zip(total,before))))
        if e is not None:
            r.update(submissions=e.submissions,submissions_started=e.edits,repairs_used=max(0,e.edits-1),development_reports=e.development_reports,
                final_snapshot_id=e.sid,final_source_sha256=file_hashes(e.files),final_bundle_sha256=bundle_hash(e.files),
                first_submission_development_passed=e.development_reports[0]['result']['passed'] if e.development_reports else None)
            patch=''.join(''.join(difflib.unified_diff(task.baseline()[path].splitlines(True),e.files[path].splitlines(True),fromfile='/dev/null' if path==task.HELPER else 'a/'+path,tofile='b/'+path)) for path in (task.ENTRY,task.HELPER))
            (work/'candidate.patch').write_text(patch)

        try:
            with trace.phase('cleanup'):
                if controller is not None:controller.close()
                r['owned_containers_cleaned']=True
        except BaseException as error:r['owned_containers_cleaned']=False;r['cleanup_error_type']=type(error).__name__
        try:
            with trace.phase('final_guards'):
                old.acquisition.guard(base,base/'models')
                if bind_integration(base)!=binding or snapshot()!=frozen:raise ValueError('Final repository script lineage differs')
                for gate in getattr(controller,'gates',[]):gate.current()
        except BaseException as error:r['guard_error_type']=type(error).__name__
        r['passed']=(r['integration_controls_passed'] and r['models_evaluated'] and r['episode_completed'] and r['development_passed']
            and r['independent_acceptance_passed'] and r.get('owned_containers_cleaned') is True
            and not any(k in r for k in ('error_type','cleanup_error_type','guard_error_type')))
        if not r['passed']:r['status']='blocked'
        if 'terminal_receipt' in r:
            r['terminal_receipt']['acceptance_finalized']=r['passed']
            if not r['passed']:r['terminal_receipt']['status']='blocked'
            (work/'host-terminal.json').write_text(json.dumps(r['terminal_receipt'],indent=2)+'\n')
        r['source_sha256']=frozen;r['files']={str(p.relative_to(work)):old.sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(r,indent=2)+'\n')
        print('Manifest:',work/'manifest.json',flush=True)
        print('Native mobile bundle trial passed:',r['passed'],'| status:',r['status'],flush=True)
        print('Both pauses remain required; no broad qualification or production change.',flush=True)
    return r


def main():
    os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);args=p.parse_args();base=args.base.absolute()
    old.acquisition.guard(base,base/'models');binding=bind_integration(base)
    old.compatibility.read_acquisition(base);old.compatibility.verify_images()
    with os.fdopen(old.acquisition.private_open(base/'fbm-coder-19/worker.lock',os.O_RDWR|os.O_CREAT),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (base/'coder-tools/coder-101-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='mobile-model-trial.',dir=base/'coder-tools'));marker.write(str(work)+'\n')
        print('=== CODER-101: actual native two-file mobile model trial ===',flush=True);print('Evidence:',work,flush=True)
        if not evaluate(base,work,binding)['passed']:raise SystemExit(1)


if __name__=='__main__':
    def stopped(*_):raise InterruptedError('Native repository trial interrupted')
    signal.signal(signal.SIGTERM,stopped);main()
