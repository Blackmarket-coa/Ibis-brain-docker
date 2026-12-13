"""CODER-102: replay exact failed mobile bundles and compile diagnostics without inference."""
import argparse
import difflib
import fcntl
import json
import os
from pathlib import Path
import re
import signal
import subprocess as sp
import tempfile
import qualify_mobile_model as previous
from mobile_bundle_episode import BundleTool,bundle_hash,file_hashes,read_bundle,PATHS,candidate
from reservation_verifier import Protocol
from episode_diagnostics import Trace

old=previous.old;task=previous.task;ROOT=Path(__file__).resolve().parent
PATH='coder-tools/mobile-model-trial.2qki786m/manifest.json'
SHA='440968b6372b33390476e4273d0f44b2a6ba342120ee4e06cab6e94f9511fd75'
PROFILE_SHA='badbba8c42eb501ea79da30c6aa2b82132d47d3970027d97ba2ce85b2b23f7c1'
SOURCE_HASHES=[{task.ENTRY:'b60013144744dd5d91803390f99c9a75377711ea192a313f1c45569346b6f327',task.HELPER:'777030f29de9c6deef6984e631efb313e156553a11144147d5ee07783bb1261b'},
 {task.ENTRY:'71035e38f76218e943e084a3b4e8640fbb486d58362314094ea7f29a7efcd6a8',task.HELPER:'57d01a7aa9b5c17c810ea44f0b0f7d70364a34d6c83452f037622942c92d0ee1'}]


def bind_saved(base):
    raw=old.reuse.read_artifact(base,PATH)
    if old.sha(raw)!=SHA:raise ValueError('Exact failed mobile receipt differs')
    r=json.loads(raw);root=(base/PATH).parent;binding=previous.bind_integration(base);files=previous.snapshot()
    profile=old.sha(json.dumps({'files':files,'qualified_bundle_integration':binding},sort_keys=True).encode())
    wanted={'stage':'native-mobile-bundle-model-trial-101','passed':False,'integration_controls_passed':True,'episode_completed':True,
        'first_submission_development_passed':False,'development_passed':False,'independent_acceptance_passed':False,
        'models_evaluated':True,'model_requests_started':6,'model_responses_with_usage':6,'submissions_started':2,'repairs_used':1,
        'owned_containers_cleaned':True,'status':'blocked','model_final_requested':False,'model_qualified':False,'candidate_qualified':False,
        'automatic_coding_enabled':False,'worker_connected':False,'production_services_changed':False,'repository_files_edited':False,'real_native_files_modified':False}
    if (any(type(r.get(k)) is not type(v) or r.get(k)!=v for k,v in wanted.items())
        or any(r.get(k) for k in ('failure','error_type','cleanup_error_type','guard_error_type'))
        or r['source_sha256']!=files or r['qualified_bundle_integration']!=binding or r['profile_sha256']!=profile or profile!=PROFILE_SHA
        or r['actual_model_execution_counts']!={'snapshots':3,'parses':0,'behavioral':3,'independent':0}
        or r['controlled_execution_counts']!={'snapshots':5,'parses':0,'behavioral':5,'independent':2}
        or len(r['submissions'])!=2 or len(r['development_reports'])!=2):raise ValueError('Failed trial lineage differs')
    def read(name):
        data=old.reuse.read_artifact(root,name)
        if old.sha(data)!=r['files'].get(name):raise ValueError('Saved mobile artifact changed')
        return data
    history=json.loads(read('tool-history.json'));tests=[h for h in history if h['tool']=='run_acceptance']
    if len(tests)!=3:raise ValueError('Expected baseline and two actual public tests')
    bundles=[]
    for index,turn in ((1,3),(2,5)):
        source=candidate({p:read(f'actual-agent-revision-{index}/source/'+p).decode() for p in PATHS})
        hashes=file_hashes(source);sub=r['submissions'][index-1];dev=r['development_reports'][index-1];result=dev['result']
        if (hashes!=SOURCE_HASHES[index-1] or sub['source_sha256']!=hashes or result['source_sha256']!=hashes
            or sub['bundle_sha256']!=bundle_hash(source) or result['bundle_sha256']!=bundle_hash(source)
            or sub['snapshot_id']!=dev['snapshot_id'] or dev['snapshot_id']!=result['snapshot_id'] or dev['submission']!=index
            or result['passed'] is not False or result['profile_sha256']!=profile
            or tests[index]['result']['result']!=result or tests[index]['execution_performed'] is not True):raise ValueError('Applied bundle/public history differs')
        response=json.loads(read(f'turn-{turn}/response.json'));calls=response['choices'][0]['message']['tool_calls']
        if response['choices'][0]['finish_reason']!='tool_calls' or len(calls)!=1 or calls[0]['function']['name']!='submit_candidate':raise ValueError('Expected actual native submission')
        args=json.loads(calls[0]['function']['arguments'],object_pairs_hook=old.prior.contracts.unique)
        if args!={'parent_snapshot_id':sub['parent_snapshot_id'],'files':source}:raise ValueError('Native and applied sources differ')
        host=json.loads(read(f'bundle-test-{index+6}/host-verification.json'))
        if index==1:
            if task.complete(host) is not False or sorted(g['name'] for g in host['groups'] if not g['passed'])!=result['failed_groups'] or result['kind']!='behavioral' or result['failed_groups']!=['cli_validation','wiring']:raise ValueError('First failure differs')
        elif (host.get('passed') is not False or not isinstance(host.get('runtime_error_type'),str)
              or result['kind']!='runtime_failure' or result['failure_code']!='candidate_runtime_failed'):raise ValueError('Second runtime failure differs')
        bundles.append(source)
    for turn in range(1,7):
        packet=json.loads(read(f'turn-{turn}/request.json'));response=json.loads(read(f'turn-{turn}/response.json'))
        usage=previous.verify_usage(response,packet['max_tokens'])
        if json.loads(read(f'turn-{turn}/verified-usage.json'))!=usage or response['choices'][0]['finish_reason']!='tool_calls':raise ValueError('Actual model usage differs')
    terminal=json.loads(read('host-terminal.json'))
    if (terminal!=r['terminal_receipt'] or terminal['snapshot_id']!=r['final_snapshot_id'] or terminal['source_sha256']!=SOURCE_HASHES[1]
        or terminal['bundle_sha256']!=bundle_hash(bundles[1]) or r['final_source_sha256']!=SOURCE_HASHES[1] or r['final_bundle_sha256']!=bundle_hash(bundles[1])
        or terminal['origin']!='host-derived-bundle-terminal-v1' or terminal['profile_sha256']!=profile or terminal['submissions']!=2 or terminal['runtime_failure'] is not True
        or terminal['development_passed'] is not False or terminal['acceptance_finalized'] is not False
        or terminal['independent_passed'] is not None or terminal['status']!='blocked'):raise ValueError('Rejected final terminal differs')
    expected=''.join(''.join(difflib.unified_diff(task.baseline()[p].splitlines(True),bundles[1][p].splitlines(True),fromfile='/dev/null' if p==task.HELPER else 'a/'+p,tofile='b/'+p)) for p in PATHS)
    if read('candidate.patch').decode()!=expected:raise ValueError('Saved patch differs')
    return bundles,{'path':str(base/PATH),'sha256':SHA,'profile_sha256':profile,'source_sha256':SOURCE_HASHES,
        'historical_passed':False,'historical_private_executions':0,'historical_attempt_preserved':True}


def syntax_reply(raw,files):
    if not isinstance(raw,dict) or set(raw)!={'files','scope'} or raw['scope']!='parse-only-no-link-or-evaluation' or set(raw['files'])!=set(PATHS):raise ValueError('Invalid syntax envelope')
    out={}
    for p in PATHS:
        d=raw['files'][p]
        if (not isinstance(d,dict) or set(d)!={'syntax_valid','category','identifier'} or type(d['syntax_valid']) is not bool
            or d['category'] not in ('none','duplicate_export','syntax_error') or d['syntax_valid']!=(d['category']=='none')
            or (d['category']=='duplicate_export' and (not isinstance(d['identifier'],str) or not re.fullmatch('[A-Za-z_$][A-Za-z0-9_$]{0,79}',d['identifier'])))
            or (d['category']!='duplicate_export' and d['identifier'] is not None)):raise ValueError('Invalid compiler diagnostic')
        out[p]={**d,'source_sha256':file_hashes(files)[p]}
    return {'files':out,'scope':raw['scope'],'bundle_sha256':bundle_hash(files)}


def snapshot():return {**previous.snapshot(),**{n:old.sha((ROOT/n).read_bytes()) for n in ('audit_mobile_failure.py','mobile-syntax-worker.mjs')}}

class Benchmark(previous.Benchmark):
    def __init__(self,base,work):
        super().__init__(base,work);self.syntax_worker=work/'mobile-syntax-worker.mjs';self.syntax_worker.write_bytes((ROOT/'mobile-syntax-worker.mjs').read_bytes());self.syntax_runs=0;self.modules_parsed=0
        self.session.owner='coder-mobile-audit-102';self.session.label='bmc.owner=coder-mobile-audit-102';self.session.prefix='bmc-coder-mobile-audit-102-'+work.name.rsplit('.',1)[-1]
    def syntax(self,label,gate):
        gate.current();gate.verify_copy();self.session.guard();files=read_bundle(gate);directory=self.work/label;directory.mkdir();self.syntax_runs+=1
        identifier=self.session.create(label,old.isolation.NODE,['-i','--entrypoint=node','--mount',f'type=bind,src={gate.cache},dst=/candidate,readonly',
            '--mount',f'type=bind,src={self.syntax_worker},dst=/runner.mjs,readonly'],
            ['--max-old-space-size=128','--experimental-vm-modules','/runner.mjs','/candidate'],memory=256*1024**2,cpus=1,
            mounts={'/candidate':(str(gate.cache),False),'/runner.mjs':(str(self.syntax_worker),False)})
        process=None
        try:
            with (directory/'runtime.log').open('wb') as err:
                process=sp.Popen(['docker','start','--attach','--interactive',identifier],stdin=sp.PIPE,stdout=sp.PIPE,stderr=err,bufsize=0)
                result=syntax_reply(Protocol(process,self.session.guard).call('syntax'),files)
                process.stdin.close();self.session.wait(process,15)
            state=json.loads(old.isolation.docker('inspect',identifier))[0]['State']
            if state['Running'] or state.get('OOMKilled') or state['ExitCode']!=0:raise ValueError('Compiler runtime failed')
            self.modules_parsed+=2
        finally:
            old.isolation.docker('stop','-t','2',identifier)
            if process is not None and process.poll() is None:process.kill();process.wait(timeout=5)
        gate.current();gate.verify_copy();self.session.guard();(directory/'syntax.json').write_text(json.dumps(result,indent=2)+'\n');return result


def evaluate(base,work):
    r={'stage':'offline-mobile-failure-audit-102','passed':False,'audit_completed':False,'diagnostic_verified':False,
       'models_evaluated':False,'model_requests_started':0,'model_generations':0,'candidate_qualified':False,'model_qualified':False,
       'automatic_coding_enabled':False,'worker_connected':False,'production_services_changed':False,'source_edited':False,
       'historical_attempt_changed':False,'private_tests_run':False,'status':'blocked'}
    frozen=snapshot();controller=None;tool=None;trace=Trace(r)
    try:
        with trace.phase('bind_evidence'):
            bundles,binding=bind_saved(base);r['historical_binding']=binding;controller=Benchmark(base,work)
            controller.runner.write_bytes((ROOT/'mobile-policy-worker.mjs').read_bytes());original=controller.session.source_guard
            def guard():
                old.acquisition.guard(base,base/'models');original()
                if snapshot()!=frozen or old.sha(controller.runner.read_bytes())!=frozen['mobile-policy-worker.mjs'] or old.sha(controller.syntax_worker.read_bytes())!=frozen['mobile-syntax-worker.mjs']:raise ValueError('Audit runtime changed')
            controller.session.source_guard=guard
            profile=old.sha(json.dumps({'files':frozen,'historical_binding':binding},sort_keys=True).encode());r['profile_sha256']=profile;tool=BundleTool(controller,profile)
        with trace.phase('development_tests'):
            ref=task.reference();duplicate={**ref,task.HELPER:ref[task.HELPER]+'\nexport { parseVersion, parseBuild, parseArgs };\n'}
            cases=[('reference',ref),('duplicate-export',duplicate),('unwired',task.mutations()['unwired']),('unknown-flag',task.mutations()['unknown-flag']),('saved-1',bundles[0]),('saved-2',bundles[1])]
            results={}
            for label,files in cases:
                gate=controller.gate(label,files);sid=tool.add(gate);syntax=controller.syntax('parse-'+label,gate);public=tool.invoke({'snapshot_id':sid})
                valid=all(d['syntax_valid'] for d in syntax['files'].values())
                if label=='reference' and (not valid or not public['passed']):raise ValueError('Reference failed')
                if label in ('duplicate-export','saved-2') and (syntax['files'][task.HELPER]['category']!='duplicate_export' or public['kind']!='runtime_failure' or public['passed']):raise ValueError('Duplicate export did not discriminate')
                if label in ('unwired','unknown-flag','saved-1'):
                    expected={'unwired':['wiring'],'unknown-flag':['cli_validation'],'saved-1':['cli_validation','wiring']}[label]
                    if not valid or public['kind']!='behavioral' or public['passed'] or any(g not in public['failed_groups'] for g in expected):raise ValueError('Behavioral failure did not reproduce')
                results[label]={'syntax':syntax,'public':public}
            r['results']=results;r['audit_completed']=True;r['diagnostic_verified']=True;r['status']='offline_diagnosis_only'
    except BaseException as error:r['error_type']=type(error).__name__
    finally:
        if controller is not None:r['actual_execution_counts']={'syntax_runs':getattr(controller,'syntax_runs',0),'modules_parsed':getattr(controller,'modules_parsed',0),'public':controller.counts['public'],'independent':controller.counts['independent']}
        try:
            with trace.phase('cleanup'):
                if controller is not None:controller.close()
                r['owned_containers_cleaned']=True
        except BaseException as error:r['owned_containers_cleaned']=False;r['cleanup_error_type']=type(error).__name__
        try:
            with trace.phase('final_guards'):
                old.acquisition.guard(base,base/'models');bind_saved(base)
                if snapshot()!=frozen:raise ValueError('Audit source changed')
                for gate in getattr(controller,'gates',[]):gate.current()
        except BaseException as error:r['guard_error_type']=type(error).__name__
        r['passed']=r['audit_completed'] and r['diagnostic_verified'] and r['owned_containers_cleaned'] and not any(k in r for k in ('error_type','cleanup_error_type','guard_error_type'))
        if not r['passed']:r['status']='blocked'
        r['source_sha256']=frozen;r['files']={str(p.relative_to(work)):old.sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()}
        (work/'manifest.json').write_text(json.dumps(r,indent=2)+'\n');print('Manifest:',work/'manifest.json',flush=True)
        print('Offline audit passed:',r['passed'],'| candidates remain rejected; both pauses remain required.',flush=True)
    return r


def main():
    os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);base=p.parse_args().base.absolute()
    old.acquisition.guard(base,base/'models');bind_saved(base)
    with os.fdopen(old.acquisition.private_open(base/'fbm-coder-19/worker.lock',os.O_RDWR|os.O_CREAT),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (base/'coder-tools/coder-102-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='mobile-failure-audit.',dir=base/'coder-tools'));marker.write(str(work)+'\n')
        print('=== CODER-102: exact saved mobile bundles; no model or source repair ===',flush=True);print('Evidence:',work,flush=True)
        if not evaluate(base,work)['passed']:raise SystemExit(1)

if __name__=='__main__':
    def stopped(*_):raise InterruptedError('Mobile audit interrupted')
    signal.signal(signal.SIGTERM,stopped);main()
