"""CODER-100: controlled native bundle integration only; no model or generated repair."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import tempfile
import qualify_mobile_policy as previous
import mobile_policy_task as task
from mobile_bundle_episode import BundleTool,BundleEpisode,terminal_receipt,independent
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME
from diagnostic_native_episode import process_choice
import required_tool_policy as policy
from source_gate import SourceGate
from reservation_verifier import Protocol
from episode_diagnostics import Trace

old=previous.old;ROOT=Path(__file__).resolve().parent
PATH='coder-tools/mobile-policy-controls.ogk0lhey/manifest.json'
SHA='e7875b779d47fd386c224d1aec3333bb5117d650b2f30487911af599b41c6bde'
PROFILE_SHA='042f0d5ce482713ad339b6dbf3b7bcafbae4a8ec23d80d04f5e105bd88f68058'
CONTRACT_SHA='ed324c4d338dfaf9b5327306f396f80e688d25a2770cd52481997203222316e2'


def bind_component(base):
    raw=old.reuse.read_artifact(base,PATH)
    if old.sha(raw)!=SHA:raise ValueError('Exact qualified two-file control receipt differs')
    r=json.loads(raw);root=(base/PATH).parent;binding=previous.bind_previous(base);files=previous.snapshot();origin=task.origin()
    profile=old.sha(json.dumps({'files':files,'repository_source':origin,'previous_episode_binding':binding},sort_keys=True).encode())
    wanted={'stage':'multi-file-mobile-policy-controls-99','passed':True,'component_qualified':True,'models_evaluated':False,
        'model_requests_started':0,'model_generations':0,'repository_files_edited':False,'historical_attempt_changed':False,
        'model_qualified':False,'candidate_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
        'production_services_changed':False,'real_docker_compose_executed':False,'real_native_files_modified':False,
        'known_mobile_task_family':True,'owned_containers_cleaned':True,'status':'offline_multi_file_task_controls_only'}
    if (any(type(r.get(k)) is not type(v) or r.get(k)!=v for k,v in wanted.items())
            or any(r.get(k) for k in ('error_type','cleanup_error_type','guard_error_type'))
            or r['source_sha256']!=files or r['previous_episode_binding']!=binding or r['repository_source']!=origin
            or r['profile_sha256']!=profile or profile!=PROFILE_SHA
            or r['task_contract_sha256']!=CONTRACT_SHA or CONTRACT_SHA!=old.sha(task.CONTRACT.encode())
            or r['runtime_image']!=old.isolation.NODE or r['scoped_paths']!=[task.ENTRY,task.HELPER]
            or r['actual_execution_counts']!={'public':8,'independent':8} or r['controls']['intended_mutations_rejected'] is not True):raise ValueError('Two-file qualification lineage differs')
    labels={'baseline','reference',*task.mutations()}
    for private,field,prefix in ((False,'public','public'),(True,'independent','private')):
        if set(r['controls'][field])!=labels:raise ValueError('Missing qualified bundle controls')
        for label in labels:
            name=f'{prefix}-{label}/host-verification.json';data=old.reuse.read_artifact(root,name)
            if old.sha(data)!=r['files'].get(name):raise ValueError('Qualified bundle host report changed')
            report=json.loads(data)
            if report!=r['controls'][field][label] or task.complete(report,private) is not (label=='reference'):raise ValueError('Qualified control verdict differs')
    intended={'unwired':'wiring','coercion':'version_types','unsafe-build':'build_bounds','unknown-flag':'cli_validation','partial-write':'no_write_on_failure','first-config':'cli_success'}
    for label,group in intended.items():
        if next(g['passed'] for g in r['controls']['public'][label]['groups'] if g['name']==group):raise ValueError('Qualified mutation survived')
    return {'path':str(base/PATH),'sha256':SHA,'profile_sha256':profile,'task_contract_sha256':CONTRACT_SHA,
        'scoped_paths':[task.ENTRY,task.HELPER],'historical_attempts_preserved':True}


def snapshot():return {**previous.snapshot(),**{n:old.sha((ROOT/n).read_bytes()) for n in ('mobile_bundle_episode.py','qualify_mobile_bundle.py')}}


class Benchmark(previous.Benchmark):
    def __init__(self,base,work):
        super().__init__(base,work);self.session.owner='coder-mobile-bundle-100';self.session.label='bmc.owner=coder-mobile-bundle-100'
        self.session.prefix='bmc-coder-mobile-bundle-100-'+work.name.rsplit('.',1)[-1]


def native(name,args,ident):return {'finish_reason':'tool_calls','message':{'role':'assistant','content':'','tool_calls':[{'id':ident,'type':'function','function':{'name':name,'arguments':json.dumps(args)}}]}}


def controls(controller,tool,work):
    cases={}
    for label,repair in (('one-bundle',False),('helper-repair',True)):
        e=BundleEpisode(controller,tool,'control-'+label,task.baseline());history=[];ids=set();turn=0;denied=[]
        def send(choice):
            nonlocal turn
            turn+=1;allowed=e.available();policy.require_native_choice(choice,allowed);policy.tool_policy(e)
            if process_choice(choice,e,ids,history,{},turn):raise ValueError('Unexpected final prose in controlled native flow')
        first=native(READ,{'snapshot_id':e.sid},label+'-read')
        first['message']['tool_calls']+=native(NAME,{'snapshot_id':e.sid},label+'-initial-test')['message']['tool_calls'];send(first)
        if e.last['passed'] or terminal_receipt(e) is not None:raise ValueError('Baseline skipped mandatory edit')
        count=tool.executions
        if tool.invoke({'snapshot_id':e.sid})!=e.last or tool.executions!=count:raise ValueError('Cached bundle result reran')
        ref=task.reference();before=(e.sid,e.edits,len(tool.registered))
        for code,args in (('partial',{'parent_snapshot_id':e.sid,'files':{task.ENTRY:ref[task.ENTRY]}}),
                ('outside',{'parent_snapshot_id':e.sid,'files':{**ref,'outside.mjs':'x'}}),
                ('stale',{'parent_snapshot_id':'0'*64,'files':ref}),('unchanged',{'parent_snapshot_id':e.sid,'files':task.baseline()})):
            try:e.dispatch(SUBMIT,args)
            except ValueError:denied.append(code)
            else:raise ValueError('Invalid native bundle was published')
            if before!=(e.sid,e.edits,len(tool.registered)):raise ValueError('Rejected bundle changed authority/budget')
        for files in ([task.mutations()['unsafe-build'],ref] if repair else [ref]):
            parent=e.sid;send(native(SUBMIT,{'parent_snapshot_id':parent,'files':files},label+'-submit-'+str(e.edits+1)))
            try:e.dispatch(NAME,{'snapshot_id':parent})
            except ValueError:pass
            else:raise ValueError('Old bundle snapshot tested after submission')
            if terminal_receipt(e) is not None:raise ValueError('Untested bundle became terminal')
            send(native(NAME,{'snapshot_id':e.sid},label+'-test-'+str(e.edits)))
            if files!=ref and (e.last['passed'] or terminal_receipt(e) is not None):raise ValueError('Failed helper skipped bounded repair')
        receipt=terminal_receipt(e);final,private=independent(controller,e,receipt,'controlled-'+label+'-private')
        if not final['development_passed'] or not final['independent_passed']:raise ValueError('Controlled native bundle integration failed')
        count=controller.counts['independent']
        try:independent(controller,e,receipt,'repeat-private')
        except ValueError:pass
        else:raise ValueError('Independent acceptance budget repeated')
        if controller.counts['independent']!=count:raise ValueError('Private denial performed new execution')
        if any(g in json.dumps(history) for g in task.PRIVATE_GROUPS):raise ValueError('Private test groups entered native feedback')
        (work/('controlled-'+label+'-history.json')).write_text(json.dumps(history,indent=2)+'\n')
        cases[label]={'scope':'trusted fixtures/controlled native choices; not model work','models_evaluated':False,'turns':turn,'native_calls':len(history),
            'submissions':e.edits,'terminal':final,'independent':private,'denied_before_submission':denied,'private_repeat_rejected':True}
    return {'passed':True,'cases':cases,'scope':'controlled native two-file integration only; no model or generated repair'}


def evaluate(base,work,binding):
    r={'stage':'controlled-native-mobile-bundle-100','passed':False,'native_integration_fixture_passed':False,'models_evaluated':False,
        'model_requests_started':0,'model_generations':0,'runtime_image':old.isolation.NODE,'scoped_paths':[task.ENTRY,task.HELPER],'repository_files_edited':False,'historical_attempt_changed':False,
        'model_qualified':False,'candidate_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
        'production_services_changed':False,'real_docker_compose_executed':False,'real_native_files_modified':False,'known_mobile_task_family':True,'qualified_component_binding':binding,'status':'blocked','max_submissions_per_episode':2,'max_repairs_per_episode':1,'max_native_calls_per_episode':8}
    frozen=snapshot();controller=None;tool=None;trace=Trace(r)
    try:
        with trace.phase('bind_evidence'):
            r['repository_source']=task.origin();controller=Benchmark(base,work);controller.runner.write_bytes((ROOT/'mobile-policy-worker.mjs').read_bytes());original=controller.session.source_guard
            def guard():
                old.acquisition.guard(base,base/'models');original()
                if snapshot()!=frozen or old.sha(controller.runner.read_bytes())!=frozen['mobile-policy-worker.mjs'] or task.origin()!=r['repository_source']:raise ValueError('Repository task source/runtime changed')
            controller.session.source_guard=guard
            r['profile_sha256']=old.sha(json.dumps({'files':frozen,'repository_source':r['repository_source'],'qualified_component':binding},sort_keys=True).encode())
            r['task_contract_sha256']=old.sha(task.CONTRACT.encode())
        with trace.phase('development_tests'):
            tool=BundleTool(controller,r['profile_sha256']);r['controls']=controls(controller,tool,work);r['native_integration_fixture_passed']=True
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
                if bind_component(base)!=binding or snapshot()!=frozen or task.origin()!=r.get('repository_source'):raise ValueError('Final repository task provenance differs')
                for gate in getattr(controller,'gates',[]):gate.current()
        except BaseException as error:r['guard_error_type']=type(error).__name__
        r['passed']=r['native_integration_fixture_passed'] and r['owned_containers_cleaned'] and not any(k in r for k in ('error_type','cleanup_error_type','guard_error_type'))
        if r['passed']:r['status']='offline_native_bundle_integration_only'
        for case in r.get('controls',{}).get('cases',{}).values():
            case['terminal']['acceptance_finalized']=r['passed']
            if not r['passed']:case['terminal']['status']='blocked'
        r['controlled_native_turns']=sum(c['turns'] for c in r.get('controls',{}).get('cases',{}).values())
        r['controlled_native_calls']=sum(c['native_calls'] for c in r.get('controls',{}).get('cases',{}).values())
        r['controlled_submissions']=sum(c['submissions'] for c in r.get('controls',{}).get('cases',{}).values())
        r['source_sha256']=frozen;r['files']={str(p.relative_to(work)):old.sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(r,indent=2)+'\n');print('Manifest:',work/'manifest.json',flush=True)
        print('Controlled native bundle integration passed:',r['passed'],flush=True);print('Controlled native choices only; no inference, generated repair or production change. Both pauses remain required.',flush=True)
    return r


def main():
    os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);args=p.parse_args();base=args.base.absolute()
    old.acquisition.guard(base,base/'models');binding=bind_component(base);task.origin();old.compatibility.verify_images()
    with os.fdopen(old.acquisition.private_open(base/'fbm-coder-19/worker.lock',os.O_RDWR|os.O_CREAT),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (base/'coder-tools/coder-100-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='mobile-bundle-integration.',dir=base/'coder-tools'));marker.write(str(work)+'\n')
        print('=== CODER-100: controlled native two-file integration; no model ===',flush=True);print('Evidence:',work,flush=True)
        if not evaluate(base,work,binding)['passed']:raise SystemExit(1)


if __name__=='__main__':
    def stopped(*_):raise InterruptedError('Repository update controls interrupted')
    signal.signal(signal.SIGTERM,stopped);main()
