"""CODER-66: five fresh-context reviews, fixed budget, no authors or repairs."""
import argparse
import fcntl
import json
import math
import os
from pathlib import Path
import signal
import subprocess as sp
import tempfile

import aider_adapter
import escaped_task
import install_foundation as foundation
import qualify_model_tools as isolation
import qualify_reservation_benchmark as engine_runtime
import qualify_review_audit as component
import qualify_sampling_comparison as reuse
import reservation_contracts as contracts
import review_calibration as calibration
import review_protocol as protocol
from source_gate import sha,file_bytes

EXPECTED_COMPONENT_SHA='61f5f8a070ebbf873feb4e2691ea8c40ae85b9ab24a2ece07c8a8f5c599e65e9'
PINNED={'qualify_review_model.py'}
MAX_CASES=5
MAX_TOKENS=1024
SAMPLING={**aider_adapter.sampling_settings('qwen-publisher-v1'),
          'temperature':0,'top_p':1.0,'top_k':20,'repeat_penalty':1.0}


def verify_pins(scripts):
    pins=json.loads(reuse.read_artifact(scripts,'review-model-pins.json'))
    if set(pins)!=PINNED:raise ValueError('Review model pin inventory differs')
    for name,digest in pins.items():
        if sha(reuse.read_artifact(scripts,name))!=digest:raise ValueError('Review model source changed')
    component.verify_pins(scripts)
    return pins


def bound_component(base,path):
    root=path.parent
    if path.name!='manifest.json' or not root.is_relative_to(base/'coder-tools'):
        raise ValueError('Expected saved coder-tools review component')
    raw=reuse.read_artifact(root,'manifest.json')
    if sha(raw)!=EXPECTED_COMPONENT_SHA:raise ValueError('CODER-65 hash differs from owner receipt')
    m=json.loads(raw)
    required={'experiment':'CODER-65','passed':True,'protocol_qualified_offline':True,
        'models_evaluated':False,'model_qualified':False,'worker_connected':False,
        'automatic_coding_enabled':False,'candidate_modified':False,'candidate_accepted':False,'containers_created':0}
    if any(type(m.get(k)) is not type(v) or m.get(k)!=v for k,v in required.items()) or any(m.get(k) for k in ('error','guard_error')):
        raise ValueError('Expected qualified offline review component, not a model result')
    expected={name:{'transport_fixture_passed':True,'wrong_verdict_rejected':True,'models_evaluated':False}
              for name,_,_ in calibration.fixtures()}
    controls=m.get('controls')
    if (not isinstance(controls,dict) or set(controls)!=set(expected)
            or any(not isinstance(controls[n],dict) or set(controls[n])!=set(e)
                   or any(type(controls[n][k]) is not bool or controls[n][k] is not v for k,v in e.items())
                   for n,e in expected.items())):
        raise ValueError('Offline review control inventory differs')
    binding={'path':str(path),'files':{'manifest.json':sha(raw)},'prior_trial':m['prior_trial']}
    def read(name):
        data=reuse.read_artifact(root,name)
        if sha(data)!=m.get('files',{}).get(name):raise ValueError('Offline review artifact changed')
        binding['files'][name]=sha(data);return data
    if json.loads(read('binding.json'))!=m['prior_trial']:raise ValueError('Saved prior trial binding differs')
    source,prior,diagnosis=component.audit_trial(base,Path(m['prior_trial']['path']))
    if prior!=m['prior_trial'] or diagnosis!=m.get('diagnosis'):raise ValueError('Saved source/audit diagnosis differs')
    for i,message in enumerate(protocol.messages(source)):
        if read('message-'+str(i)+'.txt').decode()!=message['content']:raise ValueError('Qualified public packet differs')
    if json.loads(read('review-schema.json'))!=protocol.response_format(source):raise ValueError('Qualified citation schema differs')
    current(binding)
    return binding


def current(binding):
    for name,digest in binding['files'].items():
        if sha(reuse.read_artifact(Path(binding['path']).parent,name))!=digest:raise ValueError('Prior component changed during review')
    component.unchanged(binding['prior_trial'])


def verify_slots(data):
    if not isinstance(data,list) or len(data)!=1 or not isinstance(data[0],dict):raise ValueError('Expected one owned inference slot')
    slot=data[0];params=slot.get('params')
    if slot.get('is_processing') is not False or not isinstance(params,dict):raise ValueError('No completed sampling slot')
    for key,value in SAMPLING.items():
        observed=params.get(key)
        if type(observed) not in (int,float) or not math.isfinite(observed) or not math.isclose(observed,value,rel_tol=0,abs_tol=1e-5):
            raise ValueError('Review effective sampler differs at '+key)
    if params.get('n_predict')!=MAX_TOKENS or params.get('samplers')!=[
        'penalties','dry','top_n_sigma','top_k','typ_p','top_p','min_p','xtc','temperature']:
        raise ValueError('Review output budget/sampling chain differs')
    return {'slot':slot.get('id'),'sampling':{k:params[k] for k in SAMPLING},'n_predict':params['n_predict']}


def prepare(controller,work):
    fixtures=calibration.fixtures()
    if len(fixtures)!=MAX_CASES:raise ValueError('Declared five-case budget differs')
    prepared=[]
    for i,(label,source,expected) in enumerate(fixtures,1):
        context={n:escaped_task.BASELINE[n] for n in ('inventory.mjs','reservations.mjs')}
        released=controller.gate('source-'+str(i),{'keys.mjs':source,**context})
        source=file_bytes(released.cache,'keys.mjs').decode()
        messages=protocol.messages(source)
        public=json.loads(messages[1]['content'])
        public['read_only_context']={n:file_bytes(released.cache,n).decode() for n in context}
        messages[1]['content']=json.dumps(public,indent=2,ensure_ascii=True)
        messages[0]['content']+=' Candidate source_lines are keys.mjs. The provided read_only_context contains its exact helper and caller; only candidate line IDs may be cited. Do not assume a missing helper implementation.'
        prompt=controller.gate('prompt-'+str(i),{'message-'+str(n)+'.txt':m['content'] for n,m in enumerate(messages)})
        messages=[{**m,'content':file_bytes(prompt.cache,'message-'+str(n)+'.txt').decode()} for n,m in enumerate(messages)]
        # The private label/rubric is never in the model packet or its source mounts.
        prepared.append({'label':label,'source':source,'expected':expected,'messages':messages})
    return prepared


def request(controller,client,directory,case):
    packet={'model':'Qwen-Coder-Tools','messages':case['messages'],**SAMPLING,
            'max_tokens':MAX_TOKENS,'stream':False,'cache_prompt':False,
            'response_format':protocol.response_format(case['source'])}
    raw=json.dumps(packet).encode()
    if len(raw)>48000:raise ValueError('Review context exceeded fixed bound')
    (directory/'request.json').write_bytes(raw)
    with (directory/'request.json').open('rb') as inp,(directory/'response.json').open('wb') as out,(directory/'http.log').open('wb') as err:
        process=sp.Popen(['docker','exec','-i',client,'node','-e',isolation.HTTP,'post'],stdin=inp,stdout=out,stderr=err)
        try:controller.session.wait(process,620)
        finally:
            if process.poll() is None:process.kill();process.wait(timeout=10)
    controller.session.guard()
    if process.returncode!=0:raise ValueError('Review transport failed; no retry')
    response=reuse.read_artifact(directory,'response.json')
    if len(response)>2*1024**2:raise ValueError('Oversized review response')
    probe=sp.run(['docker','exec',client,'node','-e',isolation.HTTP,'slots'],capture_output=True,timeout=15,check=True)
    slots=json.loads(probe.stdout)
    (directory/'sampling-slots.json').write_text(json.dumps(slots,indent=2)+'\n')
    effective=verify_slots(slots)
    (directory/'effective-sampling.json').write_text(json.dumps(effective,indent=2)+'\n')
    controller.session.guard()
    return json.loads(response),effective


def grade(response,case):
    result={'label':case['label'],'passed':False,'protocol_valid':False,'expected_requirement_ids':sorted(case['expected'])}
    try:
        value=contracts.answer(response)
        scored=calibration.score(value,case['source'],case['expected'])
        result.update(passed=scored['passed'],protocol_valid=True,review=scored['normalized'],
                      false_positive=not case['expected'] and value['disposition']=='needs_changes',
                      false_negative=bool(case['expected']) and value['disposition']=='approve')
    except (ValueError,TypeError,KeyError):result['protocol_error']='Model response did not satisfy the declared bound-source protocol'
    return result


def metrics(cases):
    return {'cases_recorded':len(cases),'rubric_passes':sum(c['passed'] for c in cases),
            'protocol_invalid':sum(not c['protocol_valid'] for c in cases),
            'false_positive_cases':sum(c.get('false_positive',False) for c in cases),
            'false_negative_cases':sum(c.get('false_negative',False) for c in cases),
            'protocol_valid_rubric_failures':sum(c['protocol_valid'] and not c['passed'] for c in cases),
            'scope':'One known correct reference and four known mutations; not held-out/repeated-run or prose-truth verification.'}


def evaluate(base,work,binding):
    controller=None
    result={'experiment':'CODER-66','passed':False,'models_evaluated':False,'reviewer_qualified':False,
        'comment_accuracy_verified':False,'worker_connected':False,'automatic_coding_enabled':False,
        'candidate_modified':False,'prior_component':binding,'cases':[],'model_calls_started':0,
        'max_model_calls':MAX_CASES,'max_tokens_per_call':MAX_TOKENS,'max_repairs':0,
        'model_sha256':isolation.MODEL_SHA,'engine':isolation.ENGINE,'sampling':SAMPLING,
        'scope':'Bounded known-case review calibration only; not independent-model or general reviewer qualification.'}
    try:
        harness=work/'harness';harness.mkdir()
        for path in Path(__file__).parent.glob('*.py'):(harness/path.name).write_bytes(path.read_bytes())
        controller=engine_runtime.Benchmark(base,work,timeout_seconds=9000)
        cases=prepare(controller,work)
        current(binding)
        client=engine_runtime.ready_engine(controller,base)
        for index,case in enumerate(cases,1):
            current(binding);controller.session.guard()
            directory=work/('review-'+str(index));directory.mkdir()
            # Persist expected grading privately; it never enters request().
            (directory/'rubric.json').write_text(json.dumps({'label':case['label'],'expected_requirement_ids':sorted(case['expected'])})+'\n')
            result['model_calls_started']=index
            print('Qwen review case '+str(index)+' of '+str(MAX_CASES)+': one fresh-context completion',flush=True)
            response,effective=request(controller,client,directory,case)
            entry=grade(response,case);entry.update(usage=response.get('usage'),effective_sampling=effective)
            result['cases'].append(entry)
            (directory/'host-grading.json').write_text(json.dumps(entry,indent=2)+'\n')
            print('Review case '+str(index)+': '+('rubric passed' if entry['passed'] else 'rubric failed'),flush=True)
        result['calibration_passed']=len(result['cases'])==MAX_CASES and all(c['passed'] for c in result['cases'])
    except (Exception,KeyboardInterrupt) as error:result.update(error=str(error)[:1000])
    finally:
        try:
            if controller is not None:controller.close()
            result['owned_containers_cleaned']=True
        except (Exception,KeyboardInterrupt) as error:result['cleanup_error']=str(error)[:1000]
        try:current(binding);foundation.guard(base);verify_pins(Path(__file__).parent)
        except (Exception,KeyboardInterrupt) as error:result['guard_error']=str(error)[:1000]
        result['metrics']=metrics(result['cases'])
        for path in work.glob('review-*/response.json'):
            try:
                tokens=json.loads(reuse.read_artifact(path.parent,path.name)).get('usage',{}).get('completion_tokens')
                if type(tokens) is int and tokens>0:result['models_evaluated']=True
            except (ValueError,TypeError):pass
        result['passed']=(result.get('calibration_passed') is True and result['models_evaluated'] is True
            and result.get('owned_containers_cleaned') is True and not any(result.get(k) for k in ('error','cleanup_error','guard_error')))
        result['files']={str(p.relative_to(work)):sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


def main():
    parser=argparse.ArgumentParser()
    for name in ('base','component-receipt'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();os.umask(0o077);base=args.base.resolve(strict=True);foundation.guard(base)
    if (os.getuid(),os.getgid())!=(1001,1001):raise ValueError('Qualified inference requires 1001:1001')
    verify_pins(Path(__file__).parent);binding=bound_component(base,args.component_receipt)
    def stop(signum,frame):raise KeyboardInterrupt('Owner interrupted bounded review calibration')
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    with (base/'fbm-coder-19/worker.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        once=base/'coder-tools/coder-66-once'
        try:once.mkdir(mode=0o700)
        except FileExistsError:raise ValueError('CODER-66 already has an attempt; inspect it instead of relaunching') from None
        work=Path(tempfile.mkdtemp(prefix='review-model.',dir=base/'coder-tools'))
        (once/'attempt.json').write_text(json.dumps({'experiment':'CODER-66','evidence':str(work),'max_model_calls':MAX_CASES,'max_repairs':0},indent=2)+'\n')
        print('=== CODER-66: actual Qwen source-indexed review calibration ===',flush=True)
        print('Evidence:',work,flush=True)
        result=evaluate(base,work,binding)
        print('Metrics:',json.dumps(result['metrics']),flush=True)
        print('Manifest:',work/'manifest.json',flush=True)
        print('Both pauses remain required. No author/repair, worker enablement or production change.',flush=True)
        if not result['passed']:raise SystemExit('CODER-66 FAILED: fixed calibration budget ended; inspect saved cases')
        print('=== CODER-66 PASS: bounded known-case calibration only; broader reviewer qualification remains open ===',flush=True)


if __name__=='__main__':main()
