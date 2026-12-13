"""CODER-103: controlled native compiler feedback integration; no model or generated repair."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import tempfile
import audit_mobile_failure as previous
from mobile_compiler_episode import CompilerTool,CompilerEpisode,verified_syntax,PROFILE
from mobile_bundle_episode import terminal_receipt,independent,bundle_hash,file_hashes,PATHS
from mobile_bundle_request import packet
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME
from diagnostic_native_episode import process_choice
import required_tool_policy as policy
from episode_diagnostics import Trace

old=previous.old;task=previous.task;ROOT=Path(__file__).resolve().parent
PATH='coder-tools/mobile-failure-audit.ly1n4gq9/manifest.json'
SHA='81a63a169d6c088324658195e0dd532e8f29f20400c9a9545b8ef1f6fe302bbc'


def bind_audit(base):
    raw=old.reuse.read_artifact(base,PATH)
    if old.sha(raw)!=SHA:raise ValueError('Exact successful offline audit receipt differs')
    r=json.loads(raw);root=(base/PATH).parent;bundles,binding=previous.bind_saved(base);files=previous.snapshot()
    profile=old.sha(json.dumps({'files':files,'historical_binding':binding},sort_keys=True).encode())
    wanted={'stage':'offline-mobile-failure-audit-102','passed':True,'audit_completed':True,'diagnostic_verified':True,
        'models_evaluated':False,'model_requests_started':0,'model_generations':0,'owned_containers_cleaned':True,
        'candidate_qualified':False,'model_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
        'production_services_changed':False,'source_edited':False,'historical_attempt_changed':False,'private_tests_run':False,'status':'offline_diagnosis_only'}
    if (any(type(r.get(k)) is not type(v) or r.get(k)!=v for k,v in wanted.items())
        or any(r.get(k) for k in ('error_type','cleanup_error_type','guard_error_type'))
        or r['source_sha256']!=files or r['historical_binding']!=binding or r['profile_sha256']!=profile
        or r['actual_execution_counts']!={'syntax_runs':6,'modules_parsed':12,'public':6,'independent':0}):raise ValueError('Successful compiler audit lineage differs')
    def read(name):
        data=old.reuse.read_artifact(root,name)
        if old.sha(data)!=r['files'].get(name):raise ValueError('Qualified audit artifact changed')
        return data
    ref=task.reference();duplicate={**ref,task.HELPER:ref[task.HELPER]+'\nexport { parseVersion, parseBuild, parseArgs };\n'}
    cases=[('reference',ref),('duplicate-export',duplicate),('unwired',task.mutations()['unwired']),('unknown-flag',task.mutations()['unknown-flag']),('saved-1',bundles[0]),('saved-2',bundles[1])]
    if set(r['results'])!={label for label,_ in cases}:raise ValueError('Missing audit case')
    for index,(label,source) in enumerate(cases,1):
        for p in PATHS:
            if read(label+'/source/'+p).decode()!=source[p]:raise ValueError('Audit source differs')
        case=r['results'][label];syntax=json.loads(read('parse-'+label+'/syntax.json'));public=case['public']
        if verified_syntax(syntax,source)!=case['syntax'] or public['source_sha256']!=file_hashes(source) or public['bundle_sha256']!=bundle_hash(source) or public['profile_sha256']!=profile:raise ValueError('Audit compiler/public binding differs')
        report=json.loads(read('bundle-test-'+str(index)+'/host-verification.json'))
        if label in ('duplicate-export','saved-2'):
            if (syntax['files'][task.HELPER]['category']!='duplicate_export' or public['kind']!='runtime_failure'
                or public['passed'] is not False or public['failure_code']!='candidate_runtime_failed'
                or report.get('passed') is not False or not isinstance(report.get('runtime_error_type'),str)):raise ValueError('Qualified compiler failure differs')
        else:
            passed=task.complete(report);groups=sorted(g['name'] for g in report['groups'] if not g['passed'])
            if not all(d['syntax_valid'] for d in syntax['files'].values()) or public['kind']!='behavioral' or public['passed'] is not passed or public['failed_groups']!=groups or passed is not(label=='reference'):raise ValueError('Qualified behavior differs')
            intended={'unwired':['wiring'],'unknown-flag':['cli_validation'],'saved-1':['cli_validation','wiring']}.get(label,[])
            if any(g not in groups for g in intended):raise ValueError('Expected public defect missing')
    return bundles[1],{'path':str(base/PATH),'sha256':SHA,'profile_sha256':profile,'task_contract_sha256':old.sha(task.CONTRACT.encode()),
        'initial_bundle_sha256':bundle_hash(bundles[1]),'historical_candidate_qualified':False,'historical_attempts_preserved':True}


def snapshot():return {**previous.snapshot(),**{n:old.sha((ROOT/n).read_bytes()) for n in ('mobile_compiler_episode.py','qualify_mobile_compiler.py')}}

class Benchmark(previous.Benchmark):
    def __init__(self,base,work):
        super().__init__(base,work);self.session.owner='coder-mobile-compiler-103';self.session.label='bmc.owner=coder-mobile-compiler-103';self.session.prefix='bmc-coder-mobile-compiler-103-'+work.name.rsplit('.',1)[-1]


def native(name,args,ident):return previous.previous.native(name,args,ident)

def controls(controller,tool,work,initial):
    cases={}
    for label,repair in (('one-fix',False),('helper-repair',True)):
        e=CompilerEpisode(controller,tool,'cf-'+label,initial);history=[];packets=[];ids=set();turn=0
        def send(choice):
            nonlocal turn
            turn+=1;p,state=packet(e);allowed=e.available();policy.require_native_choice(choice,allowed)
            if process_choice(choice,e,ids,history,{},turn):raise ValueError('Controlled final prose is forbidden')
            packets.append(p)
        first=native(READ,{'snapshot_id':e.sid},label+'-read');first['message']['tool_calls']+=native(NAME,{'snapshot_id':e.sid},label+'-initial-test')['message']['tool_calls'];send(first)
        if e.last['failure_code']!='candidate_syntax_invalid' or e.last['syntax']['files'][task.HELPER]['category']!='duplicate_export':raise ValueError('Initial saved compiler feedback missing')
        before=(tool.executions,tool.parse_executions,tool.behavioral_executions)
        cached=tool.invoke({'snapshot_id':e.sid});cached['syntax']['files'][task.HELPER]['identifier']='forged'
        if e.last!=tool.invoke({'snapshot_id':e.sid}) or before!=(tool.executions,tool.parse_executions,tool.behavioral_executions):raise ValueError('Compiler cache changed or reran')
        ref=task.reference()
        for files in ([task.mutations()['unknown-flag'],ref] if repair else [ref]):
            parent=e.sid;send(native(SUBMIT,{'parent_snapshot_id':parent,'files':files},label+'-submit-'+str(e.edits+1)))
            if terminal_receipt(e) is not None:raise ValueError('Untested edit became terminal')
            send(native(NAME,{'snapshot_id':e.sid},label+'-test-'+str(e.edits)))
            if files!=ref and (e.last['kind']!='behavioral' or 'cli_validation' not in e.last['failed_groups'] or terminal_receipt(e) is not None):raise ValueError('Compiled behavioral failure bypassed repair')
        if repair and e.submissions[-1]['changed_files']!=[task.HELPER]:raise ValueError('Expected complete bundle/helper-only repair')
        receipt=terminal_receipt(e);final,private=independent(controller,e,receipt,'cf-'+label+'-private')
        if final['development_passed'] is not True or final['independent_passed'] is not True:raise ValueError('Controlled compiler integration failed')
        before=controller.counts['independent']
        try:independent(controller,e,receipt,'repeat-private')
        except ValueError:pass
        else:raise ValueError('Private acceptance repeated')
        if before!=controller.counts['independent'] or any(g in json.dumps({'history':history,'packets':packets}) for g in task.PRIVATE_GROUPS):raise ValueError('Private execution or feedback leak')
        (work/('controlled-'+label+'-history.json')).write_text(json.dumps(history,indent=2)+'\n');(work/('controlled-'+label+'-packets.json')).write_text(json.dumps(packets,indent=2)+'\n')
        cases[label]={'models_evaluated':False,'scope':'trusted controlled native choices; no generated repair','turns':turn,'native_calls':len(history),'submissions':e.edits,
            'first_submission_passed':e.development_reports[0]['result']['passed'],'terminal':final,'independent':private,'private_repeat_rejected':True}
    return {'passed':True,'cases':cases}


def evaluate(base,work):
    r={'stage':'controlled-native-mobile-compiler-103','passed':False,'native_compiler_integration_passed':False,
        'models_evaluated':False,'model_requests_started':0,'model_generations':0,'model_qualified':False,'candidate_qualified':False,
        'automatic_coding_enabled':False,'worker_connected':False,'production_services_changed':False,'historical_attempt_changed':False,
        'generated_repair':False,'repository_files_edited':False,'real_native_files_modified':False,'known_assisted_task':True,
        'status':'blocked','max_submissions_per_episode':2,'max_repairs_per_episode':1,'max_native_calls_per_episode':8}
    frozen=snapshot();controller=None;tool=None;trace=Trace(r)
    try:
        with trace.phase('bind_evidence'):
            initial,binding=bind_audit(base);r['qualified_audit_binding']=binding;controller=Benchmark(base,work);controller.runner.write_bytes((ROOT/'mobile-policy-worker.mjs').read_bytes());original=controller.session.source_guard
            def guard():
                old.acquisition.guard(base,base/'models');original()
                if snapshot()!=frozen or old.sha(controller.runner.read_bytes())!=frozen['mobile-policy-worker.mjs'] or old.sha(controller.syntax_worker.read_bytes())!=frozen['mobile-syntax-worker.mjs']:raise ValueError('Compiler integration authority changed')
            controller.session.source_guard=guard;r['profile_sha256']=old.sha(json.dumps({'files':frozen,'qualified_audit':binding},sort_keys=True).encode());r['runtime_image']=old.isolation.NODE;r['scoped_paths']=list(PATHS);r['task_contract_sha256']=old.sha(task.CONTRACT.encode());r['test_profile']=PROFILE
        with trace.phase('development_tests'):
            tool=CompilerTool(controller,r['profile_sha256']);r['controls']=controls(controller,tool,work,initial);r['native_compiler_integration_passed']=True
    except BaseException as error:r['error_type']=type(error).__name__
    finally:
        if tool is not None:r['actual_execution_counts']={'snapshots':tool.executions,'parses':tool.parse_executions,'behavioral':tool.behavioral_executions,'independent':controller.counts['independent'],'modules_parsed':controller.modules_parsed}
        if 'controls' in r:
            r['controlled_native_turns']=sum(c['turns'] for c in r['controls']['cases'].values());r['controlled_native_calls']=sum(c['native_calls'] for c in r['controls']['cases'].values());r['controlled_submissions']=sum(c['submissions'] for c in r['controls']['cases'].values())
        try:
            with trace.phase('cleanup'):
                if controller is not None:controller.close()
                r['owned_containers_cleaned']=True
        except BaseException as error:r['owned_containers_cleaned']=False;r['cleanup_error_type']=type(error).__name__
        try:
            with trace.phase('final_guards'):
                old.acquisition.guard(base,base/'models');bind_audit(base)
                if snapshot()!=frozen:raise ValueError('Compiler integration source changed')
                for gate in getattr(controller,'gates',[]):gate.current()
        except BaseException as error:r['guard_error_type']=type(error).__name__
        r['passed']=r['native_compiler_integration_passed'] and r['owned_containers_cleaned'] and not any(k in r for k in ('error_type','cleanup_error_type','guard_error_type'))
        r['status']='offline_compiler_native_integration_only' if r['passed'] else 'blocked'
        for case in r.get('controls',{}).get('cases',{}).values():
            case['terminal']['acceptance_finalized']=r['passed']
            if not r['passed']:case['terminal']['status']='blocked'
        r['source_sha256']=frozen;r['files']={str(p.relative_to(work)):old.sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(r,indent=2)+'\n');print('Manifest:',work/'manifest.json',flush=True)
        print('Controlled compiler integration passed:',r['passed'],'| no model; both pauses remain required.',flush=True)
    return r


def main():
    os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);base=p.parse_args().base.absolute()
    old.acquisition.guard(base,base/'models');bind_audit(base)
    with os.fdopen(old.acquisition.private_open(base/'fbm-coder-19/worker.lock',os.O_RDWR|os.O_CREAT),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (base/'coder-tools/coder-103-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='mobile-compiler-integration.',dir=base/'coder-tools'));marker.write(str(work)+'\n')
        print('=== CODER-103: controlled native compiler feedback; no model ===',flush=True);print('Evidence:',work,flush=True)
        if not evaluate(base,work)['passed']:raise SystemExit(1)

if __name__=='__main__':
    def stopped(*_):raise InterruptedError('Compiler integration interrupted')
    signal.signal(signal.SIGTERM,stopped);main()
