"""CODER-62: exact saved form-source/runtime/review audit, zero inference."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import tempfile

import form_diagnosis as audit
import form_task as task
from form_runtime import FormRuntime
import install_foundation as foundation
import qualify_fresh_form as trial
import qualify_sampling_comparison as reuse
from source_gate import sha

PINNED = {'form_diagnosis.py','qualify_form_diagnosis.py'}


def verify_pins(scripts):
    pins = json.loads(reuse.read_artifact(scripts,'form-diagnosis-pins.json'))
    if set(pins)!=PINNED: raise ValueError('Diagnostic pin inventory differs')
    for name,expected in pins.items():
        if sha(reuse.read_artifact(scripts,name))!=expected: raise ValueError('Diagnostic implementation changed')
    trial.verify_pins(scripts)
    return pins


def evaluate(base,work,sources,data,binding,review):
    scripts=Path(__file__).resolve().parent;controller=None
    result={'experiment':'CODER-62','passed':False,'completed':False,'models_evaluated':False,
        'worker_connected':False,'automatic_coding_enabled':False,'candidate_modified':False,
        'candidate_accepted':False,'original':binding,'review_audit':review,'results':{},
        'scope':'Offline saved-byte audit; TextDecoder exposure is a diagnostic counterfactual, not a runtime upgrade'}
    try:
        harness=work/'harness';harness.mkdir()
        for name in [p.name for p in scripts.glob('*.py')]+['csv-runtime/worker.mjs','reservation-benchmark/worker.mjs']:
            target=harness/name;target.parent.mkdir(exist_ok=True);target.write_bytes((scripts/name).read_bytes())
        special=harness/'form-diagnostic/worker.mjs';special.parent.mkdir()
        special.write_text(audit.diagnostic_worker((scripts/'csv-runtime/worker.mjs').read_text()))
        (work/'cases').mkdir();(work/'cases/dev.json').write_bytes(trial.serialized(data))
        controller=FormRuntime(base,work,(data,))
        for exposed in (False,True):
            profile='diagnostic-textdecoder' if exposed else 'historical'
            controller.runner=special if exposed else harness/'csv-runtime/worker.mjs'
            for name,source in [('reference',task.REFERENCE)]+list(sources.items()):
                audit.unchanged(binding)
                label=profile+'-'+name
                report=controller.verify(label,controller.gate(label,source),data)
                result['results'][label]={'report':report,'source_sha256':{n:sha(t.encode()) for n,t in source.items()},
                                          'counterfactual_api_exposure':exposed}
                passed=audit.score(report)
                expected=set(task.VIOLATIONS) if name=='reference' else (set(task.VIOLATIONS)-{'validation'} if exposed else {'validation'})
                if passed!=expected: raise ValueError('Saved-source score pattern differs: '+label)
                if exposed:
                    observations=audit.log_probes(reuse.read_artifact(work,label+'/runtime.log'))
                    audit.verify_probe_pattern(observations['probes'],name!='reference')
                    result['results'][label]['observations']=observations
        result.update(passed=True,completed=True,audit_controls_passed=True,
            diagnosis='Unavailable TextDecoder explains broad valid-input rejection; unchanged candidates still fail raw-wire validation with that API exposed.',
            review_observations='Contract quote was correctly rejected. Reference/probes require empty-segment rejection and support empty pairs, first-equals splitting and valid UTF-8; the saved review claims otherwise.')
    except (Exception,KeyboardInterrupt) as error:result.update(passed=False,error=str(error)[:1000])
    finally:
        try:
            if controller is not None:controller.close()
            result['owned_containers_cleaned']=True
        except (Exception,KeyboardInterrupt) as error:result.update(passed=False,cleanup_error=str(error)[:1000])
        try:audit.unchanged(binding);foundation.guard(base);verify_pins(scripts)
        except (Exception,KeyboardInterrupt) as error:result.update(passed=False,guard_error=str(error)[:1000])
        result['files']={str(p.relative_to(work)):sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


def main():
    parser=argparse.ArgumentParser()
    for name in ('base','failed-receipt'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();os.umask(0o077);base=args.base.resolve(strict=True);foundation.guard(base)
    if (os.getuid(),os.getgid())!=(1001,1001):raise ValueError('Qualified runtime requires 1001:1001')
    verify_pins(Path(__file__).resolve().parent)
    sources,data,binding,review=audit.saved_trial(base,args.failed_receipt)
    def stop(signum,frame):raise KeyboardInterrupt('Owner interrupted offline form diagnosis')
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    with (base/'fbm-coder-19/worker.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        once=base/'coder-tools/coder-62-once'
        try:once.mkdir(mode=0o700)
        except FileExistsError:raise ValueError('CODER-62 already has an attempt; inspect it instead of relaunching') from None
        work=Path(tempfile.mkdtemp(prefix='form-diagnosis.',dir=base/'coder-tools'))
        (once/'attempt.json').write_text(json.dumps({'experiment':'CODER-62','evidence':str(work),'models_evaluated':False},indent=2)+'\n')
        print('=== CODER-62: offline saved-source, runtime-capability and review audit ===',flush=True)
        print('Evidence:',work,flush=True)
        result=evaluate(base,work,sources,data,binding,review)
        print('Manifest:',work/'manifest.json',flush=True)
        print('No inference or source edits. TextDecoder exposure is diagnostic only. Both pauses remain required.',flush=True)
        if not result['passed']:raise SystemExit('CODER-62 FAILED: inspect saved diagnostic evidence')
        print('=== CODER-62 PASS: runtime mismatch and remaining source defect verified; candidates remain rejected ===',flush=True)


if __name__=='__main__':main()
