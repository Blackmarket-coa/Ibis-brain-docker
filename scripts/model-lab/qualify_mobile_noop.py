"""CODER-107: exact saved no-op diagnosis and controlled bounded recovery; no model."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import tempfile
import qualify_mobile_observed as previous
from mobile_noop_episode import NoopEpisode,packet,completion,PROFILE
from mobile_observed_episode import ObservedTool
from mobile_bundle_episode import candidate,read_bundle,bundle_hash,file_hashes,independent,PATHS
from mobile_bundle_request import verify_usage
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME
from diagnostic_native_episode import process_choice
from episode_diagnostics import Trace
import required_tool_policy as policy

old=previous.old;task=previous.task;ROOT=Path(__file__).resolve().parent
PATH='coder-tools/mobile-observed-continuation.csrcgyje/manifest.json'
SHA='35f97edd09c5e9a856e46a3f2d24cc6d8f95ee705e14001326d17982af14a7a8'


def bind_failed(base):
    raw=old.reuse.read_artifact(base,PATH)
    if old.sha(raw)!=SHA:raise ValueError('Exact CODER-106 receipt differs')
    r=json.loads(raw);root=(base/PATH).parent;initial,binding=previous.bind_causal(base);frozen=previous.snapshot()
    profile=old.sha(json.dumps({'files':frozen,'qualified_causal':binding},sort_keys=True).encode())
    wanted={'stage':'observed-mobile-continuation-106','passed':False,'integration_controls_passed':True,
            'episode_completed':False,'development_passed':False,'independent_acceptance_passed':False,
            'models_evaluated':True,'model_requests_started':3,'model_responses_with_usage':3,
            'submissions_started':0,'repairs_used':0,'owned_containers_cleaned':True,'status':'blocked',
            'error_type':'ValueError','model_qualified':False,'candidate_qualified':False,
            'automatic_coding_enabled':False,'production_services_changed':False,'worker_connected':False,
            'repository_files_edited':False,'real_native_files_modified':False,'historical_attempt_changed':False}
    if (any(type(r.get(k)) is not type(v) or r.get(k)!=v for k,v in wanted.items())
        or any(r.get(k) for k in ('cleanup_error_type','guard_error_type')) or r['source_sha256']!=frozen
        or r['qualified_causal_binding']!=binding or r['profile_sha256']!=profile
        or r['failure']!={'phase':'validate_submission','turn':3,'submission':1,'code':'phase_failed'}
        or r['actual_model_execution_counts']!={'snapshots':1,'parses':1,'behavioral':1,'independent':0,'modules_parsed':2,'observation_runs':1,'observation_calls':4}
        or r['submissions']!=[] or r['development_reports']!=[]
        or r['final_source_sha256']!=file_hashes(initial) or r['final_bundle_sha256']!=bundle_hash(initial)):
        raise ValueError('Failed no-op trial lineage differs')
    def read(name):
        data=old.reuse.read_artifact(root,name)
        if old.sha(data)!=r['files'].get(name):raise ValueError('Saved no-op artifact changed')
        return data
    sid=r['final_snapshot_id']
    for p in PATHS:
        if read('actual-agent-initial/source/'+p).decode()!=initial[p]:raise ValueError('Saved current source differs')
    for turn,name in ((1,READ),(2,NAME),(3,SUBMIT)):
        request=json.loads(read(f'turn-{turn}/request.json'));state=json.loads(read(f'turn-{turn}/request-state.json'))
        response=json.loads(read(f'turn-{turn}/response.json'));usage=verify_usage(response,request['max_tokens'])
        if json.loads(read(f'turn-{turn}/verified-usage.json'))!=usage or state['snapshot_id']!=sid:raise ValueError('Saved request/usage differs')
        policy.require_native_choice(response['choices'][0],state['allowed_next'])
        calls=response['choices'][0]['message']['tool_calls']
        if len(calls)!=1 or calls[0]['function']['name']!=name:raise ValueError('Saved native phase differs')
        args=json.loads(calls[0]['function']['arguments'],object_pairs_hook=old.prior.contracts.unique)
        if turn<3:
            if args!={'snapshot_id':sid}:raise ValueError('Saved read/test snapshot differs')
        else:
            tool=next(t['function'] for t in request['tools'] if t['function']['name']==SUBMIT)
            if (set(args)!={'parent_snapshot_id','files'} or args['parent_snapshot_id']!=sid
                or tool['parameters']['properties']['parent_snapshot_id']['enum']!=[sid]
                or candidate(args['files'])!=initial or state['files']!=initial
                or state['current_public_test']['passed'] is not False):raise ValueError('Saved submission is not exact current no-op')
    if read('continuation.patch')!=b'':raise ValueError('No-op trial changed source')
    return initial,{'path':str(base/PATH),'sha256':SHA,'profile_sha256':profile,
        'initial_bundle_sha256':bundle_hash(initial),'historical_attempt_preserved':True,
        'diagnosis':'unchanged_source','saved_submission_applied':False}


def snapshot():return {**previous.snapshot(),**{n:old.sha((ROOT/n).read_bytes()) for n in ('mobile_noop_episode.py','qualify_mobile_noop.py')}}

class Benchmark(previous.Benchmark):
    def __init__(self,base,work):
        super().__init__(base,work);self.session.owner='coder-mobile-noop-107';self.session.label='bmc.owner=coder-mobile-noop-107';self.session.prefix='bmc-coder-mobile-noop-107-'+work.name.rsplit('.',1)[-1]


def controls(controller,tool,work,initial):
    cases={}
    for label,kind in (('recover','recover'),('exhaust','exhaust'),('changed-then-noop','changed')):
        e=NoopEpisode(controller,tool,'noop-'+label,initial);ids=set();history=[];packets=[];turn=0
        def send(name,args,batched=False):
            nonlocal turn
            turn+=1;p,state=packet(e);choice=previous.native(name,args,label+'-'+str(turn))
            if batched:choice['message']['tool_calls']+=previous.native(NAME,{'snapshot_id':e.sid},label+'-initial-test')['message']['tool_calls']
            policy.require_native_choice(choice,e.available());process_choice(choice,e,ids,history,{},turn);packets.append(p)
        send(READ,{'snapshot_id':e.sid},True)
        if e.last['passed']:raise ValueError('Expected rejected initial state')
        parent=e.sid;before=previous.counts(tool,controller);registered=set(tool.registered)
        if kind=='changed':
            send(SUBMIT,{'parent_snapshot_id':e.sid,'files':task.mutations()['unknown-flag']})
            send(NAME,{'snapshot_id':e.sid})
            if e.last['passed']:raise ValueError('Mutation unexpectedly passed')
            parent=e.sid;before=previous.counts(tool,controller);registered=set(tool.registered)
        send(SUBMIT,{'parent_snapshot_id':e.sid,'files':dict(e.files)})
        if (e.sid!=parent or previous.counts(tool,controller)!=before or set(tool.registered)!=registered
            or e.last_submission_feedback['code']!='unchanged_source'):raise ValueError('Rejected no-op changed authority or executed work')
        if kind=='recover':
            _,state=packet(e)
            if state['last_submission_feedback']['attempts_remaining']!=1 or state['submission_attempts_used']!=1:raise ValueError('No-op feedback missing from request')
            send(SUBMIT,{'parent_snapshot_id':e.sid,'files':task.reference()});send(NAME,{'snapshot_id':e.sid})
            receipt=completion(e);final,private=independent(controller,e,receipt,'noop-recover-private')
            if not final['independent_passed']:raise ValueError('Controlled changed candidate failed')
            final.update(acceptance_finalized=True,submission_attempts=e.submission_attempts,unchanged_rejections=len(e.unchanged_rejections))
        else:
            if kind=='exhaust':send(SUBMIT,{'parent_snapshot_id':e.sid,'files':dict(e.files)})
            final=completion(e);private=None
            if final['status']!='blocked_unchanged_submission' or final['independent_allowed'] is not False:raise ValueError('Exhausted no-op did not block')
            try:e.dispatch(SUBMIT,{'parent_snapshot_id':e.sid,'files':task.reference()})
            except ValueError:pass
            else:raise ValueError('Third submission escaped attempt budget')
            try:packet(e)
            except ValueError:pass
            else:raise ValueError('Exhausted episode requested extra completion')
        encoded=json.dumps(packets)
        if any(g in encoded for g in task.PRIVATE_GROUPS):raise ValueError('Private oracle leaked into packets')
        (work/('controlled-'+label+'.json')).write_text(json.dumps({'packets':packets,'history':history,'terminal':final,'independent':private},indent=2)+'\n')
        cases[label]={'models_evaluated':False,'turns':turn,'native_calls':len(history),'attempts':e.submission_attempts,
                      'submissions':e.edits,'unchanged_rejections':len(e.unchanged_rejections),'terminal':final}
    return {'passed':True,'cases':cases}


def evaluate(base,work):
    r={'stage':'offline-mobile-noop-recovery-107','passed':False,'noop_recovery_controls_passed':False,
       'models_evaluated':False,'model_requests_started':0,'model_generations':0,'model_qualified':False,
       'candidate_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
       'production_services_changed':False,'repository_files_edited':False,'historical_attempt_changed':False,
       'generated_repair':False,'status':'offline_noop_recovery_only','max_submission_attempts':2,
       'noops_consume_attempts':True,'runtime_image':old.isolation.NODE,'scoped_paths':list(PATHS)}
    frozen=snapshot();controller=None;tool=None;initial=None;binding=None
    try:
        initial,binding=bind_failed(base);r['failed_trial_binding']=binding
        controller=Benchmark(base,work);controller.runner.write_bytes((ROOT/'mobile-policy-worker.mjs').read_bytes());original=controller.session.source_guard
        def guard():
            old.acquisition.guard(base,base/'models');original()
            if snapshot()!=frozen or old.sha(controller.runner.read_bytes())!=frozen['mobile-policy-worker.mjs'] or old.sha(controller.syntax_worker.read_bytes())!=frozen['mobile-syntax-worker.mjs']:raise ValueError('Recovery source/runtime changed')
        controller.session.source_guard=guard;r['profile_sha256']=old.sha(json.dumps({'files':frozen,'failed_trial':binding},sort_keys=True).encode())
        tool=ObservedTool(controller,r['profile_sha256']);r['controls']=controls(controller,tool,work,initial);r['noop_recovery_controls_passed']=True
    except BaseException as error:r['error_type']=type(error).__name__
    finally:
        if tool is not None:r['actual_execution_counts']=previous.counts(tool,controller)
        try:
            if controller is not None:controller.close()
            r['owned_containers_cleaned']=True
        except BaseException as error:r['owned_containers_cleaned']=False;r['cleanup_error_type']=type(error).__name__
        try:
            old.acquisition.guard(base,base/'models');source,check=bind_failed(base)
            if source!=initial or check!=binding or snapshot()!=frozen:raise ValueError('Recovery lineage changed')
            for gate in getattr(controller,'gates',[]):gate.current()
        except BaseException as error:r['guard_error_type']=type(error).__name__
        r['passed']=r['noop_recovery_controls_passed'] and r.get('owned_containers_cleaned') is True and not any(k in r for k in ('error_type','cleanup_error_type','guard_error_type'))
        if not r['passed']:r['status']='blocked'
        r['source_sha256']=frozen;r['files']={str(p.relative_to(work)):old.sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(r,indent=2)+'\n');print('Manifest:',work/'manifest.json',flush=True)
        print('Offline bounded no-op recovery passed:',r['passed'],'| no inference; both pauses remain required.',flush=True)
    return r


def main():
    os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);base=p.parse_args().base.absolute()
    old.acquisition.guard(base,base/'models');bind_failed(base);old.compatibility.verify_images()
    with os.fdopen(old.acquisition.private_open(base/'fbm-coder-19/worker.lock',os.O_RDWR|os.O_CREAT),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (base/'coder-tools/coder-107-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='mobile-noop-controls.',dir=base/'coder-tools'));marker.write(str(work)+'\n')
        print('=== CODER-107: offline unchanged-submission feedback and bounded recovery ===',flush=True);print('Evidence:',work,flush=True)
        if not evaluate(base,work)['passed']:raise SystemExit(1)

if __name__=='__main__':
    def stopped(*_):raise InterruptedError('No-op controls interrupted')
    signal.signal(signal.SIGTERM,stopped);main()
