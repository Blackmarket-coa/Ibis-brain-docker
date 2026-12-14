"""CODER-109: saved truncated-output diagnosis and exact-replacement controls; no model."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import tempfile
import qualify_mobile_noop_model as previous
import qualify_mobile_observed as observed
import audit_mobile_entry as causal
from mobile_exact_edits import ExactEditEpisode,packet,PROFILE
from mobile_noop_episode import completion
from mobile_observed_episode import ObservedTool
from mobile_bundle_episode import independent,bundle_hash,file_hashes,PATHS
from mobile_bundle_request import verify_usage
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME
from diagnostic_native_episode import process_choice
import required_tool_policy as policy

old=previous.old;task=previous.task;ROOT=Path(__file__).resolve().parent
PATH='coder-tools/mobile-noop-model.n4u8vffo/manifest.json'
SHA='bc2b98da5d779019870ad4027bda23a5d33d1147489a8de4e10bb8176cda2f4f'


def bind_failed(base):
    raw=old.reuse.read_artifact(base,PATH)
    if old.sha(raw)!=SHA:raise ValueError('Exact failed CODER-108 receipt differs')
    r=json.loads(raw);root=(base/PATH).parent;initial,binding=previous.bind_controls(base);frozen=previous.snapshot()
    profile=old.sha(json.dumps({'files':frozen,'qualified_noop':binding},sort_keys=True).encode())
    wanted={'stage':'counted-noop-mobile-continuation-108','passed':False,'integration_controls_passed':True,
            'episode_completed':False,'development_passed':False,'independent_acceptance_passed':False,
            'models_evaluated':True,'model_requests_started':3,'model_responses_with_usage':3,
            'submission_attempts_used':0,'submissions_started':0,'unchanged_rejections':0,'repairs_used':0,
            'owned_containers_cleaned':True,'status':'blocked','error_type':'RequiredCallMissing',
            'model_qualified':False,'candidate_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
            'production_services_changed':False,'repository_files_edited':False,'real_native_files_modified':False,'historical_attempt_changed':False}
    if (any(type(r.get(k)) is not type(v) or r.get(k)!=v for k,v in wanted.items())
        or any(r.get(k) for k in ('cleanup_error_type','guard_error_type')) or r['source_sha256']!=frozen
        or r['qualified_noop_binding']!=binding or r['profile_sha256']!=profile
        or r['failure']!={'phase':'model_request','turn':3,'submission':None,'code':'phase_failed'}
        or r['actual_model_execution_counts']!={'snapshots':1,'parses':1,'behavioral':1,'independent':0,'modules_parsed':2,'observation_runs':1,'observation_calls':4}
        or r['submissions']!=[] or r['development_reports']!=[] or r['rejected_submissions']!=[]
        or r['final_source_sha256']!=file_hashes(initial) or r['final_bundle_sha256']!=bundle_hash(initial)):raise ValueError('Truncated trial lineage differs')
    def read(name):
        data=old.reuse.read_artifact(root,name)
        if old.sha(data)!=r['files'].get(name):raise ValueError('Saved truncated artifact changed')
        return data
    sid=r['final_snapshot_id'];summary=None
    for p in PATHS:
        if read('actual-agent-initial/source/'+p).decode()!=initial[p]:raise ValueError('Saved original source differs')
    for turn,name in ((1,READ),(2,NAME),(3,SUBMIT)):
        request=json.loads(read(f'turn-{turn}/request.json'));state=json.loads(read(f'turn-{turn}/request-state.json'));response=json.loads(read(f'turn-{turn}/response.json'))
        usage=verify_usage(response,request['max_tokens'])
        if json.loads(read(f'turn-{turn}/verified-usage.json'))!=usage or state['snapshot_id']!=sid:raise ValueError('Saved usage/snapshot differs')
        choice=response['choices'][0];calls=choice['message'].get('tool_calls',[])
        if len(calls)!=1 or calls[0]['function']['name']!=name:raise ValueError('Saved native phase differs')
        if turn<3:
            policy.require_native_choice(choice,state['allowed_next'])
            if json.loads(calls[0]['function']['arguments'])!={'snapshot_id':sid}:raise ValueError('Saved read/test authority differs')
        else:
            message=choice['message'];arguments=calls[0]['function']['arguments']
            if (choice['finish_reason']!='length' or request['max_tokens']!=3072 or usage!={'prompt_tokens':4812,'completion_tokens':3072,'total_tokens':7884}
                or state['files']!=initial or state['submission_attempts_used']!=0 or state['allowed_next']!=[SUBMIT]
                or len(message.get('content') or '')!=2268 or not isinstance(arguments,str) or len(arguments)!=9065):raise ValueError('Saved output-cap diagnosis differs')
            try:json.loads(arguments)
            except json.JSONDecodeError:pass
            else:raise ValueError('Expected incomplete JSON arguments')
            try:policy.require_native_choice(choice,state['allowed_next'])
            except policy.RequiredCallMissing:pass
            else:raise ValueError('Truncated response was accepted as native')
            summary={'finish_reason':'length','prompt_tokens':4812,'completion_tokens':3072,'total_tokens':7884,
                     'prose_characters':2268,'argument_characters':9065,'arguments_json_valid':False,'partial_output_applied':False}
    if read('continuation.patch')!=b'':raise ValueError('Truncated output changed source')
    return initial,{'path':str(base/PATH),'sha256':SHA,'profile_sha256':profile,'initial_bundle_sha256':bundle_hash(initial),
        'historical_failure_preserved':True,'diagnosis':'output_limit_incomplete_arguments','saved_output':summary}


def snapshot():return {**previous.snapshot(),**{n:old.sha((ROOT/n).read_bytes()) for n in ('mobile_exact_edits.py','qualify_mobile_exact_edits.py')}}

class Benchmark(previous.Benchmark):
    def __init__(self,base,work):
        super().__init__(base,work);self.session.owner='coder-mobile-exact-edits-109';self.session.label='bmc.owner=coder-mobile-exact-edits-109';self.session.prefix='bmc-coder-mobile-exact-edits-109-'+work.name.rsplit('.',1)[-1]


def fixture_source():
    # Trusted reference-derived mutation, deliberately NOT saved model code or a model repair.
    source=task.mutations()['unknown-flag'];source[task.ENTRY]=source[task.ENTRY].replace(causal.GOOD_GUARD,causal.BAD_GUARD)
    return source


def fixture_edits():
    return [{'path':task.ENTRY,'old':causal.BAD_GUARD,'new':causal.GOOD_GUARD},
            {'path':task.HELPER,'old':'\n  argv=argv.filter(v=>v!=="--unknown");','new':''}]


def controls(controller,tool,work):
    cases={}
    for label,repair in (('atomic',False),('repair',True)):
        e=ExactEditEpisode(controller,tool,'edit-'+label,fixture_source());history=[];packets=[];ids=set();turn=0;wire=[]
        def send(name,args,batch=False):
            nonlocal turn
            turn+=1;p,_=packet(e);choice=observed.native(name,args,label+'-'+str(turn))
            if batch:choice['message']['tool_calls']+=observed.native(NAME,{'snapshot_id':e.sid},label+'-initial-test')['message']['tool_calls']
            policy.require_native_choice(choice,e.available());process_choice(choice,e,ids,history,{},turn);packets.append(p)
            if name==SUBMIT:wire.append(len(json.dumps(args,ensure_ascii=False).encode()))
        send(READ,{'snapshot_id':e.sid},True)
        if e.last['passed'] or e.last['observations']['import-wire']['status']!=2:raise ValueError('Trusted import/flag mutation did not fail')
        edits=fixture_edits()
        for changes in ([[edits[0]],[edits[1]]] if repair else [edits]):
            send(SUBMIT,{'parent_snapshot_id':e.sid,'edits':changes})
            if completion(e) is not None:raise ValueError('Untested edits became terminal')
            send(NAME,{'snapshot_id':e.sid})
        final,private=independent(controller,e,completion(e),'exact-'+label+'-private')
        if not final['development_passed'] or not final['independent_passed'] or e.files!=task.reference():raise ValueError('Exact-edit control did not reach tested reference')
        if any(g in json.dumps(packets) for g in task.PRIVATE_GROUPS):raise ValueError('Private cases leaked')
        final.update(acceptance_finalized=True)
        (work/('controlled-'+label+'.json')).write_text(json.dumps({'packets':packets,'history':history,'terminal':final,'independent':private},indent=2)+'\n')
        cases[label]={'models_evaluated':False,'scope':'trusted reference-derived fixture only; not a saved-source or model repair',
            'turns':turn,'native_calls':len(history),'submission_attempts':e.submission_attempts,'submissions':e.edits,
            'argument_bytes':wire,'terminal':final}
    return {'passed':True,'cases':cases}


def evaluate(base,work):
    r={'stage':'offline-mobile-exact-edits-109','passed':False,'exact_edit_controls_passed':False,
       'models_evaluated':False,'model_requests_started':0,'model_generations':0,'model_qualified':False,'candidate_qualified':False,
       'automatic_coding_enabled':False,'worker_connected':False,'production_services_changed':False,'repository_files_edited':False,
       'historical_attempt_changed':False,'saved_source_edited':False,'generated_repair':False,'partial_output_applied':False,
       'status':'offline_exact_edit_controls_only','max_submission_attempts':2,'max_edits_per_submission':8,
       'runtime_image':old.isolation.NODE,'scoped_paths':list(PATHS)}
    frozen=snapshot();controller=None;tool=None;initial=None;binding=None
    try:
        initial,binding=bind_failed(base);r['failed_trial_binding']=binding
        controller=Benchmark(base,work);controller.runner.write_bytes((ROOT/'mobile-policy-worker.mjs').read_bytes());original=controller.session.source_guard
        def guard():
            old.acquisition.guard(base,base/'models');original()
            if snapshot()!=frozen or old.sha(controller.runner.read_bytes())!=frozen['mobile-policy-worker.mjs'] or old.sha(controller.syntax_worker.read_bytes())!=frozen['mobile-syntax-worker.mjs']:raise ValueError('Exact-edit source/runtime changed')
        controller.session.source_guard=guard;r['profile_sha256']=old.sha(json.dumps({'files':frozen,'failed_trial':binding},sort_keys=True).encode())
        tool=ObservedTool(controller,r['profile_sha256']);r['controls']=controls(controller,tool,work);r['exact_edit_controls_passed']=True
    except BaseException as error:r['error_type']=type(error).__name__
    finally:
        if tool is not None:r['actual_execution_counts']=previous.counts(tool,controller)
        try:
            if controller is not None:controller.close()
            r['owned_containers_cleaned']=True
        except BaseException as error:r['owned_containers_cleaned']=False;r['cleanup_error_type']=type(error).__name__
        try:
            old.acquisition.guard(base,base/'models');source,check=bind_failed(base)
            if source!=initial or check!=binding or snapshot()!=frozen:raise ValueError('Exact-edit lineage changed')
            for gate in getattr(controller,'gates',[]):gate.current()
        except BaseException as error:r['guard_error_type']=type(error).__name__
        r['passed']=r['exact_edit_controls_passed'] and r.get('owned_containers_cleaned') is True and not any(k in r for k in ('error_type','cleanup_error_type','guard_error_type'))
        if not r['passed']:r['status']='blocked'
        r['source_sha256']=frozen;r['files']={str(p.relative_to(work)):old.sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(r,indent=2)+'\n');print('Manifest:',work/'manifest.json',flush=True)
        print('Offline exact-edit controls passed:',r['passed'],'| no inference; both pauses remain required.',flush=True)
    return r


def main():
    os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);base=p.parse_args().base.absolute()
    old.acquisition.guard(base,base/'models');bind_failed(base);old.compatibility.verify_images()
    with os.fdopen(old.acquisition.private_open(base/'fbm-coder-19/worker.lock',os.O_RDWR|os.O_CREAT),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (base/'coder-tools/coder-109-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='mobile-exact-edit-controls.',dir=base/'coder-tools'));marker.write(str(work)+'\n')
        print('=== CODER-109: offline exact replacements and saved truncation diagnosis ===',flush=True);print('Evidence:',work,flush=True)
        if not evaluate(base,work)['passed']:raise SystemExit(1)

if __name__=='__main__':
    def stopped(*_):raise InterruptedError('Exact-edit controls interrupted')
    signal.signal(signal.SIGTERM,stopped);main()
