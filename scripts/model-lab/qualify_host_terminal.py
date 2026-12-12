"""CODER-93/94: host-derived terminal receipts; offline controls then optional actual trial."""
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
import audit_saved_evidence_candidate as audit
import qualify_evidence_episode as previous
from evidence_test_tool import EvidenceTestTool
from snapshot_bound_episode import SnapshotBoundEpisode
from diagnostic_native_episode import process_choice
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME
from episode_diagnostics import Trace
from host_terminal import terminal_receipt,independent_terminal

old=previous.old;ROOT=Path(__file__).resolve().parent
PATH='coder-tools/saved-candidate-audit.iqo56xk_/manifest.json'
SHA='974ab1036e0f425e410a4c218453b86b40075f251a209c8ce0b804f84a5a3f7b'


def bind_audit(base):
    raw=old.reuse.read_artifact(base,PATH)
    if old.sha(raw)!=SHA:raise ValueError('Exact saved-candidate audit receipt differs')
    r=json.loads(raw);root=(base/PATH).parent;candidate,historical=audit.bind_saved(base)
    required={'stage':'offline-saved-candidate-audit-92','passed':True,'audit_completed':True,'candidate_checks_passed':True,
        'models_evaluated':False,'model_requests_started':0,'model_generations':0,'source_edited':False,'historical_attempt_changed':False,
        'candidate_qualified':False,'model_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
        'production_services_changed':False,'owned_containers_cleaned':True}
    if (any(type(r.get(k)) is not type(v) or r.get(k)!=v for k,v in required.items()) or any(r.get(k) for k in ('error_type','cleanup_error_type','guard_error_type'))
            or r['source_sha256']!=audit.snapshot() or r['historical_binding']!=historical):raise ValueError('Expected exact complete successful independent audit')
    def read(name):
        data=old.reuse.read_artifact(root,name)
        if old.sha(data)!=r['files'].get(name):raise ValueError('Audit source/host report changed')
        return data
    if read('saved-model-candidate/source/fresh-cache.mjs').decode()!=candidate:raise ValueError('Audited source differs')
    public=json.loads(read('test-run-3/host-verification.json'));private=json.loads(read('saved-independent/host-verification.json'))
    if not old.task.complete(public) or not old.final.complete(private) or private!=r['independent_result']:
        raise ValueError('Saved candidate public/private checks differ')
    summary=r['host_execution_summary'];actual=r['development_result']
    if (summary['snapshot_id']!=actual['snapshot_id'] or summary['source_sha256']!=audit.SOURCE_SHA
            or summary['development_passed'] is not True or summary['independent_passed'] is not True
            or actual['passed'] is not True or actual['syntax']['source_sha256']!=audit.SOURCE_SHA):raise ValueError('Host summary differs from actual audit')
    initial,_=previous.bind_evidence(base)
    return initial,{'path':str(base/PATH),'sha256':SHA,'historical_binding':historical,'candidate_checks_verified':True,
        'historical_episode_passed':False,'audited_source_sha256':audit.SOURCE_SHA}


def snapshot():return {**audit.snapshot(),**{n:old.sha((ROOT/n).read_bytes()) for n in ('host_terminal.py','qualify_host_terminal.py')}}


class Benchmark(previous.Benchmark):
    def __init__(self,base,work):
        super().__init__(base,work);self.session.owner='coder-host-terminal-94';self.session.label='bmc.owner=coder-host-terminal-94'
        self.session.prefix='bmc-coder-host-terminal-94-'+work.name.rsplit('.',1)[-1]


def native(name,args,ident):return previous.previous.integration.native(name,args,ident)


def controls(controller,tool,work,initial):
    results={}
    for label,passing in (('pass',True),('spent-failure',False)):
        e=SnapshotBoundEpisode(controller,tool,'control-'+label,initial);history=[];ids=set();turn=0
        def send(choice):
            nonlocal turn
            turn+=1
            if process_choice(choice,e,ids,history,{},turn):raise ValueError('Control unexpectedly used model final reporting')
        if terminal_receipt(e) is not None:raise ValueError('Unworked initial source was terminal')
        first=native(READ,{'snapshot_id':e.sid},label+'-read');first['message']['tool_calls']+=native(NAME,{'snapshot_id':e.sid},label+'-test-initial')['message']['tool_calls']
        send(first)
        if terminal_receipt(e) is not None:raise ValueError('Initial tests bypassed mandatory editing')
        for i in range(1,2 if passing else 3):
            text=old.task.REFERENCE if passing else initial+'\n// controlled invalid revision '+str(i)
            send(native(SUBMIT,{'parent_snapshot_id':e.sid,'source':text},label+'-submit-'+str(i)))
            if terminal_receipt(e) is not None:raise ValueError('Untested submitted source was terminal')
            send(native(NAME,{'snapshot_id':e.sid},label+'-test-'+str(i)))
            if not passing and i==1 and terminal_receipt(e) is not None:raise ValueError('Repair budget was skipped')
        receipt=terminal_receipt(e)
        if receipt is None or receipt['development_passed'] is not passing or receipt['model_final_requested'] is not False:
            raise ValueError('Host terminal verdict differs')
        # Terminal inspection must reject missing cached truth and a stale history binding.
        cached=tool.cache.pop(e.sid)
        try:
            try:terminal_receipt(e)
            except ValueError:pass
            else:raise AssertionError('Missing cache was accepted')
        finally:tool.cache[e.sid]=cached
        saved=e.development_reports[-1]['snapshot_id'];e.development_reports[-1]['snapshot_id']='0'*64
        try:
            try:terminal_receipt(e)
            except ValueError:pass
            else:raise AssertionError('Stale history was accepted')
        finally:e.development_reports[-1]['snapshot_id']=saved
        final,private=independent_terminal(controller,e,receipt,'controlled-'+label+'-independent')
        if (final['status']=='awaiting_review') is not passing or (private is None) is passing:raise ValueError('Independent terminal result differs')
        results[label]={'terminal':final,'native_turns':turn,'independent':private,'models_evaluated':False}
        (work/('controlled-'+label+'-history.json')).write_text(json.dumps(history,indent=2)+'\n')
    return {'passed':True,'cases':results,'scope':'controlled native replies and host receipts; not model output'}


def packet_messages(sid):
    messages=previous.previous.packet_messages(sid)
    tail='After passing tests or spending both submissions, return JSON only with exactly snapshot_id, passed, runtime_failure and sorted failed_groups matching the latest actual result.'
    if tail not in messages[0]['content']:raise ValueError('Original completion instruction differs')
    messages[0]['content']=messages[0]['content'].replace(tail,'The host ends generation after the required edit/test sequence reaches terminal state. Continue using the offered native tools; no model final summary is requested.')
    messages[1]['content']=messages[1]['content'].replace('Final answer uses the executed-summary fields below.','Execution status is generated by the host from verified tool receipts.')
    return messages


def run_model(session,client,e,work,report):
    messages=packet_messages(e.sid);history=[];ids=set();trace=Trace(report)
    def finish():
        with trace.phase('development_tests',submission=e.edits or None):
            receipt=terminal_receipt(e)
            if receipt is None:return False
            report.update(episode_completed=True,development_passed=receipt['development_passed'],terminal_receipt=receipt,
                completion_origin='host-derived-terminal-v1',model_final_requested=False)
            (work/'host-terminal.json').write_text(json.dumps(receipt,indent=2)+'\n');return True
    for turn in range(1,9):
        if finish():return
        with trace.phase('model_request',turn=turn,submission=e.edits or None):
            allowed=e.available();limit=3072 if SUBMIT in allowed else 768
            packet={'model':'Qwen-Coder-Tools','messages':messages,**old.prior.previous.sampling(),'max_tokens':limit,'stream':False,'cache_prompt':False}
            packet.update(previous.previous.tool_policy(e));wire=json.dumps(packet).encode()
            if len(wire)>48000:raise ValueError('Host-terminal context budget exceeded')
            session.guard();directory=work/('turn-'+str(turn));directory.mkdir();(directory/'request.json').write_bytes(wire)
            print('Next host-terminal turn',turn,'| allowed:',','.join(allowed),'| submissions:',e.edits,flush=True)
            with (directory/'request.json').open('rb') as inp,(directory/'response.json').open('wb') as out,(directory/'http.log').open('wb') as err:
                process=sp.Popen(['docker','exec','-i',client,'node','-e',old.isolation.HTTP,'post'],stdin=inp,stdout=out,stderr=err)
                try:session.wait(process,620)
                finally:
                    if process.poll() is None:process.kill();process.wait(timeout=10)
            raw=old.reuse.read_artifact(directory,'response.json')
            if len(raw)>2*1024**2:raise ValueError('Oversized host-terminal response')
            response=json.loads(raw);tokens=response.get('usage',{}).get('completion_tokens')
            if type(tokens) is not int or not 1<=tokens<=limit or len(response.get('choices',[]))!=1:raise ValueError('Incomplete bounded host-terminal response')
            old.effective_sampler(session,client,directory,limit);choice=response['choices'][0]
            previous.previous.require_native_choice(choice,allowed)
        before=len(history)
        if process_choice(choice,e,ids,history,report,turn):raise ValueError('A model final response cannot complete mandatory native work')
        (work/'tool-history.json').write_text(json.dumps(history,indent=2)+'\n')
        messages.append(choice['message'])
        for h in history[before:]:messages.append({'role':'tool','tool_call_id':h['id'],'content':json.dumps(h['result'])})
    if not finish():raise ValueError('Eight-request budget exhausted before terminal state')


def evaluate(base,work,binding,initial,with_model):
    report={'stage':'host-terminal-episode-93-94','passed':False,'integration_controls_passed':False,'actual_trial_enabled':with_model,
        'models_evaluated':False,'episode_completed':False,'development_passed':False,'independent_acceptance_passed':False,
        'completion_origin':'host-derived-terminal-v1','model_final_requested':False,'model_final_reporting_qualified':False,
        'model_qualified':False,'candidate_qualified':False,'worker_connected':False,'automatic_coding_enabled':False,'production_services_changed':False,
        'audit_binding':binding,'known_disclosed_task':True,'assisted_continuation':True,'unseen_task_qualified':False,'original_first_attempt_passed':False,
        'max_model_requests':8 if with_model else 0,'max_submissions':2,'max_repairs':1,'status':'blocked'}
    frozen=snapshot();trace=Trace(report);controller=None;tool=None;e=None;before=(0,0,0)
    try:
        with trace.phase('bind_evidence'):
            (work/'harness').mkdir();(work/'cache-worker.mjs').write_bytes((ROOT/'cache-worker.mjs').read_bytes());controller=Benchmark(base,work)
            original=controller.session.source_guard
            def guard():
                old.acquisition.guard(base,base/'models');original()
                if (snapshot()!=frozen or old.sha(controller.evidence_worker.read_bytes())!=frozen['syntax-evidence.mjs']
                        or old.sha(controller.runner.read_bytes())!=frozen['cache-worker.mjs']):raise ValueError('Host-terminal profile changed')
            controller.session.source_guard=guard;profile=old.sha(json.dumps({'files':frozen,'audit_binding':binding},sort_keys=True).encode())
            report['profile_sha256']=profile;tool=EvidenceTestTool(controller,profile)
        with trace.phase('development_tests'):
            report['offline_integration_controls']=controls(controller,tool,work,initial);report['integration_controls_passed']=True
            before=(tool.executions,tool.parse_executions,tool.behavioral_executions)
            report['controlled_execution_counts']={'snapshots':before[0],'parses':before[1],'behavioral':before[2]}
        if with_model:
            with trace.phase('bind_evidence'):e=SnapshotBoundEpisode(controller,tool,'actual-agent',initial)
            client=ready_engine(controller,base,report);run_model(controller.session,client,e,work,report)
            with trace.phase('independent_acceptance',submission=e.edits):
                final,private=independent_terminal(controller,e,report['terminal_receipt'],'final-independent')
                report['terminal_receipt']=final
                if private is not None:report['independent_acceptance']=private;report['independent_acceptance_passed']=final['independent_passed']
                report['status']=final['status'];(work/'host-terminal.json').write_text(json.dumps(final,indent=2)+'\n')
    except BaseException as error:report['error_type']=type(error).__name__
    finally:
        report['model_requests_started']=len(list(work.glob('turn-*/request.json')));responses=0
        for p in work.glob('turn-*/response.json'):
            try:
                n=json.loads(p.read_text()).get('usage',{}).get('completion_tokens')
                if type(n) is int and n>0:responses+=1
            except Exception:pass
        report['model_responses_with_usage']=responses;report['models_evaluated']=responses>0
        if tool is not None:
            total=(tool.executions,tool.parse_executions,tool.behavioral_executions);report['total_execution_counts']={'snapshots':total[0],'parses':total[1],'behavioral':total[2]}
            if e is not None:report['actual_model_execution_counts']={'snapshots':total[0]-before[0],'parses':total[1]-before[1],'behavioral':total[2]-before[2]}
        if e is not None:
            report.update(submissions=e.submissions,submissions_started=e.edits,repairs_used=max(0,e.edits-1),development_reports=e.development_reports,final_snapshot_id=e.sid,final_source_sha256=old.sha(e.source.encode()))
            (work/'candidate.patch').write_text(''.join(difflib.unified_diff(initial.splitlines(True),e.source.splitlines(True),fromfile='a/'+old.task.NAME,tofile='b/'+old.task.NAME)))
        try:
            with trace.phase('cleanup'):
                if controller is not None:controller.close()
                report['owned_containers_cleaned']=True
        except BaseException as error:report['owned_containers_cleaned']=False;report['cleanup_error_type']=type(error).__name__
        try:
            with trace.phase('final_guards'):
                old.acquisition.guard(base,base/'models')
                if bind_audit(base)!=(initial,binding) or snapshot()!=frozen:raise ValueError('Final audit/source lineage differs')
                for gate in getattr(controller,'gates',[]):gate.current()
        except BaseException as error:report['guard_error_type']=type(error).__name__
        report['passed']=(report['integration_controls_passed'] and (not with_model or report['models_evaluated'] and report['episode_completed'] and report['development_passed'] and report['independent_acceptance_passed'])
            and report.get('owned_containers_cleaned') is True and not any(k in report for k in ('error_type','cleanup_error_type','guard_error_type')))
        if not report['passed']:report['status']='blocked'
        elif not with_model:report['status']='component_only'
        if 'terminal_receipt' in report:
            report['terminal_receipt']['acceptance_finalized']=report['passed']
            if not report['passed']:report['terminal_receipt']['status']='blocked'
            (work/'host-terminal.json').write_text(json.dumps(report['terminal_receipt'],indent=2)+'\n')
        report['source_sha256']=frozen;report['files']={str(p.relative_to(work)):old.sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
        print('Manifest:',work/'manifest.json',flush=True);print('Host-terminal controls:',report['integration_controls_passed'],'| passed:',report['passed'],'| status:',report['status'],flush=True)
        print('Both pauses remain required; no retroactive acceptance or production change.',flush=True)
    return report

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
        print('Emergency stop (isolated CODER-94 engine): docker stop -t 3',engine,flush=True)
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
                print('Next ready: actual diagnostic-assisted continuation',flush=True);return client
            if time.monotonic()>=deadline:raise TimeoutError('Diagnostic engine readiness deadline exceeded')
            time.sleep(5)


def main():
    os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True)
    p.add_argument('--with-model',action='store_true');args=p.parse_args();base=args.base.absolute()
    old.acquisition.guard(base,base/'models');initial,binding=bind_audit(base)
    if args.with_model:old.compatibility.read_acquisition(base);old.compatibility.verify_images()
    with os.fdopen(old.acquisition.private_open(base/'fbm-coder-19/worker.lock',os.O_RDWR|os.O_CREAT),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);number=94 if args.with_model else 93
        with (base/f'coder-tools/coder-{number}-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='host-terminal-episode.',dir=base/'coder-tools'));marker.write(str(work)+'\n')
        print('=== CODER-93/94: verified host terminal receipt; no model echo round ===',flush=True)
        print('Evidence:',work,flush=True)
        if not evaluate(base,work,binding,initial,args.with_model)['passed']:raise SystemExit(1)


if __name__=='__main__':
    def stopped(*_):raise InterruptedError('Host terminal episode interrupted')
    signal.signal(signal.SIGTERM,stopped);main()
