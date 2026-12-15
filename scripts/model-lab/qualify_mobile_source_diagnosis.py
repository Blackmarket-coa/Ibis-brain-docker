"""CODER-111: two fresh-context read-only source predictions, no edit/repair authority."""
import argparse
import copy
import difflib
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import tempfile
import qualify_mobile_exact_edit_model as previous
import audit_mobile_entry as causal
from mobile_source_diagnosis import PROFILE,TOOL,KEYS,packet,snapshot_id,decode,validate,truth
from mobile_observed_episode import verified_report
from mobile_compiler_episode import verified_syntax
from mobile_exact_edits import apply_edits
from mobile_bundle_episode import file_hashes,bundle_hash,read_bundle,PATHS
from mobile_bundle_request import verify_usage
from reservation_contracts import unique
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME

old=previous.old;task=previous.task;ROOT=Path(__file__).resolve().parent
PATH='coder-tools/mobile-exact-model.g0l4sdb3/manifest.json'
SHA='d4ac17a0efc08021c9153382209aca01f3662bbbde54db4effb4d9552a0b323a'
PROFILE_SHA='6efbb264c4c76ae330873f58fbc2e1ea57bfe5185d0950213679ed7f114ee07a'
CURRENT_HASHES={task.ENTRY:'b6f15baec9e0db38254ef5e24465780cedc1064458c81af892aab06f3c5a02be',task.HELPER:'6a6d31c6567b9788b5c8ddba040999f88094035dc7c50391c25f9f7309696763'}

class InvalidReport(ValueError):pass


def bind_saved(base):
    raw=old.reuse.read_artifact(base,PATH)
    if old.sha(raw)!=SHA:raise ValueError('Exact failed CODER-110 receipt differs')
    r=json.loads(raw);root=(base/PATH).parent;initial,binding=previous.bind_controls(base);frozen=previous.snapshot()
    profile=old.sha(json.dumps({'files':frozen,'qualified_exact_edits':binding},sort_keys=True).encode())
    wanted={'stage':'exact-edit-mobile-continuation-110','passed':False,'integration_controls_passed':True,'episode_completed':False,
            'models_evaluated':True,'model_requests_started':5,'model_responses_with_usage':5,'submission_attempts_used':1,
            'submissions_started':1,'unchanged_rejections':0,'repairs_used':0,'owned_containers_cleaned':True,
            'error_type':'ValueError','status':'blocked','model_qualified':False,'candidate_qualified':False,
            'automatic_coding_enabled':False,'worker_connected':False,'production_services_changed':False,
            'repository_files_edited':False,'real_native_files_modified':False,'historical_attempt_changed':False}
    if (any(type(r.get(k)) is not type(v) or r.get(k)!=v for k,v in wanted.items())
        or any(r.get(k) for k in ('cleanup_error_type','guard_error_type')) or r['source_sha256']!=frozen
        or r['qualified_exact_edit_binding']!=binding or r['profile_sha256']!=profile or profile!=PROFILE_SHA
        or r['failure']!={'phase':'validate_submission','turn':5,'submission':2,'code':'phase_failed'}
        or r['actual_model_execution_counts']!={'snapshots':2,'parses':2,'behavioral':2,'independent':0,'modules_parsed':4,'observation_runs':2,'observation_calls':8}
        or len(r['submissions'])!=1 or len(r['development_reports'])!=1 or r['rejected_submissions']!=[]):raise ValueError('Saved failed edit lineage differs')
    def read(name):
        data=old.reuse.read_artifact(root,name)
        if old.sha(data)!=r['files'].get(name):raise ValueError('Saved diagnosis artifact changed')
        return data
    current={p:read('actual-agent-revision-1/source/'+p).decode() for p in PATHS}
    if file_hashes(current)!=CURRENT_HASHES or r['final_source_sha256']!=file_hashes(current) or r['final_bundle_sha256']!=bundle_hash(current):raise ValueError('Saved final source differs')
    for p in PATHS:
        if read('actual-agent-initial/source/'+p).decode()!=initial[p]:raise ValueError('Saved initial source differs')
    parent=r['submissions'][0]['parent_snapshot_id'];sid=r['final_snapshot_id'];seen=set()
    for turn,name in ((1,READ),(2,NAME),(3,SUBMIT),(4,NAME),(5,SUBMIT)):
        req=json.loads(read(f'turn-{turn}/request.json'));state=json.loads(read(f'turn-{turn}/request-state.json'));res=json.loads(read(f'turn-{turn}/response.json'));usage=verify_usage(res,req['max_tokens'])
        if json.loads(read(f'turn-{turn}/verified-usage.json'))!=usage:raise ValueError('Saved real usage differs')
        choice=res['choices'][0];previous.policy.require_native_choice(choice,state['allowed_next']);calls=choice['message']['tool_calls']
        if len(calls)!=1 or calls[0]['function']['name']!=name or calls[0]['id'] in seen:raise ValueError('Saved native phase differs')
        seen.add(calls[0]['id']);args=json.loads(calls[0]['function']['arguments'],object_pairs_hook=unique);expected=parent if turn<=3 else sid
        if state['snapshot_id']!=expected:raise ValueError('Saved current snapshot differs')
        if name!=SUBMIT:
            if args!={'snapshot_id':expected}:raise ValueError('Saved read/test differs')
        else:
            if args['parent_snapshot_id']!=expected or set(args)!={'parent_snapshot_id','edits'}:raise ValueError('Saved submission parent differs')
            if turn==3:
                if state['files']!=initial or apply_edits(initial,args['edits'])!=current:raise ValueError('Saved literal assembly differs')
            else:
                if state['files']!=current or state['current_public_test']!=r['development_reports'][0]['result']:raise ValueError('Saved repair context differs')
                first=args['edits'][0]
                if (len(args['edits'])!=3 or first['path']!=task.HELPER or first['old']!=first['new'] or len(first['old'].encode())!=2000
                    or first['old'] in current[task.HELPER]):raise ValueError('Saved missing-match diagnosis differs')
                try:apply_edits(current,args['edits'])
                except ValueError:pass
                else:raise ValueError('Invalid saved repair was accepted')
    d=r['development_reports'][0];report=d['result'];syntax=json.loads(read('compiler-7/syntax.json'));public=json.loads(read('bundle-test-7/host-verification.json'))
    observed=verified_report(json.loads(read('observe-test-7/observations.json')),current)
    if (d['snapshot_id']!=sid or d['submission']!=1 or report['syntax']!=verified_syntax(syntax,current)
        or report['observations']!=observed['observations'] or report['passed'] is not False or task.complete(public)
        or report['failed_groups']!=causal.FAILURES or report['source_sha256']!=file_hashes(current)
        or report['profile_sha256']!=profile):raise ValueError('Saved failed test evidence differs')
    patch=''.join(''.join(difflib.unified_diff(initial[p].splitlines(True),current[p].splitlines(True),fromfile='a/'+p,tofile='b/'+p)) for p in PATHS)
    if read('continuation.patch').decode()!=patch:raise ValueError('Saved applied diff differs')
    return current,{'path':str(base/PATH),'sha256':SHA,'profile_sha256':profile,'saved_bundle_sha256':bundle_hash(current),
        'original_grade_preserved':True,'accepted_repairs':0,'repair_proposals_rejected':1}


def snapshot():return {**previous.snapshot(),**{n:old.sha((ROOT/n).read_bytes()) for n in ('mobile_source_diagnosis.py','qualify_mobile_source_diagnosis.py')}}

class Benchmark(previous.Benchmark):
    def __init__(self,base,work):
        super().__init__(base,work);self.session.owner='coder-source-diagnosis-111';self.session.label='bmc.owner=coder-source-diagnosis-111';self.session.prefix='bmc-coder-source-diagnosis-111-'+work.name.rsplit('.',1)[-1]


def cases(saved):
    fixed=causal.diagnostic_derivatives(saved)['both']
    marker=next(line.strip() for line in saved[task.HELPER].splitlines() if 'filter' in line and 'startsWith("--")' in line and '!' in line)
    return [('case-a',saved,{'import':causal.BAD_GUARD,'unknown_cli':marker}),
            ('case-b',fixed,{'import':causal.GOOD_GUARD,'unknown_cli':causal.FLAG_CHECK.splitlines()[0].strip()})]


def fixture_answer(files,sid,markers,expected):
    out={}
    for key,path in (('import',task.ENTRY),('unknown_cli',task.HELPER)):
        rows=files[path].splitlines();line=next(i for i,s in enumerate(rows,1) if markers[key] in s)
        out[key]={'path':path,'start_line':line,'end_line':line,'quote':rows[line-1]}
    return {'snapshot_id':sid,'predictions':dict(expected),'evidence':out}


def protocol_controls(files,sid,markers,expected):
    answer=fixture_answer(files,sid,markers,expected);validate(answer,files,sid,markers)
    wrong=copy.deepcopy(answer);wrong['predictions']['import_status']=(expected['import_status']+1)%3
    if validate(wrong,files,sid,markers)['predictions']==expected:raise ValueError('Wrong predictions gained credit')
    for mutant in ('snapshot','quote','type','scope'):
        bad=copy.deepcopy(answer)
        if mutant=='snapshot':bad['snapshot_id']='0'*64
        elif mutant=='quote':bad['evidence']['import']['quote']+='forged'
        elif mutant=='type':bad['predictions']['import_status']=True
        else:bad['evidence']['unknown_cli']['path']=task.ENTRY
        try:validate(bad,files,sid,markers)
        except ValueError:continue
        raise ValueError('Read-only negative control accepted')
    return {'passed':True,'models_evaluated':False,'valid_source_report_accepted':True,'wrong_prediction_not_credited':True,
            'invalid_source_reports_rejected':4}


def request_once(controller,client,files,sid,markers,directory):
    directory.mkdir();request=packet(files,sid);controller.session.guard();(directory/'request.json').write_text(json.dumps(request,ensure_ascii=False))
    with (directory/'request.json').open('rb') as inp,(directory/'response.json').open('wb') as out,(directory/'http.log').open('wb') as err:
        process=sp.Popen(['docker','exec','-i',client,'node','-e',old.isolation.HTTP,'post'],stdin=inp,stdout=out,stderr=err)
        try:controller.session.wait(process,620)
        finally:
            if process.poll() is None:process.kill();process.wait(timeout=10)
    raw=old.reuse.read_artifact(directory,'response.json')
    if len(raw)>2*1024**2:raise InvalidReport('Oversized read-only response')
    try:
        response=json.loads(raw)
        if not isinstance(response,dict) or not isinstance(response.get('usage'),dict):raise ValueError('Malformed model report frame')
        usage=verify_usage(response,768)
    except (ValueError,UnicodeError,KeyError,TypeError) as error:raise InvalidReport('Invalid report frame or usage') from None
    (directory/'verified-usage.json').write_text(json.dumps(usage,indent=2)+'\n')
    # Host transport/sampler failures are not misgraded as malformed model reports.
    old.effective_sampler(controller.session,client,directory,768)
    try:answer,_=decode(response,files,sid,markers)
    except (ValueError,UnicodeError,KeyError,TypeError) as error:raise InvalidReport('Invalid source-cited report') from None
    controller.session.guard();return answer


# Same cached runtime/resources; only this stage's ownership labels differ.
def ready_engine(controller,base,report):
    session=controller.session
    with Trace(report).phase('bind_evidence'):
        report['engine_phase']='verify-existing-shards';directory=old.compatibility.verify_model(base,session.guard)
        report['available_ram_before_start']=old.compatibility.memory_available();first=old.acquisition.artifacts()[0]['name'];report['engine_phase']='create-engine'
        engine=session.create('engine',old.isolation.ENGINE,['--mount',f'type=bind,src={directory},dst=/models,readonly'],
            ['-m','/models/'+first,'--alias','Qwen-Coder-Tools','--host','127.0.0.1','--port','8080','-t','16','-c','8192','-np','1','-b','128','-ub','128','--jinja'],
            memory=96*1024**3,cpus=None,mounts={'/models':(str(directory),False)})
        print('Emergency stop (isolated CODER-111 engine): docker stop -t 3',engine,flush=True);old.isolation.docker('start',engine)
        client=session.create('http',old.isolation.NODE,[],['sleep','2700'],network='container:'+engine,memory=192*1024**2,cpus=1,uid='65534:65534');old.isolation.docker('start',client)
        report['engine_phase']='load-engine';deadline=time.monotonic()+600
        while True:
            session.guard()
            if not json.loads(old.isolation.docker('inspect',engine))[0]['State']['Running']:raise ValueError('Owned continuation engine exited')
            result=old.compatibility.request(session,client,'/health','health')
            if result.get('status')==200 and result.get('body')=={'status':'ok'}:
                report['engine_phase']='ready';print('Next ready: read-only source prediction cases',flush=True);return client
            if time.monotonic()>=deadline:raise TimeoutError('Continuation engine readiness deadline exceeded')
            time.sleep(5)


def evaluate(base,work):
    r={'stage':'read-only-source-diagnosis-111','passed':False,'protocol_controls_passed':False,'models_evaluated':False,
       'max_model_requests':2,'max_requests_per_case':1,'model_qualified':False,'reviewer_qualified':False,'candidate_qualified':False,
       'automatic_coding_enabled':False,'worker_connected':False,'production_services_changed':False,'source_edited':False,
       'historical_attempt_changed':False,'generated_repair':False,'human_control_derivative_created':False,'derivatives_are_model_repairs':False,
       'open_ended_defect_discovery_qualified':False,'prose_truth_verified':False,'status':'blocked','cases':{},'request_profile':PROFILE}
    frozen=snapshot();controller=None;saved=None;binding=None;prepared=[]
    try:
        saved,binding=bind_saved(base);r['saved_trial_binding']=binding;controller=Benchmark(base,work);controller.runner.write_bytes((ROOT/'mobile-policy-worker.mjs').read_bytes());original=controller.session.source_guard
        def guard():
            old.acquisition.guard(base,base/'models');original()
            if snapshot()!=frozen or old.sha(controller.runner.read_bytes())!=frozen['mobile-policy-worker.mjs'] or old.sha(controller.syntax_worker.read_bytes())!=frozen['mobile-syntax-worker.mjs']:raise ValueError('Read-only source/runtime changed')
        controller.session.source_guard=guard;r['profile_sha256']=old.sha(json.dumps({'files':frozen,'saved_trial':binding},sort_keys=True).encode())
        expected_cases=[{'import_status':2,'unknown_cli_status':0,'unknown_cli_project_reads':2,'unknown_cli_project_writes':2},
                        {'import_status':0,'unknown_cli_status':1,'unknown_cli_project_reads':0,'unknown_cli_project_writes':0}]
        variants=cases(saved);r['human_control_derivative_created']=True
        for (label,files,markers),expected in zip(variants,expected_cases):
            gate=controller.gate('source-'+label,files);sid=snapshot_id(files,r['profile_sha256']);syntax=verified_syntax(controller.syntax('parse-'+label,gate),files)
            if not all(d['syntax_valid'] for d in syntax['files'].values()):raise ValueError('Read-only case syntax invalid')
            observation=verified_report(controller.observe('oracle-'+label,gate),files);actual=truth(observation)
            if actual!=expected:raise ValueError('Known-rule execution controls did not discriminate')
            controls=protocol_controls(files,sid,markers,actual)
            r['cases'][label]={'source_sha256':file_hashes(files),'bundle_sha256':bundle_hash(files),'snapshot_id':sid,'syntax':syntax,
                'oracle_observations':observation,'expected_predictions':actual,'protocol_controls':controls,'protocol_valid':False,'predictions_match':False}
            prepared.append((label,files,markers,gate,sid,actual))
        r['protocol_controls_passed']=True
        client=ready_engine(controller,base,r)
        for label,files,markers,gate,sid,expected in prepared:
            controller.session.guard();gate.current()
            if read_bundle(gate)!=files:raise ValueError('Read-only current source differs')
            print('Next source prediction:',label,'| one fresh-context report; no edits',flush=True)
            case=r['cases'][label]
            try:
                answer=request_once(controller,client,files,sid,markers,work/('model-'+label));case.update(protocol_valid=True,answer=answer,predictions_match=answer['predictions']==expected)
            except InvalidReport as error:case['error_type']=type(error).__name__
            # A source/guard failure always stops; malformed reports alone receive no retry.
            controller.session.guard();gate.current()
            if read_bundle(gate)!=files:raise ValueError('Read-only source changed during report')
    except BaseException as error:r['error_type']=type(error).__name__
    finally:
        requests=list(work.glob('model-case-*/request.json'));r['model_requests_started']=len(requests);responses=0
        for p in work.glob('model-case-*/response.json'):
            try:
                v=json.loads(p.read_text()).get('usage',{}).get('completion_tokens')
                if type(v) is int and v>0:responses+=1
            except Exception:pass
        r['model_responses_with_usage']=responses;r['models_evaluated']=responses>0
        if controller is not None:r['actual_execution_counts']={'syntax_runs':controller.syntax_runs,'modules_parsed':controller.modules_parsed,
            'observation_runs':controller.observation_runs,'observation_calls':controller.observation_calls,'public':controller.counts['public'],'independent':controller.counts['independent']}
        r['metrics']={'cases_recorded':len(r['cases']),'protocol_valid_cases':sum(c['protocol_valid'] for c in r['cases'].values()),
            'all_predictions_correct_cases':sum(c['predictions_match'] for c in r['cases'].values()),
            'scope':'Two disclosed behavior predictions per case with exact source citations; four numeric outputs each. Known saved task and human-corrected control, not open-ended review/prose verification.'}
        try:
            if controller is not None:controller.close()
            r['owned_containers_cleaned']=True
        except BaseException as error:r['owned_containers_cleaned']=False;r['cleanup_error_type']=type(error).__name__
        try:
            old.acquisition.guard(base,base/'models');check_saved,check_binding=bind_saved(base)
            if check_saved!=saved or check_binding!=binding or snapshot()!=frozen:raise ValueError('Read-only lineage differs')
            for gate in getattr(controller,'gates',[]):gate.current()
        except BaseException as error:r['guard_error_type']=type(error).__name__
        r['passed']=(r['protocol_controls_passed'] and r['model_requests_started']==2 and responses==2 and len(r['cases'])==2
            and all(c['protocol_valid'] and c['predictions_match'] for c in r['cases'].values()) and r.get('owned_containers_cleaned') is True
            and not any(k in r for k in ('error_type','cleanup_error_type','guard_error_type')))
        if r['passed']:r['status']='read_only_prediction_trial_only'
        r['source_sha256']=frozen;r['files']={str(p.relative_to(work)):old.sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(r,indent=2)+'\n');print('Manifest:',work/'manifest.json',flush=True)
        print('Read-only predictions passed:',r['passed'],'| metrics:',json.dumps(r['metrics']),flush=True)
        print('Both pauses remain required; no edit, repair, reviewer promotion or production change.',flush=True)
    return r


def main():
    os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);base=p.parse_args().base.absolute()
    old.acquisition.guard(base,base/'models');bind_saved(base);old.compatibility.read_acquisition(base);old.compatibility.verify_images()
    with os.fdopen(old.acquisition.private_open(base/'fbm-coder-19/worker.lock',os.O_RDWR|os.O_CREAT),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (base/'coder-tools/coder-111-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='mobile-source-diagnosis.',dir=base/'coder-tools'));marker.write(str(work)+'\n')
        print('=== CODER-111: two read-only source behavior predictions; no edits or repairs ===',flush=True);print('Evidence:',work,flush=True)
        if not evaluate(base,work)['passed']:raise SystemExit(1)

if __name__=='__main__':
    def stopped(*_):raise InterruptedError('Source diagnosis interrupted')
    signal.signal(signal.SIGTERM,stopped);main()
