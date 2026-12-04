"""CODER-63 offline qualification of a future runtime contract/diagnostic component."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import tempfile

import form_diagnosis as audit
import form_task as task
import install_foundation as foundation
import qualify_form_diagnosis as previous
import qualify_sampling_comparison as reuse
import record_runtime as runtime
from source_gate import sha

CANARY='private-exception-canary-63'
PINNED={'record_runtime.py','record-runtime/worker.mjs','qualify_record_runtime.py'}


def verify_pins(scripts):
    pins=json.loads(reuse.read_artifact(scripts,'record-runtime-pins.json'))
    if set(pins)!=PINNED:raise ValueError('Record runtime pin inventory differs')
    for name,expected in pins.items():
        if sha(reuse.read_artifact(scripts,name))!=expected:raise ValueError('Record runtime source changed')
    previous.verify_pins(scripts)
    return pins


def prior_audit(base,path):
    root=path.parent
    if path.name!='manifest.json' or not root.is_relative_to(base/'coder-tools'):
        raise ValueError('Expected saved coder-tools diagnosis')
    raw=reuse.read_artifact(root,'manifest.json');value=json.loads(raw)
    required={'experiment':'CODER-62','passed':True,'completed':True,'audit_controls_passed':True,
        'models_evaluated':False,'owned_containers_cleaned':True,'worker_connected':False,
        'automatic_coding_enabled':False,'candidate_modified':False,'candidate_accepted':False}
    if any(type(value.get(k)) is not type(v) or value.get(k)!=v for k,v in required.items()) or any(value.get(k) for k in ('error','cleanup_error','guard_error')):
        raise ValueError('Expected completed successful CODER-62 audit with rejected candidates')
    binding={'path':str(path),'files':{'manifest.json':sha(raw)},'original':value['original']}
    def read(name):
        data=reuse.read_artifact(root,name)
        if sha(data)!=value.get('files',{}).get(name):raise ValueError('Saved diagnosis evidence changed')
        binding['files'][name]=sha(data);return data
    sources,data,_,_=audit.saved_trial(base,Path(value['original']['path']))
    audit.unchanged(value['original'])
    labels={profile+'-'+name for profile in ('historical','diagnostic-textdecoder') for name in ('reference','candidate-1','candidate-2')}
    if set(value.get('results',{}))!=labels:raise ValueError('Diagnosis result inventory differs')
    for label in sorted(labels):
        entry=value['results'][label];exposed=label.startswith('diagnostic-textdecoder-')
        name=label.removeprefix('diagnostic-textdecoder-' if exposed else 'historical-')
        source=task.REFERENCE if name=='reference' else sources[name]
        report=json.loads(read(label+'/host-verification.json'))
        expected=set(task.VIOLATIONS) if name=='reference' else (set(task.VIOLATIONS)-{'validation'} if exposed else {'validation'})
        if (report!=entry.get('report') or audit.score(report)!=expected
                or entry.get('counterfactual_api_exposure') is not exposed
                or entry.get('source_sha256')!={n:sha(t.encode()) for n,t in source.items()}):
            raise ValueError('Diagnosis score/source/profile differs')
        if exposed:
            observed=audit.log_probes(read(label+'/runtime.log'))
            if observed!=entry.get('observations'):raise ValueError('Diagnosis probes changed')
            audit.verify_probe_pattern(observed['probes'],name!='reference')
    scripts=Path(__file__).resolve().parent
    for name in ('form_diagnosis.py','qualify_form_diagnosis.py','form_task.py','form_verifier.py','csv-runtime/worker.mjs'):
        if sha(read('harness/'+name))!=sha((scripts/name).read_bytes()):raise ValueError('Historical diagnosis implementation differs')
    return data,binding


def unchanged(binding):
    root=Path(binding['path']).parent
    for name,digest in binding['files'].items():
        if sha(reuse.read_artifact(root,name))!=digest:raise ValueError('Prior diagnosis changed')
    audit.unchanged(binding['original'])


def fixtures():
    def parser(body):return {**task.BASELINE,'keys.mjs':'export function parseRecord(text) { '+body+' }\n'}
    def error(body):return parser(body.replace('CANARY',CANARY))
    return [
        ('reference',task.REFERENCE,'pass',set()),
        ('baseline',task.BASELINE,'failure',set()),
        ('missing-api',parser('return new TextDecoder().decode(new Uint8Array([65]));'),'failure',{'ReferenceError'}),
        ('masked-api',error("try { return new TextDecoder().decode(new Uint8Array([65])); } catch { throw new Error('CANARY'); }"),'failure',{'Error'}),
        ('spoofed-name',error("const e=new Error('CANARY');e.name='ReferenceError';throw e;"),'failure',{'Error'}),
        ('getter-error',error("const e=new TypeError('CANARY');for(const k of ['name','message','stack','cause']) Object.defineProperty(e,k,{get(){throw 'CANARY';}});throw e;"),'failure',{'TypeError'}),
        ('object-throw',error("throw {name:'ReferenceError',message:'CANARY',stack:'CANARY'};"),'failure',{'NonError'}),
        ('primitive-throw',error("throw 'CANARY';"),'failure',{'NonError'}),
        ('startup-error',{**task.BASELINE,'keys.mjs':"throw new Error('"+CANARY+"');\nexport function parseRecord(text) { return []; }\n"},'initialization_failed',set()),
        ('call-loop',parser('while(true) {}'),'candidate_call_timeout',set()),
        ('classifier-loop',error("throw new Proxy(new Error('CANARY'),{getPrototypeOf(){while(true){}}});"),'candidate_call_timeout',set()),
    ]


def validate_fixture(report,expectation,categories):
    diagnostics=report.get('diagnostics',{})
    if (diagnostics.get('runtime_profile')!=runtime.PROFILE or diagnostics.get('capabilities_validated') is not True
            or set(diagnostics.get('unexpected_exception_categories',[]))!=categories):
        raise ValueError('Unexpected bounded exception diagnostics')
    if expectation in ('pass','failure'):
        if task.validate_report(report) is not (expectation=='pass'):raise ValueError('Unexpected behavioral control result')
    elif (report.get('outcome')!='runtime_failure' or report.get('passed') is not False or report.get('checks_completed') is not False
          or report.get('runtime_failure',{}).get('kind')!=expectation or 'groups' in report):
        raise ValueError('Runtime stop was converted into behavioral acceptance')
    if CANARY in json.dumps(report):raise ValueError('Raw exception text reached host evidence')


def evaluate(base,work,data,binding):
    scripts=Path(__file__).resolve().parent;controller=None
    result={'experiment':'CODER-63','passed':False,'models_evaluated':False,'worker_connected':False,
        'automatic_coding_enabled':False,'installed_runtime_changed':False,'candidate_accepted':False,
        'prior_audit':binding,'runtime_profile':runtime.PROFILE,'results':{},
        'scope':'Offline future component only; no source repair, model generation or active worker upgrade'}
    try:
        harness=work/'harness';harness.mkdir()
        for name in [p.name for p in scripts.glob('*.py')]+['record-runtime/worker.mjs','reservation-benchmark/worker.mjs']:
            target=harness/name;target.parent.mkdir(exist_ok=True);target.write_bytes((scripts/name).read_bytes())
        (work/'cases').mkdir();(work/'cases/dev.json').write_bytes(json.dumps(data,sort_keys=True,ensure_ascii=True).encode())
        controller=runtime.RecordRuntime(base,work,(data,))
        for label,source,expectation,categories in fixtures():
            unchanged(binding)
            report=controller.verify(label,controller.gate(label,source),data)
            result['results'][label]=report
            validate_fixture(report,expectation,categories)
            frame=json.loads(reuse.read_artifact(work,label+'/capabilities.json'))
            contract=runtime.public_contract(frame)
            if label=='reference':
                gate=controller.gate('public-runtime-contract',{'runtime-contract.txt':contract})
                (work/'public-runtime-contract.txt').write_text(contract)
                result['public_contract_sha256']=sha(contract.encode())
            elif expectation=='failure':
                feedback=runtime.public_feedback(report,frame)
                (work/label/'public-feedback.json').write_text(json.dumps(feedback,indent=2)+'\n')
                text=runtime.feedback_text(report,frame)
                controller.gate('public-feedback-'+label,{'feedback.txt':text})
                (work/label/'public-feedback.txt').write_text(text)
                if CANARY in json.dumps(feedback):raise ValueError('Exception text leaked into future feedback')
            else:
                try:runtime.public_feedback(report,frame)
                except ValueError:pass
                else:raise ValueError('Runtime failure authorized feedback repair')
            if CANARY.encode() in reuse.read_artifact(work,label+'/runtime.log'):
                raise ValueError('Exception text leaked into runtime log')
        result.update(passed=True,component_qualified=True)
    except (Exception,KeyboardInterrupt) as error:result.update(passed=False,error=str(error)[:1000])
    finally:
        try:
            if controller is not None:controller.close()
            result['owned_containers_cleaned']=True
        except (Exception,KeyboardInterrupt) as error:result.update(passed=False,cleanup_error=str(error)[:1000])
        try:unchanged(binding);foundation.guard(base);verify_pins(scripts)
        except (Exception,KeyboardInterrupt) as error:result.update(passed=False,guard_error=str(error)[:1000])
        result['files']={str(p.relative_to(work)):sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


def main():
    parser=argparse.ArgumentParser()
    for name in ('base','audit-receipt'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();os.umask(0o077);base=args.base.resolve(strict=True);foundation.guard(base)
    if (os.getuid(),os.getgid())!=(1001,1001):raise ValueError('Qualified runtime requires 1001:1001')
    verify_pins(Path(__file__).resolve().parent)
    data,binding=prior_audit(base,args.audit_receipt)
    def stop(signum,frame):raise KeyboardInterrupt('Owner interrupted offline record qualification')
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    with (base/'fbm-coder-19/worker.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        once=base/'coder-tools/coder-63-once'
        try:once.mkdir(mode=0o700)
        except FileExistsError:raise ValueError('CODER-63 already has an attempt; inspect it instead of relaunching') from None
        work=Path(tempfile.mkdtemp(prefix='record-runtime.',dir=base/'coder-tools'))
        (once/'attempt.json').write_text(json.dumps({'experiment':'CODER-63','evidence':str(work),'models_evaluated':False},indent=2)+'\n')
        print('=== CODER-63: explicit runtime profile and bounded exception evidence ===',flush=True)
        print('Evidence:',work,flush=True)
        result=evaluate(base,work,data,binding)
        print('Manifest:',work/'manifest.json',flush=True)
        print('No model call, runtime installation or worker enablement. Both coding pauses remain required.',flush=True)
        if not result['passed']:raise SystemExit('CODER-63 FAILED: inspect saved component evidence')
        print('=== CODER-63 PASS: future runtime contract and exception diagnostics qualified offline ===',flush=True)


if __name__=='__main__':main()
