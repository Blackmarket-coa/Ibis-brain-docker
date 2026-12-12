"""CODER-90/91: controlled native evidence integration, then optional bounded actual trial."""
import argparse
import difflib
import fcntl
import json
import os
from pathlib import Path
import signal
import tempfile
import time
import qualify_syntax_evidence as evidence
from evidence_test_tool import EvidenceTestTool
from snapshot_bound_episode import SnapshotBoundEpisode
from diagnostic_native_episode import process_choice
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME
from episode_diagnostics import Trace,DiagnosticStop

previous=evidence.previous;old=evidence.old;ROOT=Path(__file__).resolve().parent
PATH='coder-tools/syntax-evidence.u04zppr0/manifest.json'
SHA='f642c6812f04e3c8985caf004aa0279fc73ad7c1540103b810e70c13da6b9fd3'


def bind_evidence(base):
    raw=old.reuse.read_artifact(base,PATH)
    if old.sha(raw)!=SHA:raise ValueError('Exact qualified evidence receipt differs')
    r=json.loads(raw);root=(base/PATH).parent;sources,historical=evidence.bind_saved(base)
    required={'stage':'offline-syntax-evidence-89','passed':True,'diagnostic_evidence_qualified':True,
        'models_evaluated':False,'model_requests_started':0,'actual_parse_executions':6,'owned_containers_cleaned':True,
        'candidate_qualified':False,'model_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
        'production_services_changed':False,'historical_attempt_changed':False}
    if (any(type(r.get(k)) is not type(v) or r.get(k)!=v for k,v in required.items()) or any(r.get(k) for k in ('error_type','cleanup_error_type','guard_error_type'))
            or r['source_sha256']!=evidence.snapshot() or r['historical_binding']!=historical):
        raise ValueError('Qualified evidence lineage differs')
    cases=[('initial',sources[0]),('submission-1',sources[1]),('submission-2',sources[2]),('reference',old.task.REFERENCE),
        ('syntax-other','export class FreshCache {\n'),('never-evaluate','throw new Error("RAW_ERROR_SENTINEL"); while(true) {}')]
    if len(r['results'])!=6:raise ValueError('Incomplete evidence cases')
    for case,(label,source) in zip(r['results'],cases):
        name=label+'-parse.stdout';data=old.reuse.read_artifact(root,name)
        if old.sha(data)!=r['files'].get(name):raise ValueError('Evidence stdout changed')
        checked=evidence.evidence_reply(data,source)
        if case!={'label':label,'diagnostic':checked}:raise ValueError('Evidence context differs from actual approved bytes')
    return sources[0],{'path':str(base/PATH),'sha256':SHA,'evidence_files':r['source_sha256'],'historical_binding':historical}


def snapshot():return {**evidence.snapshot(),**{n:old.sha((ROOT/n).read_bytes()) for n in ('evidence_test_tool.py','qualify_evidence_episode.py')}}


class Benchmark(evidence.Benchmark):
    def __init__(self,base,work):
        super().__init__(base,work);self.session.owner='coder-evidence-episode-91';self.session.label='bmc.owner=coder-evidence-episode-91'
        self.session.prefix='bmc-coder-evidence-episode-91-'+work.name.rsplit('.',1)[-1]


def controls(controller,tool,work,initial):
    e=SnapshotBoundEpisode(controller,tool,'controlled-evidence',initial);ids=set();history=[];report={};turn=0
    def send(choice):
        nonlocal turn
        turn+=1;directory=work/('controlled-turn-'+str(turn));directory.mkdir()
        (directory/'packet.json').write_text(json.dumps({'tools':e.tools(),'response_fixture':choice},indent=2)+'\n')
        done=process_choice(json.loads(json.dumps(choice)),e,ids,history,report,turn)
        (work/'controlled-tool-history.json').write_text(json.dumps(history,indent=2)+'\n');return done
    first=previous.integration.native(READ,{'snapshot_id':e.sid},'read')
    first['message']['tool_calls']+=previous.integration.native(NAME,{'snapshot_id':e.sid},'test-initial')['message']['tool_calls']
    send(first);s=e.last['syntax']
    if (e.last['passed'] or e.last['failure_code']!='candidate_syntax_invalid' or s['identifier']!='pendingsMap'
            or s['line']!=64 or s['source_sha256']!=old.sha(initial.encode()) or not any(c.get('line')==64 and 'let pendingsMap' in c.get('text','') for c in s['context'])):
        raise ValueError('Exact identifier/context did not reach native feedback')
    counts=(tool.executions,tool.parse_executions,tool.behavioral_executions)
    copy=tool.invoke({'snapshot_id':e.sid});copy['syntax']['context'][0]['text']='FORGED'
    if tool.invoke({'snapshot_id':e.sid})['syntax']!=s or counts!=(tool.executions,tool.parse_executions,tool.behavioral_executions):
        raise ValueError('Cached context changed or repeated execution')
    try:process_choice(previous.integration.native(SUBMIT,{'parent_snapshot_id':e.sid,'source':initial},'noop'),e,set(ids),[],{},2)
    except DiagnosticStop:pass
    else:raise ValueError('Unchanged source accepted')
    parent=e.sid
    send(previous.integration.native(SUBMIT,{'parent_snapshot_id':parent,'source':old.task.REFERENCE},'fixture-edit'))
    try:process_choice(previous.integration.native(NAME,{'snapshot_id':parent},'stale'),e,set(ids),[],{},3)
    except ValueError:pass
    else:raise ValueError('Stale target accepted')
    schema=e.tools()[0]['function']['parameters']['properties']['snapshot_id']
    if schema['enum']!=[e.sid] or e.sid==parent:raise ValueError('New current-ID schema differs')
    send(previous.integration.native(NAME,{'snapshot_id':e.sid},'test-edited'))
    if not e.last['passed'] or not e.last['syntax']['syntax_valid'] or e.last['syntax']['context']:raise ValueError('Controlled reference failed')
    answer={'snapshot_id':e.sid,'passed':True,'runtime_failure':False,'failed_groups':[]}
    if not send({'finish_reason':'stop','message':{'role':'assistant','content':json.dumps(answer)}}):raise ValueError('Controlled report incomplete')
    wire=json.dumps(history)
    if any(group in wire for group in old.final.GROUPS):raise ValueError('Private groups leaked into native feedback')
    final=controller.verify_final('controlled-final-independent',e.gate)
    if not old.final.complete(final):raise ValueError('Controlled independent acceptance failed')
    return {'passed':True,'native_turns':turn,'controlled_submissions':e.edits,'independent_acceptance':final,
        'models_evaluated':False,'scope':'explicit controlled replies and trusted reference; not model repair'}


def evaluate(base,work,binding,initial,with_model):
    report={'stage':'native-evidence-integration-90-91','passed':False,'integration_controls_passed':False,
        'actual_trial_enabled':with_model,'models_evaluated':False,'episode_completed':False,'development_passed':False,
        'independent_acceptance_passed':False,'model_qualified':False,'candidate_qualified':False,'worker_connected':False,
        'automatic_coding_enabled':False,'production_services_changed':False,'evidence_binding':binding,
        'known_disclosed_task':True,'assisted_continuation':True,'unseen_task_qualified':False,'original_first_attempt_passed':False,
        'max_model_requests':8 if with_model else 0,'max_submissions':2,'max_repairs':1,'status':'blocked'}
    frozen=snapshot();trace=Trace(report);controller=None;tool=None;episode=None;before=(0,0,0)
    try:
        with trace.phase('bind_evidence'):
            (work/'harness').mkdir();(work/'cache-worker.mjs').write_bytes((ROOT/'cache-worker.mjs').read_bytes())
            controller=Benchmark(base,work);original=controller.session.source_guard
            def guard():
                old.acquisition.guard(base,base/'models');original()
                if (snapshot()!=frozen or old.sha(controller.evidence_worker.read_bytes())!=frozen['syntax-evidence.mjs']
                        or old.sha(controller.runner.read_bytes())!=frozen['cache-worker.mjs']):raise ValueError('Evidence execution profile changed')
            controller.session.source_guard=guard
            profile=old.sha(json.dumps({'files':frozen,'qualified_evidence':binding},sort_keys=True).encode());report['profile_sha256']=profile
            tool=EvidenceTestTool(controller,profile)
        with trace.phase('development_tests'):
            report['offline_integration_controls']=controls(controller,tool,work,initial);report['integration_controls_passed']=True
            before=(tool.executions,tool.parse_executions,tool.behavioral_executions)
            report['controlled_execution_counts']={'snapshots':before[0],'parses':before[1],'behavioral':before[2]}
        if with_model:
            with trace.phase('bind_evidence'):episode=SnapshotBoundEpisode(controller,tool,'actual-agent',initial)
            client=ready_engine(controller,base,report)
            previous.run_model(controller.session,client,episode,work,report)
            if report['development_passed']:
                with trace.phase('independent_acceptance',submission=episode.edits):
                    result=controller.verify_final('final-independent',episode.gate);report['independent_acceptance']=result
                    report['independent_acceptance_passed']=old.final.complete(result)
                    if report['independent_acceptance_passed']:report['status']='awaiting_review'
    except BaseException as error:
        report['error_type']=type(error).__name__
        if isinstance(error,previous.RequiredCallMissing):report['policy_failure_code']='required_native_call_missing'
    finally:
        report['model_requests_started']=len(list(work.glob('turn-*/request.json')));responses=0
        for p in work.glob('turn-*/response.json'):
            try:
                n=json.loads(p.read_text()).get('usage',{}).get('completion_tokens')
                if type(n) is int and n>0:responses+=1
            except Exception:pass
        report['model_responses_with_usage']=responses;report['models_evaluated']=responses>0
        if tool is not None:
            total=(tool.executions,tool.parse_executions,tool.behavioral_executions)
            report['total_execution_counts']={'snapshots':total[0],'parses':total[1],'behavioral':total[2]}
            if episode is not None:report['actual_model_execution_counts']={'snapshots':total[0]-before[0],'parses':total[1]-before[1],'behavioral':total[2]-before[2]}
        if episode is not None:
            report.update(submissions=episode.submissions,submissions_started=episode.edits,repairs_used=max(0,episode.edits-1),
                development_reports=episode.development_reports,final_snapshot_id=episode.sid,final_source_sha256=old.sha(episode.source.encode()))
            (work/'candidate.patch').write_text(''.join(difflib.unified_diff(initial.splitlines(True),episode.source.splitlines(True),fromfile='a/'+old.task.NAME,tofile='b/'+old.task.NAME)))
        try:
            with trace.phase('cleanup'):
                if controller is not None:controller.close()
                report['owned_containers_cleaned']=True
        except BaseException as error:report['owned_containers_cleaned']=False;report['cleanup_error_type']=type(error).__name__
        try:
            with trace.phase('final_guards'):
                old.acquisition.guard(base,base/'models')
                if bind_evidence(base)!=(initial,binding) or snapshot()!=frozen:raise ValueError('Final evidence/source lineage differs')
                for gate in getattr(controller,'gates',[]):gate.current()
        except BaseException as error:report['guard_error_type']=type(error).__name__
        report['passed']=(report['integration_controls_passed'] and (not with_model or report['models_evaluated'] and report['episode_completed'] and report['development_passed'] and report['independent_acceptance_passed'])
            and report.get('owned_containers_cleaned') is True and not any(k in report for k in ('error_type','cleanup_error_type','guard_error_type')))
        if not report['passed']:report['status']='blocked'
        elif not with_model:report['status']='component_only'
        report['source_sha256']=frozen;report['files']={str(p.relative_to(work)):old.sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
        print('Manifest:',work/'manifest.json',flush=True);print('Integration controls:',report['integration_controls_passed'],'| overall passed:',report['passed'],'| status:',report['status'],flush=True)
        print('Both pauses remain required; no broad qualification or production change.',flush=True)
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
        print('Emergency stop (isolated CODER-91 engine): docker stop -t 3',engine,flush=True)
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
    old.acquisition.guard(base,base/'models');initial,binding=bind_evidence(base)
    if args.with_model:old.compatibility.read_acquisition(base);old.compatibility.verify_images()
    with os.fdopen(old.acquisition.private_open(base/'fbm-coder-19/worker.lock',os.O_RDWR|os.O_CREAT),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);number=91 if args.with_model else 90
        with (base/f'coder-tools/coder-{number}-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='native-evidence-episode.',dir=base/'coder-tools'));marker.write(str(work)+'\n')
        print('=== CODER-90/91: qualified exact syntax evidence in native repair loop ===',flush=True)
        print('Evidence:',work,flush=True)
        if not evaluate(base,work,binding,initial,args.with_model)['passed']:raise SystemExit(1)


if __name__=='__main__':
    def stopped(*_):raise InterruptedError('Native evidence episode interrupted')
    signal.signal(signal.SIGTERM,stopped);main()
