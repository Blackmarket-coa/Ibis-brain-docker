"""CODER-113: cached 30B read-only comparison against sealed CODER-112; unchanged grading."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import tempfile
import time
import stat
import qualify_mobile_source_diagnosis_fixed as fixed
from episode_diagnostics import Trace
import qualify_mobile_source_diagnosis as historical
from mobile_source_diagnosis import PROFILE,packet,snapshot_id,truth
from mobile_observed_episode import verified_report
from mobile_compiler_episode import verified_syntax
from mobile_bundle_episode import read_bundle,file_hashes,bundle_hash,PATHS
from qualify_mobile_source_diagnosis import cases,protocol_controls,request_once,InvalidReport,fixture_answer

old=historical.old;task=historical.task;ROOT=Path(__file__).resolve().parent
PATH='coder-tools/mobile-source-diagnosis-fixed.94ehqmg7/manifest.json'
SHA='43106af2230b387d2b8629113e1d60f9faf5f54251651d327df6572fbb1fc1f8'


def bind_saved(base):
    raw=old.reuse.read_artifact(base,PATH)
    if old.sha(raw)!=SHA:raise ValueError('Exact failed CODER-112 receipt differs')
    r=json.loads(raw);root=(base/PATH).parent;saved,binding=fixed.bind_saved(base);frozen=fixed.snapshot()
    profile=old.sha(json.dumps({'files':frozen,'saved_trial':binding},sort_keys=True).encode())
    wanted={'stage':'read-only-source-diagnosis-112','passed':False,'protocol_controls_passed':True,'models_evaluated':True,
            'model_requests_started':2,'model_responses_with_usage':2,'engine_phase':'ready','owned_containers_cleaned':True,
            'model_qualified':False,'reviewer_qualified':False,'candidate_qualified':False,'automatic_coding_enabled':False,
            'worker_connected':False,'production_services_changed':False,'source_edited':False,'historical_attempt_changed':False,
            'generated_repair':False,'open_ended_defect_discovery_qualified':False,'prose_truth_verified':False,'status':'blocked'}
    if (any(type(r.get(k)) is not type(v) or r.get(k)!=v for k,v in wanted.items())
        or any(r.get(k) for k in ('error_type','cleanup_error_type','guard_error_type'))
        or r['source_sha256']!=frozen or r['saved_trial_binding']!=binding or r['profile_sha256']!=profile
        or r['actual_execution_counts']!={'syntax_runs':2,'modules_parsed':4,'observation_runs':2,'observation_calls':8,'public':0,'independent':0}
        or set(r['cases'])!={'case-a','case-b'}):raise ValueError('Failed Next comparison lineage differs')
    def read(name):
        data=old.reuse.read_artifact(root,name)
        if old.sha(data)!=r['files'].get(name):raise ValueError('Sealed Next artifact changed')
        return data
    for label,files,markers in cases(saved):
        c=r['cases'][label];sid=snapshot_id(files,profile)
        for p in PATHS:
            if read('source-'+label+'/source/'+p).decode()!=files[p]:raise ValueError('Sealed Next source differs')
        syntax=verified_syntax(json.loads(read('parse-'+label+'/syntax.json')),files)
        observed=verified_report(json.loads(read('oracle-'+label+'/observations.json')),files)
        req=json.loads(read('model-'+label+'/request.json'));response=json.loads(read('model-'+label+'/response.json'))
        if (req!=packet(files,sid) or c['source_sha256']!=file_hashes(files) or c['bundle_sha256']!=bundle_hash(files)
            or c['snapshot_id']!=sid or c['syntax']!=syntax or c['oracle_observations']!=observed
            or c['expected_predictions']!=truth(observed) or c['protocol_controls']!=protocol_controls(files,sid,markers,truth(observed))
            or c['protocol_valid'] is not False or c['predictions_match'] is not False or c.get('error_type')!='InvalidReport'
            or 'answer' in c or historical.verify_usage(response,768)!=json.loads(read('model-'+label+'/verified-usage.json'))):raise ValueError('Sealed Next case/request differs')
        try:historical.decode(response,files,sid,markers)
        except ValueError:pass
        else:raise ValueError('Sealed invalid Next report unexpectedly valid')
    return saved,{'path':str(base/PATH),'sha256':SHA,'profile_sha256':profile,'saved_bundle_sha256':bundle_hash(saved),
        'prior_model_requests':2,'prior_model_responses':2,'prior_protocol_valid_cases':0,'prior_correct_cases':0,
        'historical_failure_preserved':True,'comparison_scope':'same source, questions, protocol and sampling; model changed'}


def snapshot():return {**fixed.snapshot(),**{n:old.sha((ROOT/n).read_bytes()) for n in ('qualify_mobile_source_baseline.py',)}}

class Benchmark(historical.Benchmark):
    def __init__(self,base,work):
        super().__init__(base,work);self.session.owner='coder-source-diagnosis-113';self.session.label='bmc.owner=coder-source-diagnosis-113';self.session.prefix='bmc-coder-source-diagnosis-113-'+work.name.rsplit('.',1)[-1]


MODEL_NAME='Qwen3-Coder-30B-A3B-Instruct-Q8_0.gguf'

def model_identity(path):
    s=path.lstat()
    if not stat.S_ISREG(s.st_mode):raise ValueError('Cached baseline must be a regular file')
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)


def verify_baseline(base,guard):
    model=base/'models'/MODEL_NAME
    before=model_identity(model)
    print('Verifying existing cached 30B baseline; no download',flush=True)
    digest=old.acquisition.hash_file(model,guard)
    if model_identity(model)!=before or digest!=old.isolation.MODEL_SHA:raise ValueError('Cached baseline identity differs')
    guard();return model


def ready_engine(controller,base,report):
    session=controller.session
    with Trace(report).phase('bind_evidence'):
        report['engine_phase']='verify-existing-baseline';model=verify_baseline(base,session.guard);controller.baseline_identity=(model,model_identity(model))
        report['available_ram_before_start']=old.compatibility.memory_available();report['engine_phase']='create-engine'
        engine=session.create('engine',old.isolation.ENGINE,['--mount',f'type=bind,src={model},dst=/model.gguf,readonly'],
            ['-m','/model.gguf','--alias','Qwen-Coder-Tools','--host','127.0.0.1','--port','8080','-t','16','-c','8192','-np','1','-b','128','-ub','128','--jinja'],
            memory=96*1024**3,cpus=None,mounts={'/model.gguf':(str(model),False)})
        print('Emergency stop (isolated CODER-113 engine): docker stop -t 3',engine,flush=True);old.isolation.docker('start',engine)
        client=session.create('http',old.isolation.NODE,[],['sleep','2700'],network='container:'+engine,memory=192*1024**2,cpus=1,uid='65534:65534');old.isolation.docker('start',client)
        report['engine_phase']='load-engine';deadline=time.monotonic()+600
        while True:
            session.guard()
            if not json.loads(old.isolation.docker('inspect',engine))[0]['State']['Running']:raise ValueError('Owned continuation engine exited')
            result=old.compatibility.request(session,client,'/health','health')
            if result.get('status')==200 and result.get('body')=={'status':'ok'}:
                report['engine_phase']='ready';print('Cached 30B ready: read-only source prediction cases',flush=True);return client
            if time.monotonic()>=deadline:raise TimeoutError('Continuation engine readiness deadline exceeded')
            time.sleep(5)


def evaluate(base,work):
    r={'stage':'cached-baseline-source-diagnosis-113','passed':False,'protocol_controls_passed':False,'models_evaluated':False,
       'sealed_next_failure_preserved':True,'baseline_model_sha256':old.isolation.MODEL_SHA,'baseline_model_name':MODEL_NAME,'max_model_requests':2,'max_requests_per_case':1,'model_qualified':False,'reviewer_qualified':False,'candidate_qualified':False,
       'automatic_coding_enabled':False,'worker_connected':False,'production_services_changed':False,'source_edited':False,
       'historical_attempt_changed':False,'generated_repair':False,'human_control_derivative_created':False,'derivatives_are_model_repairs':False,
       'open_ended_defect_discovery_qualified':False,'prose_truth_verified':False,'status':'blocked','cases':{},'request_profile':PROFILE}
    frozen=snapshot();controller=None;saved=None;binding=None;prepared=[]
    try:
        saved,binding=bind_saved(base);r['saved_trial_binding']=binding;controller=Benchmark(base,work);controller.runner.write_bytes((ROOT/'mobile-policy-worker.mjs').read_bytes());original=controller.session.source_guard
        def guard():
            old.acquisition.guard(base,base/'models');original()
            identity=getattr(controller,'baseline_identity',None)
            if identity is not None and model_identity(identity[0])!=identity[1]:raise ValueError('Verified baseline changed')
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
            identity=getattr(controller,'baseline_identity',None)
            if identity is not None and model_identity(identity[0])!=identity[1]:raise ValueError('Verified baseline changed before finalization')
            for gate in getattr(controller,'gates',[]):gate.current()
        except BaseException as error:r['guard_error_type']=type(error).__name__
        r['comparison_completed']=(r['protocol_controls_passed'] and r['model_requests_started']==2 and responses==2 and len(r['cases'])==2
            and r.get('owned_containers_cleaned') is True and not any(k in r for k in ('error_type','cleanup_error_type','guard_error_type')))
        r['comparison']={'next_sealed':{'receipt_sha256':SHA,'protocol_valid_cases':0,'all_predictions_correct_cases':0,'original_grade_preserved':True},
            'baseline_current':r['metrics'],'scope':'two disclosed cases only; no general model or reviewer qualification'}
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
        with (base/'coder-tools/coder-113-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='mobile-source-baseline.',dir=base/'coder-tools'));marker.write(str(work)+'\n')
        print('=== CODER-113: cached baseline; same two read-only predictions; no edits or repairs ===',flush=True);print('Evidence:',work,flush=True)
        if not evaluate(base,work)['passed']:raise SystemExit(1)

if __name__=='__main__':
    def stopped(*_):raise InterruptedError('Source diagnosis interrupted')
    signal.signal(signal.SIGTERM,stopped);main()
