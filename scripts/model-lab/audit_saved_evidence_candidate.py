"""CODER-92: fresh independent audit of exact saved model candidate; no inference or repair."""
import argparse
import difflib
import fcntl
import json
import os
from pathlib import Path
import signal
import tempfile
import qualify_evidence_episode as previous
from evidence_test_tool import EvidenceTestTool
from navigation_answer import decode_choice
from episode_diagnostics import Trace

old=previous.old;ROOT=Path(__file__).resolve().parent
PATH='coder-tools/native-evidence-episode.j0kq97uf/manifest.json'
SHA='0b2b945c6a569ea4cd08f0f7944920aaafd8a3584d5089e2e1a9dee378fefc06'
SOURCE_SHA='5106840c564a001fba4be0d82bfb65923ecf1082802b5b9b09046e430f852252'
PROFILE_SHA='fe8ed15a1ff852c72acd3bb032de1ff351bb0a48f3432859d7f09a0fdc13b6d8'


def bind_saved(base):
    raw=old.reuse.read_artifact(base,PATH)
    if old.sha(raw)!=SHA:raise ValueError('Exact failed reporting receipt differs')
    r=json.loads(raw);root=(base/PATH).parent;initial,evidence=previous.bind_evidence(base)
    required={'stage':'native-evidence-integration-90-91','passed':False,'integration_controls_passed':True,'episode_completed':False,
        'development_passed':False,'independent_acceptance_passed':False,'models_evaluated':True,'model_requests_started':5,
        'model_responses_with_usage':5,'submissions_started':1,'repairs_used':0,'owned_containers_cleaned':True,'error_type':'JSONDecodeError'}
    fingerprint=previous.snapshot();profile=old.sha(json.dumps({'files':fingerprint,'qualified_evidence':evidence},sort_keys=True).encode())
    if (any(type(r.get(k)) is not type(v) or r.get(k)!=v for k,v in required.items()) or r.get('cleanup_error_type') or r.get('guard_error_type')
            or r['source_sha256']!=fingerprint or r['evidence_binding']!=evidence or r['profile_sha256']!=PROFILE_SHA or profile!=PROFILE_SHA
            or r['controlled_execution_counts']!={'snapshots':2,'parses':2,'behavioral':1}
            or r['actual_model_execution_counts']!={'snapshots':2,'parses':2,'behavioral':1}
            or r['failure']!={'phase':'development_tests','turn':5,'submission':1,'code':'phase_failed'}):
        raise ValueError('Expected exact public-pass/final-report failure')
    def read(name):
        data=old.reuse.read_artifact(root,name)
        if old.sha(data)!=r['files'].get(name):raise ValueError('Saved source or runtime evidence changed')
        return data
    if len(r['submissions'])!=1 or len(r['development_reports'])!=1:raise ValueError('Expected exactly one accepted candidate')
    submission=r['submissions'][0];report=r['development_reports'][0];result=report['result'];sid=submission['snapshot_id']
    choice=json.loads(read('turn-3/response.json'))['choices'][0];calls=choice['message']['tool_calls']
    if choice['finish_reason']!='tool_calls' or len(calls)!=1 or calls[0]['function']['name']!='submit_candidate':raise ValueError('Expected native applied edit')
    args=json.loads(calls[0]['function']['arguments'],object_pairs_hook=old.prior.contracts.unique)
    if set(args)!={'parent_snapshot_id','source'} or args['parent_snapshot_id']!=submission['parent_snapshot_id']:
        raise ValueError('Candidate parent differs')
    source=args['source'];applied=read('actual-agent-revision-1/source/fresh-cache.mjs').decode()
    if (source!=applied or old.sha(source.encode())!=SOURCE_SHA or submission['source_sha256']!=SOURCE_SHA
            or r['final_source_sha256']!=SOURCE_SHA or r['final_snapshot_id']!=sid or report['submission']!=1
            or report['snapshot_id']!=sid or result['snapshot_id']!=sid or result['passed'] is not True
            or result['kind']!='behavioral' or result['failed_groups']!=[] or result['syntax']['source_sha256']!=SOURCE_SHA
            or result['syntax']['syntax_valid'] is not True):raise ValueError('Applied source/development result differs')
    history=json.loads(read('tool-history.json'));tests=[h for h in history if h['tool']=='run_acceptance']
    if len(tests)!=2 or tests[-1]['result']['result']!=result or tests[-1]['execution_performed'] is not True:
        raise ValueError('Missing actual fresh candidate test')
    host=json.loads(read('test-run-4/host-verification.json'))
    if not old.task.complete(host):raise ValueError('Historical development tests did not pass')
    final=json.loads(read('turn-5/response.json'))['choices'][0]
    if final['finish_reason']!='stop' or final['message'].get('tool_calls'):raise ValueError('Expected final non-native text')
    try:decode_choice(final)
    except json.JSONDecodeError:pass
    else:raise ValueError('Historical final JSON failure did not reproduce')
    expected_diff=''.join(difflib.unified_diff(initial.splitlines(True),source.splitlines(True),fromfile='a/'+old.task.NAME,tofile='b/'+old.task.NAME))
    if read('candidate.patch').decode()!=expected_diff:raise ValueError('Saved applied diff differs')
    return source,{'path':str(base/PATH),'sha256':SHA,'source_sha256':SOURCE_SHA,'profile_sha256':PROFILE_SHA,
        'historical_development_passed':True,'historical_episode_passed':False,'historical_final_reporting_accepted':False,
        'historical_private_candidate_checks_run':False,'source_model_generated':True}


def snapshot():return {**previous.snapshot(),'audit_saved_evidence_candidate.py':old.sha((ROOT/'audit_saved_evidence_candidate.py').read_bytes())}


class Benchmark(previous.Benchmark):
    def __init__(self,base,work):
        super().__init__(base,work);self.session.owner='coder-saved-candidate-92';self.session.label='bmc.owner=coder-saved-candidate-92'
        self.session.prefix='bmc-coder-saved-candidate-92-'+work.name.rsplit('.',1)[-1]


def evaluate(base,work):
    report={'stage':'offline-saved-candidate-audit-92','passed':False,'audit_completed':False,'candidate_checks_passed':False,
        'models_evaluated':False,'model_requests_started':0,'model_generations':0,'source_edited':False,'historical_attempt_changed':False,
        'candidate_qualified':False,'model_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
        'production_services_changed':False,'status':'blocked'}
    frozen=snapshot();trace=Trace(report);controller=None;tool=None
    try:
        with trace.phase('bind_evidence'):
            source,binding=bind_saved(base);report['historical_binding']=binding
            (work/'harness').mkdir();(work/'cache-worker.mjs').write_bytes((ROOT/'cache-worker.mjs').read_bytes())
            controller=Benchmark(base,work);original=controller.session.source_guard
            def guard():
                old.acquisition.guard(base,base/'models');original()
                if (snapshot()!=frozen or old.sha(controller.evidence_worker.read_bytes())!=frozen['syntax-evidence.mjs']
                        or old.sha(controller.runner.read_bytes())!=frozen['cache-worker.mjs']):raise ValueError('Audit code/runtime changed')
            controller.session.source_guard=guard;tool=EvidenceTestTool(controller,PROFILE_SHA)
        with trace.phase('development_tests'):
            report['controls']={}
            for label,text,expected in [('reference',old.task.REFERENCE,True),('identity-mutation',old.task.MUTATIONS['nul-key'],False)]:
                gate=controller.gate(label,{old.task.NAME:text});sid=tool.add(gate);public=tool.invoke({'snapshot_id':sid})
                private=controller.verify_final(label+'-independent',gate)
                if public['passed'] is not expected or old.final.complete(private) is not expected:raise ValueError('Audit reference/mutation control failed')
                if not expected and ('identity' not in public['failed_groups'] or next(g['passed'] for g in private['groups'] if g['name']=='identity_compositions')):
                    raise ValueError('Identity mutation missed intended checks')
                report['controls'][label]={'public':public,'independent':private}
            gate=controller.gate('saved-model-candidate',{old.task.NAME:source});sid=tool.add(gate)
            public=tool.invoke({'snapshot_id':sid});report['development_result']=public
            if public['kind']!='behavioral' or public['passed'] is not True:raise ValueError('Saved public pass did not reproduce')
        with trace.phase('independent_acceptance'):
            private=controller.verify_final('saved-independent',gate);independent_passed=old.final.complete(private)
            report['independent_result']=private;report['candidate_checks_passed']=public['passed'] and independent_passed
            report['host_execution_summary']={'snapshot_id':sid,'source_sha256':old.sha(source.encode()),'development_passed':public['passed'],
                'independent_passed':independent_passed,'origin':'host-derived from this offline audit; not model-reported or retroactive acceptance'}
            report['audit_completed']=True;report['status']='candidate_checks_passed_awaiting_review' if report['candidate_checks_passed'] else 'candidate_checks_failed'
    except BaseException as error:report['error_type']=type(error).__name__
    finally:
        if tool is not None:report['actual_execution_counts']={'snapshots':tool.executions,'parses':tool.parse_executions,'behavioral':tool.behavioral_executions}
        try:
            with trace.phase('cleanup'):
                if controller is not None:controller.close()
                report['owned_containers_cleaned']=True
        except BaseException as error:report['owned_containers_cleaned']=False;report['cleanup_error_type']=type(error).__name__
        try:
            with trace.phase('final_guards'):
                old.acquisition.guard(base,base/'models');bind_saved(base)
                if snapshot()!=frozen:raise ValueError('Final audit code changed')
                for gate in getattr(controller,'gates',[]):gate.current()
        except BaseException as error:report['guard_error_type']=type(error).__name__
        report['passed']=report['audit_completed'] and report.get('owned_containers_cleaned') is True and not any(k in report for k in ('error_type','cleanup_error_type','guard_error_type'))
        if not report['passed']:report['status']='blocked'
        report['source_sha256']=frozen;report['files']={str(p.relative_to(work)):old.sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
        print('Manifest:',work/'manifest.json',flush=True);print('Offline audit passed:',report['passed'],'| candidate checks passed:',report['candidate_checks_passed'],flush=True)
        print('CODER-91 remains failed; both pauses remain required. No inference, repair or promotion.',flush=True)
    return report


def main():
    os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);base=p.parse_args().base.absolute()
    old.acquisition.guard(base,base/'models');bind_saved(base)
    with os.fdopen(old.acquisition.private_open(base/'fbm-coder-19/worker.lock',os.O_RDWR|os.O_CREAT),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (base/'coder-tools/coder-92-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='saved-candidate-audit.',dir=base/'coder-tools'));marker.write(str(work)+'\n')
        print('=== CODER-92: exact saved candidate public/private audit; no model or source edit ===',flush=True)
        print('Evidence:',work,flush=True)
        if not evaluate(base,work)['passed']:raise SystemExit(1)


if __name__=='__main__':
    def stopped(*_):raise InterruptedError('Saved candidate audit interrupted')
    signal.signal(signal.SIGTERM,stopped);main()
