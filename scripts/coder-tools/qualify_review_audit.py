"""CODER-65: saved CODER-64 audit and future review-protocol fixtures, no inference."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import tempfile

import escaped_task as task
import install_foundation as foundation
import qualify_fresh_escaped as prior
import qualify_sampling_comparison as reuse
import reservation_contracts as contracts
import review_calibration as calibration
import review_protocol as protocol
from source_gate import sha,file_bytes

EXPECTED_TRIAL_SHA='76ab5f76ba463728f93506bb6ba949abf3ed10fea1588bc9fa0b2819798e27ce'
PINNED={'review_protocol.py','review_calibration.py','qualify_review_audit.py'}


def verify_pins(scripts):
    pins=json.loads(reuse.read_artifact(scripts,'review-audit-pins.json'))
    if set(pins)!=PINNED:raise ValueError('Review audit pin inventory differs')
    for name,digest in pins.items():
        if sha(reuse.read_artifact(scripts,name))!=digest:raise ValueError('Review audit source changed')
    prior.verify_pins(scripts)
    return pins


def audit_trial(base,path):
    root=path.parent
    if path.name!='manifest.json' or not root.is_relative_to(base/'coder-tools'):
        raise ValueError('Expected saved coder-tools trial')
    raw=reuse.read_artifact(root,'manifest.json')
    if sha(raw)!=EXPECTED_TRIAL_SHA:raise ValueError('Saved CODER-64 hash differs from owner receipt')
    m=json.loads(raw)
    expected={'experiment':'CODER-64','passed':False,'first_attempt_development_passed':True,'repair_used':False,
        'models_evaluated':True,'owned_containers_cleaned':True,'worker_connected':False,'automatic_coding_enabled':False}
    if any(type(m.get(k)) is not type(v) or m.get(k)!=v for k,v in expected.items()) or any(m.get(k) for k in ('cleanup_error','guard_error')):
        raise ValueError('Expected completed failed review with successful first author')
    if m.get('error')!='CSV review is incomplete or not source-grounded':raise ValueError('Saved failure differs')
    binding={'path':str(path),'files':{'manifest.json':sha(raw)}}
    def read(name):
        data=reuse.read_artifact(root,name)
        if sha(data)!=m.get('files',{}).get(name):raise ValueError('Saved CODER-64 artifact changed')
        binding['files'][name]=sha(data);return data
    files={n:read('edits/'+n).decode() for n in task.BASELINE}
    packet={'choices':[{'finish_reason':'stop','message':{'role':'assistant','content':json.dumps({'files':files})}}]}
    contracts.candidate(packet)
    if any(files[n]!=task.BASELINE[n] for n in ('inventory.mjs','reservations.mjs')):raise ValueError('Read-only transport source differs')
    if len(m.get('attempts',[]))!=1:raise ValueError('Expected one author attempt')
    dev=json.loads(read('candidate-1/host-verification.json'));held=json.loads(read('holdout/host-verification.json'))
    if dev!=m['attempts'][0]['development'] or held!=m.get('holdout') or not task.validate_report(dev) or not task.validate_report(held):
        raise ValueError('Saved development/holdout pass differs')
    read('candidate-1/candidate.patch')
    request=json.loads(read('review/request.json'));response=json.loads(read('review/response.json'))
    if request.get('messages')!=task.review_messages(files):raise ValueError('Reviewer source/public contract snapshot differs')
    review=contracts.answer(response)
    if (not isinstance(review,dict) or set(review)!={'disposition','quote','comment','limitations'}
            or review.get('disposition')!='needs_changes' or not isinstance(review['quote'],str)
            or not 5<=len(review['quote'])<=1000
            or any(not isinstance(review[n],str) or not 5<=len(review[n])<=1500 for n in ('comment','limitations'))):
        raise ValueError('Saved review shape/lengths differ')
    if review['quote'] in files['keys.mjs'] or review['quote'] not in task.CONTRACT:
        raise ValueError('Expected misplaced contract quote, not a candidate quote')
    # This audit proves snapshot/provenance and records actual host passes, not all review semantics.
    return files['keys.mjs'],binding,{
        'review_received_exact_source':True,'development_passed':True,'holdout_passed':True,
        'first_author_only':True,'review_shape_lengths_valid':True,'review_quote_matches_source':False,
        'review_quote_matches_contract':True,'legacy_quote_rejection_correct':True,
        'reviewer_claim_accuracy':'Not established by provenance checks; inspect claims separately.',
        'candidate_source_sha256':sha(files['keys.mjs'].encode())}


def unchanged(binding):
    for name,digest in binding['files'].items():
        if sha(reuse.read_artifact(Path(binding['path']).parent,name))!=digest:raise ValueError('Saved trial changed during audit')


def offline_controls():
    results={}
    for label,source,expected in calibration.fixtures():
        value=calibration.fixture_response(source,expected)
        result=calibration.score(value,source,expected)
        if not result['passed']:raise ValueError('Offline fixture scoring failed')
        # Wrong approvals and false positives must fail quality grading even when protocol-valid.
        wrong={**value,'disposition':'approve','findings':[]} if expected else {
            **value,'disposition':'needs_changes','findings':[{'requirement_id':'R-ESCAPES',
                'line_id':next(iter(protocol.snapshot(source)['lines'])),'comment':'Deliberate false-positive transport fixture.'}]}
        if calibration.score(wrong,source,expected)['passed']:raise ValueError('Incorrect fixture verdict accepted')
        results[label]={'transport_fixture_passed':True,'wrong_verdict_rejected':True,'models_evaluated':False}
    return results


def evaluate(base,work,source,binding,diagnosis):
    result={'experiment':'CODER-65','passed':False,'models_evaluated':False,'model_qualified':False,
        'worker_connected':False,'automatic_coding_enabled':False,'candidate_modified':False,'candidate_accepted':False,
        'prior_trial':binding,'diagnosis':diagnosis,'scope':'Offline saved-byte audit and protocol fixtures only; reviewer accuracy remains unqualified.'}
    try:
        unchanged(binding)
        result['controls']=offline_controls()
        result['protocol_qualified_offline']=True
        # Retain bounded public packet/schema derived from the verified candidate, with no hidden tests or historical review feedback.
        messages=protocol.messages(source)
        for i,message in enumerate(messages):
            path=work/('message-'+str(i)+'.txt');path.write_text(message['content'])
            file_bytes(work,path.name)
        (work/'review-schema.json').write_text(json.dumps(protocol.response_format(source),indent=2)+'\n')
        (work/'binding.json').write_text(json.dumps(binding,indent=2)+'\n')
        result['passed']=True
    except (Exception,KeyboardInterrupt) as error:result.update(passed=False,error=str(error)[:1000])
    finally:
        try:unchanged(binding);foundation.guard(base);verify_pins(Path(__file__).parent)
        except (Exception,KeyboardInterrupt) as error:result.update(passed=False,guard_error=str(error)[:1000])
        result['containers_created']=0
        result['files']={str(p.relative_to(work)):sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


def main():
    parser=argparse.ArgumentParser()
    for name in ('base','trial-receipt'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();os.umask(0o077);base=args.base.resolve(strict=True);foundation.guard(base)
    scripts=Path(__file__).parent;verify_pins(scripts)
    source,binding,diagnosis=audit_trial(base,args.trial_receipt)
    def stop(signum,frame):raise KeyboardInterrupt('Owner interrupted offline review audit')
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    with (base/'fbm-coder-19/worker.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        once=base/'coder-tools/coder-65-once'
        try:once.mkdir(mode=0o700)
        except FileExistsError:raise ValueError('CODER-65 already has an attempt; inspect it instead of relaunching') from None
        work=Path(tempfile.mkdtemp(prefix='review-audit.',dir=base/'coder-tools'))
        (once/'attempt.json').write_text(json.dumps({'experiment':'CODER-65','evidence':str(work),'models_evaluated':False},indent=2)+'\n')
        print('=== CODER-65: saved review provenance and offline citation protocol ===',flush=True)
        print('Evidence:',work,flush=True)
        result=evaluate(base,work,source,binding,diagnosis)
        print('Manifest:',work/'manifest.json',flush=True)
        print('No inference, source edits, worker enablement or production change. Both pauses remain required.',flush=True)
        if not result['passed']:raise SystemExit('CODER-65 FAILED: inspect offline evidence')
        print('=== CODER-65 PASS: offline protocol only; reviewer quality remains unqualified ===',flush=True)


if __name__=='__main__':main()
