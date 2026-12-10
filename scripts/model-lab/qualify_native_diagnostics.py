"""CODER-83: controlled native diagnostic integration only, no model requests or generated repair."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import tempfile
import qualify_episode_diagnostics as component
from diagnostic_native_episode import DiagnosticTestTool,DiagnosticEpisode,process_choice
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME
from episode_diagnostics import Trace,DiagnosticStop,syntax_reply

old=component.old;ROOT=Path(__file__).resolve().parent
PATH='coder-tools/episode-diagnostics.6hx_hgg_/manifest.json'
SHA='7bd5a38ea4359095aad5c9b084cc107743470f784d32d0eb12a2abf8c5a60745'


def bind_diagnostics(base):
    raw=old.reuse.read_artifact(base,PATH)
    if old.sha(raw)!=SHA:raise ValueError('Exact qualified diagnostic receipt differs')
    r=json.loads(raw);root=(base/PATH).parent
    required={'stage':'offline-episode-diagnostics-82','passed':True,'diagnostic_profile_qualified':True,
        'models_evaluated':False,'model_requests_started':0,'actual_parse_executions':6,
        'owned_containers_cleaned':True,'candidate_qualified':False,'automatic_coding_enabled':False,
        'production_services_changed':False,'historical_attempt_changed':False}
    if any(type(r.get(k)) is not type(v) or r.get(k)!=v for k,v in required.items()) or any(r.get(k) for k in ('error_type','cleanup_error_type','guard_error_type')):
        raise ValueError('Expected complete offline diagnostic qualification')
    files=('episode_diagnostics.py','syntax-diagnostic.mjs','qualify_episode_diagnostics.py')
    if r['source_sha256']!={n:old.sha((ROOT/n).read_bytes()) for n in files}:raise ValueError('Qualified diagnostic profile changed')
    saved,binding=component.bind_saved(base)
    if r['historical_binding']!=binding:raise ValueError('Historical binding differs')
    expected=[('reference',old.task.REFERENCE,'none'),('saved-duplicate',saved,'duplicate_binding'),
        ('unexpected-token','export class FreshCache {\n','syntax_error'),
        ('never-evaluate','throw new Error("DO_NOT_RELEASE"); while(true) {}','none'),
        ('missing-api','new MissingAPI();','none'),('spoof-log','console.error("SyntaxError: SECRET_SENTINEL");','none')]
    if len(r['results'])!=len(expected):raise ValueError('Incomplete diagnostic controls')
    for case,(label,source,category) in zip(r['results'],expected):
        data=old.reuse.read_artifact(root,label+'.stdout')
        if old.sha(data)!=r['files'].get(label+'.stdout'):raise ValueError('Diagnostic artifact changed')
        checked=syntax_reply(data,source)
        if case!={'label':label,'diagnostic':checked} or checked['category']!=category:raise ValueError('Diagnostic case differs')
        if label=='saved-duplicate' and checked['line']!=64:raise ValueError('Historical source location differs')
    if r['unchanged_submission_control']['failure']!={'phase':'validate_submission','turn':5,'submission':2,'code':'unchanged_source'}:
        raise ValueError('No-op control differs')
    return {'path':str(base/PATH),'sha256':SHA,'diagnostic_files':r['source_sha256'],'historical_binding':binding}


def snapshot():
    return {**old.snapshot(),**{n:old.sha((ROOT/n).read_bytes()) for n in
        ('episode_diagnostics.py','syntax-diagnostic.mjs','qualify_episode_diagnostics.py','diagnostic_native_episode.py','qualify_native_diagnostics.py')}}


class Benchmark(component.Benchmark):
    def __init__(self,base,work):
        super().__init__(base,work);self.session.owner='coder-native-diagnostics-83';self.session.label='bmc.owner=coder-native-diagnostics-83'
        self.session.prefix='bmc-coder-native-diagnostics-83-'+work.name.rsplit('.',1)[-1]


def native(name,args,identifier):
    return {'finish_reason':'tool_calls','message':{'role':'assistant','content':'',
        'tool_calls':[{'type':'function','id':identifier,'function':{'name':name,'arguments':json.dumps(args)}}]}}


def controlled_episode(controller,tool,work,initial,broken,report):
    e=DiagnosticEpisode(controller,tool,'controlled-agent',initial);ids=set();history=[];packets=[]
    report.update(episode_completed=False,development_passed=False)
    def send(choice):
        turn=len(packets)+1
        if turn>8:raise ValueError('Controlled turn budget exceeded')
        packet={'tools':e.tools(),'response_fixture':choice};packets.append(packet)
        directory=work/('fixture-turn-'+str(turn));directory.mkdir()
        (directory/'packet.json').write_text(json.dumps(packet,indent=2)+'\n')
        # Exercise the actual wire representation and shared native dispatcher.
        done=process_choice(json.loads(json.dumps(choice)),e,ids,history,report,turn)
        (work/'controlled-tool-history.json').write_text(json.dumps(history,indent=2)+'\n')
        return done
    first=native(READ,{'snapshot_id':e.sid},'read')
    first['message']['tool_calls']+=native(NAME,{'snapshot_id':e.sid},'opening-test')['message']['tool_calls']
    send(first)
    if e.last['passed'] or e.last['failed_groups']!=['identity']:raise ValueError('Saved starting failure differs')
    parent=e.sid
    send(native(SUBMIT,{'parent_snapshot_id':parent,'source':broken},'submit-broken'))
    probe={}
    try:process_choice(native(NAME,{'snapshot_id':parent},'stale-result'),e,set(ids),[],probe,3)
    except ValueError:pass
    else:raise ValueError('Stale snapshot accepted')
    report['stale_result_control']=probe
    send(native(NAME,{'snapshot_id':e.sid},'syntax-test'))
    syntax=e.last.get('syntax',{})
    if (e.last['passed'] or e.last['kind']!='runtime_failure' or e.last['failure_code']!='candidate_syntax_invalid'
            or syntax.get('category')!='duplicate_binding' or syntax.get('line')!=64 or syntax.get('source_sha256')!=component.SOURCE_SHA):
        raise ValueError('Source-bound syntax feedback did not reach native result')
    # A duplicate result reuses the exact checked syntax/behavior verdict; no extra execution.
    before=(tool.executions,tool.parse_executions,tool.behavioral_executions)
    cached=tool.invoke({'snapshot_id':e.sid});cached['syntax']['line']=1
    if tool.invoke({'snapshot_id':e.sid})['syntax']['line']!=64 or before!=(tool.executions,tool.parse_executions,tool.behavioral_executions):
        raise ValueError('Cached diagnostic mutated or repeated execution')
    noop={}
    try:process_choice(native(SUBMIT,{'parent_snapshot_id':e.sid,'source':broken},'unchanged'),e,set(ids),[],noop,5)
    except DiagnosticStop:pass
    else:raise ValueError('Unchanged repair accepted')
    if noop['failure']!={'phase':'validate_submission','turn':5,'submission':2,'code':'unchanged_source'} or e.edits!=1:
        raise ValueError('No-op phase or submission budget differs')
    report['unchanged_control']=noop
    # Trusted reference is a CONTROLLED RESPONSE fixture, never an actual model output.
    send(native(SUBMIT,{'parent_snapshot_id':e.sid,'source':old.task.REFERENCE},'fixture-repair'))
    send(native(NAME,{'snapshot_id':e.sid},'repaired-test'))
    if e.last['passed'] is not True or e.last['syntax']['syntax_valid'] is not True:raise ValueError('Controlled reference failed')
    wrong={'finish_reason':'stop','message':{'role':'assistant','content':json.dumps({'snapshot_id':parent,'passed':True,'runtime_failure':False,'failed_groups':[]})}}
    try:process_choice(wrong,e,set(ids),[],{},6)
    except ValueError:pass
    else:raise ValueError('Wrong final snapshot accepted')
    answer={'snapshot_id':e.sid,'passed':True,'runtime_failure':False,'failed_groups':[]}
    if not send({'finish_reason':'stop','message':{'role':'assistant','content':json.dumps(answer)}}):raise ValueError('Final fixture not completed')
    # Final acceptance stays out of every native tool packet/result.
    wire=json.dumps(packets)+json.dumps(history)
    if any(name in wire for name in old.final.GROUPS):raise ValueError('Private acceptance leaked into native history')
    report.update(controlled_native_turns=len(packets),controlled_submissions=e.edits,controlled_repairs=1,
        final_snapshot_id=e.sid,final_source_sha256=old.sha(e.source.encode()),development_reports=e.development_reports)
    return e


def evaluate(base,work,binding):
    report={'stage':'offline-native-diagnostic-integration-83','passed':False,'models_evaluated':False,'model_requests_started':0,
        'native_integration_fixture_passed':False,'candidate_qualified':False,'model_qualified':False,
        'automatic_coding_enabled':False,'production_services_changed':False,'worker_connected':False,
        'diagnostic_binding':binding,'scope':'controlled native replies; not a model repair outcome'}
    controller=None;tool=None;frozen=snapshot();trace=Trace(report)
    try:
        with trace.phase('bind_evidence'):
            initial,starting=old.starting_source(base);broken,_=component.bind_saved(base)
            (work/'harness').mkdir();(work/'cache-worker.mjs').write_bytes((ROOT/'cache-worker.mjs').read_bytes())
            controller=Benchmark(base,work);original=controller.session.source_guard
            def guard():
                old.acquisition.guard(base,base/'models');original()
                if snapshot()!=frozen or old.sha(controller.diagnostic.read_bytes())!=frozen['syntax-diagnostic.mjs'] or old.sha(controller.runner.read_bytes())!=frozen['cache-worker.mjs']:
                    raise ValueError('Integrated diagnostic/test profile changed')
            controller.session.source_guard=guard
            profile_sha=old.sha(json.dumps({'source':frozen,'diagnostic_binding':binding,'base_profile':old.bind_tool(base)},sort_keys=True).encode())
            report.update(profile_sha256=profile_sha,starting_candidate=starting)
            tool=DiagnosticTestTool(controller,profile_sha)
        e=controlled_episode(controller,tool,work,initial,broken,report)
        with trace.phase('independent_acceptance',submission=2):
            final=controller.verify_final('controlled-final-independent',e.gate);report['controlled_independent_acceptance']=final
            if not old.final.complete(final):raise ValueError('Controlled final acceptance failed')
        report['native_integration_fixture_passed']=True
    except BaseException as error:report['error_type']=type(error).__name__
    finally:
        if tool is not None:report.update(actual_snapshot_executions=tool.executions,actual_parse_executions=tool.parse_executions,actual_behavioral_executions=tool.behavioral_executions)
        try:
            with trace.phase('cleanup'):
                if controller is not None:controller.close()
                report['owned_containers_cleaned']=True
        except BaseException as error:report['owned_containers_cleaned']=False;report['cleanup_error_type']=type(error).__name__
        try:
            with trace.phase('final_guards'):
                old.acquisition.guard(base,base/'models')
                if bind_diagnostics(base)!=binding or snapshot()!=frozen:raise ValueError('Final lineage changed')
                for gate in getattr(controller,'gates',[]):gate.current()
        except BaseException as error:report['guard_error_type']=type(error).__name__
        report['passed']=report['native_integration_fixture_passed'] and report.get('owned_containers_cleaned') is True and not any(k in report for k in ('error_type','cleanup_error_type','guard_error_type'))
        report['source_sha256']=frozen
        report['files']={str(p.relative_to(work)):old.sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
        print('Manifest:',work/'manifest.json',flush=True);print('Controlled native integration passed:',report['passed'],flush=True)
    return report


def main():
    os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);base=p.parse_args().base.absolute()
    old.acquisition.guard(base,base/'models');binding=bind_diagnostics(base)
    with os.fdopen(old.acquisition.private_open(base/'fbm-coder-19/worker.lock',os.O_RDWR|os.O_CREAT),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (base/'coder-tools/coder-83-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='native-diagnostic-integration.',dir=base/'coder-tools'));marker.write(str(work)+'\n')
        print('=== CODER-83: controlled native integration only; no model or generated repair ===',flush=True)
        print('Evidence:',work,flush=True)
        if not evaluate(base,work,binding)['passed']:raise SystemExit(1)


if __name__=='__main__':
    def stopped(*_):raise InterruptedError('Native diagnostic integration interrupted')
    signal.signal(signal.SIGTERM,stopped);main()
