"""CODER-105: exact failed continuation replay and disclosed guard/flag counterfactuals."""
import argparse
import difflib
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import tempfile
import qualify_mobile_continuation as previous
from mobile_bundle_episode import BundleTool,bundle_hash,file_hashes,read_bundle,PATHS,candidate
from reservation_verifier import Protocol
from episode_diagnostics import Trace

old=previous.old;task=previous.task;ROOT=Path(__file__).resolve().parent
PATH='coder-tools/mobile-compiler-continuation.h6ng28oi/manifest.json'
SHA='5b77e9a56396958094bf2410417fb6c630eee5672d4e78a5966ed85265f3adfc'
PROFILE_SHA='3c4bfc68d8dff2d35319d99a76325b54efde4dea2f85d44e2152e8dacb084d8a'
SOURCE_HASHES=[{task.ENTRY:'71035e38f76218e943e084a3b4e8640fbb486d58362314094ea7f29a7efcd6a8',task.HELPER:'0dda806dbe4821619e920b833f93c8ded70e48966bfdf0ab3e878491a382c0ae'},
 {task.ENTRY:'91a8729931f27d7de1091dc71bf6c993cb6ae55e11f15d81400641c4ac26de4b',task.HELPER:'6a6d31c6567b9788b5c8ddba040999f88094035dc7c50391c25f9f7309696763'}]
BAD_GUARD='if (import.meta.url === `file://${fileURLToPath(import.meta.url)}`) {'
GOOD_GUARD='if (process.argv[1] === fileURLToPath(import.meta.url)) {'
FLAG_ANCHOR='  const flagIndex = argv.indexOf("--allow-same-build")'
FLAG_CHECK='  if (argv.some(item => item.startsWith("--") && item !== "--allow-same-build")) {\n    throw new Error("unknown flag")\n  }\n\n'
FAILURES=['build_bounds','cli_validation','rewrite_preservation','version_types','wiring']


def bind_saved(base):
    raw=old.reuse.read_artifact(base,PATH)
    if old.sha(raw)!=SHA:raise ValueError('Exact failed continuation receipt differs')
    r=json.loads(raw);root=(base/PATH).parent;initial,binding=previous.bind_compiler(base);files=previous.snapshot()
    profile=old.sha(json.dumps({'files':files,'qualified_compiler':binding},sort_keys=True).encode())
    wanted={'stage':'compiler-assisted-mobile-continuation-104','passed':False,'integration_controls_passed':True,'episode_completed':True,
        'first_submission_development_passed':False,'development_passed':False,'independent_acceptance_passed':False,'models_evaluated':True,
        'model_requests_started':6,'model_responses_with_usage':6,'submissions_started':2,'repairs_used':1,'owned_containers_cleaned':True,'status':'blocked',
        'model_final_requested':False,'model_qualified':False,'candidate_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,
        'production_services_changed':False,'repository_files_edited':False,'real_native_files_modified':False,'historical_attempt_changed':False,
        'known_assisted_continuation':True,'fresh_task_in_recorded_lab':False,'original_first_attempt_passed':False,'original_trial_passed':False,'unseen_task_qualified':False}
    if (any(type(r.get(k)) is not type(v) or r.get(k)!=v for k,v in wanted.items()) or any(r.get(k) for k in ('failure','error_type','cleanup_error_type','guard_error_type'))
        or r['source_sha256']!=files or r['qualified_compiler_binding']!=binding or r['profile_sha256']!=profile or profile!=PROFILE_SHA
        or r['initial_source_sha256']!=file_hashes(initial) or r['initial_bundle_sha256']!=bundle_hash(initial)
        or r['actual_model_execution_counts']!={'snapshots':3,'parses':3,'behavioral':2,'independent':0,'modules_parsed':6}
        or r['controlled_execution_counts']!={'snapshots':5,'parses':5,'behavioral':3,'independent':2,'modules_parsed':10}
        or r['stop_reason']!='Two-submission assisted development budget ended' or len(r['submissions'])!=2 or len(r['development_reports'])!=2):raise ValueError('Failed assisted continuation lineage differs')
    def read(name):
        data=old.reuse.read_artifact(root,name)
        if old.sha(data)!=r['files'].get(name):raise ValueError('Saved continuation artifact changed')
        return data
    history=json.loads(read('tool-history.json'));tests=[h for h in history if h['tool']=='run_acceptance']
    if len(tests)!=3:raise ValueError('Expected initial and two submitted public results')
    bundles=[]
    for index,turn in ((1,3),(2,5)):
        source=candidate({p:read(f'actual-agent-revision-{index}/source/'+p).decode() for p in PATHS});sub=r['submissions'][index-1];dev=r['development_reports'][index-1];result=dev['result']
        if (file_hashes(source)!=SOURCE_HASHES[index-1] or sub['source_sha256']!=file_hashes(source) or result['source_sha256']!=file_hashes(source)
            or result['bundle_sha256']!=bundle_hash(source) or sub['bundle_sha256']!=bundle_hash(source)
            or sub['snapshot_id']!=dev['snapshot_id'] or dev['snapshot_id']!=result['snapshot_id'] or dev['submission']!=index
            or result['profile_sha256']!=profile or result['passed'] is not False or result['kind']!='behavioral'
            or result['failed_groups']!=(['cli_validation','wiring'] if index==1 else FAILURES)
            or tests[index]['result']['result']!=result or tests[index]['execution_performed'] is not True):raise ValueError('Submitted source/public history differs')
        syntax=json.loads(read(f'compiler-{index+6}/syntax.json'))
        if previous.verified_syntax(syntax,source)!=result['syntax'] or not all(d['syntax_valid'] for d in syntax['files'].values()):raise ValueError('Historical compiled result differs')
        host=json.loads(read(f'bundle-test-{index+6}/host-verification.json'))
        if task.complete(host) is not False or sorted(g['name'] for g in host['groups'] if not g['passed'])!=result['failed_groups']:raise ValueError('Raw historical public report differs')
        choice=json.loads(read(f'turn-{turn}/response.json'))['choices'][0];calls=choice['message']['tool_calls']
        if choice['finish_reason']!='tool_calls' or len(calls)!=1 or calls[0]['function']['name']!='submit_candidate':raise ValueError('Expected actual native submission')
        args=json.loads(calls[0]['function']['arguments'],object_pairs_hook=old.prior.contracts.unique)
        if args!={'parent_snapshot_id':sub['parent_snapshot_id'],'files':source}:raise ValueError('Native/applied source differs')
        bundles.append(source)
    for turn in range(1,7):
        packet=json.loads(read(f'turn-{turn}/request.json'));response=json.loads(read(f'turn-{turn}/response.json'))
        if previous.transport.verify_usage(response,packet['max_tokens'])!=json.loads(read(f'turn-{turn}/verified-usage.json')) or response['choices'][0]['finish_reason']!='tool_calls':raise ValueError('Model usage evidence differs')
    terminal=json.loads(read('host-terminal.json'))
    if (terminal!=r['terminal_receipt'] or terminal['source_sha256']!=SOURCE_HASHES[1] or terminal['bundle_sha256']!=bundle_hash(bundles[1])
        or terminal['snapshot_id']!=r['final_snapshot_id'] or terminal['runtime_failure'] is not False or terminal['development_passed'] is not False
        or terminal['acceptance_finalized'] is not False or terminal['independent_passed'] is not None or terminal['status']!='blocked'
        or r['final_source_sha256']!=SOURCE_HASHES[1] or r['final_bundle_sha256']!=bundle_hash(bundles[1])):raise ValueError('Rejected terminal differs')
    for name,before in (('candidate.patch',task.baseline()),('continuation.patch',initial)):
        expected=''.join(''.join(difflib.unified_diff(before[p].splitlines(True),bundles[1][p].splitlines(True),fromfile='/dev/null' if name=='candidate.patch' and p==task.HELPER else 'a/'+p,tofile='b/'+p)) for p in PATHS)
        if read(name).decode()!=expected:raise ValueError('Recorded diff differs')
    return bundles,{'path':str(base/PATH),'sha256':SHA,'profile_sha256':profile,'source_sha256':SOURCE_HASHES,'historical_passed':False,'historical_private_executions':0,'historical_attempt_preserved':True}


def diagnostic_derivatives(source):
    if source[task.ENTRY].count(BAD_GUARD)!=1 or source[task.HELPER].count(FLAG_ANCHOR)!=1:raise ValueError('Diagnostic transformation anchor missing or ambiguous')
    guarded={**source,task.ENTRY:source[task.ENTRY].replace(BAD_GUARD,GOOD_GUARD,1)}
    flagged={**source,task.HELPER:source[task.HELPER].replace(FLAG_ANCHOR,FLAG_CHECK+FLAG_ANCHOR,1)}
    return {'guard-only':candidate(guarded),'flag-only':candidate(flagged),'both':candidate({task.ENTRY:guarded[task.ENTRY],task.HELPER:flagged[task.HELPER]})}


def probe_requests():return [('import-wire',{'action':'wire'}),('valid-build',{'action':'value','method':'parseBuild','value':7}),('unknown-args',{'action':'args','value':['1.2.3','6','--unknown']}),('unknown-cli',{'action':'cli','args':['1.2.3','6','--unknown']})]


def observation(label,raw):
    if (not isinstance(raw,dict) or type(raw.get('returned')) is not bool or type(raw.get('status')) is not int
        or not isinstance(raw.get('files'),dict) or set(raw['files'])!={task.GRADLE,task.PBX}
        or any(not isinstance(raw.get(k),list) or any(p not in (task.GRADLE,task.PBX) for p in raw[k]) or len(raw[k])>4 for k in ('reads','writes'))):raise ValueError('Incomplete fixed observation')
    value=raw.get('value')
    if value is not None:
        if label=='import-wire':valid=isinstance(value,dict) and set(value)=={'version','build','args'} and all(type(v) is bool for v in value.values())
        elif label=='valid-build':valid=type(value) is int
        elif label=='unknown-args':valid=isinstance(value,dict) and set(value)=={'version','build','allowSame'} and isinstance(value['version'],str) and len(value['version'])<=32 and type(value['build']) is int and type(value['allowSame']) is bool
        else:valid=False
        if not valid:raise ValueError('Unexpected fixed observation value')
    return {'returned':raw['returned'],'status':raw['status'],'value':value,'project_reads':len(raw['reads']),'project_writes':len(raw['writes'])}


def verified_observations(report,files):
    if (not isinstance(report,dict) or set(report)!={'source_sha256','bundle_sha256','scope','observations'}
        or report['source_sha256']!=file_hashes(files) or report['bundle_sha256']!=bundle_hash(files)
        or report['scope']!='fixed-public-in-memory-observations' or set(report['observations'])!={key for key,_ in probe_requests()}):raise ValueError('Observation authority differs')
    for key,summary in report['observations'].items():
        if (not isinstance(summary,dict) or set(summary)!={'returned','status','value','project_reads','project_writes'}
            or type(summary['returned']) is not bool or type(summary['status']) is not int
            or any(type(summary[k]) is not int or not 0<=summary[k]<=4 for k in ('project_reads','project_writes'))):raise ValueError('Malformed observation summary')
    return report


def snapshot():return {**previous.snapshot(),'audit_mobile_entry.py':old.sha((ROOT/'audit_mobile_entry.py').read_bytes())}

class Benchmark(previous.Benchmark):
    def __init__(self,base,work):
        super().__init__(base,work);self.observation_runs=0;self.observation_calls=0;self.session.owner='coder-mobile-entry-105';self.session.label='bmc.owner=coder-mobile-entry-105';self.session.prefix='bmc-coder-mobile-entry-105-'+work.name.rsplit('.',1)[-1]
    def observe(self,label,gate):
        gate.current();gate.verify_copy();self.session.guard();files=read_bundle(gate);directory=self.work/label;directory.mkdir();self.observation_runs+=1
        identifier=self.session.create(label,old.isolation.NODE,['-i','--entrypoint=node','--mount',f'type=bind,src={gate.cache},dst=/candidate,readonly','--mount',f'type=bind,src={self.runner},dst=/runner.mjs,readonly'],
            ['--max-old-space-size=128','--experimental-vm-modules','/runner.mjs','/candidate'],memory=256*1024**2,cpus=1,mounts={'/candidate':(str(gate.cache),False),'/runner.mjs':(str(self.runner),False)})
        process=None
        try:
            with (directory/'runtime.log').open('wb') as err:
                process=sp.Popen(['docker','start','--attach','--interactive',identifier],stdin=sp.PIPE,stdout=sp.PIPE,stderr=err,bufsize=0);protocol=Protocol(process,self.session.guard);out={}
                for key,params in probe_requests():
                    self.observation_calls+=1;out[key]=observation(key,protocol.call('run',**params))
                process.stdin.close();self.session.wait(process,15)
            state=json.loads(old.isolation.docker('inspect',identifier))[0]['State']
            if state['Running'] or state.get('OOMKilled') or state['ExitCode']!=0:raise ValueError('Observation runtime failed')
        finally:
            old.isolation.docker('stop','-t','2',identifier)
            if process is not None and process.poll() is None:process.kill();process.wait(timeout=5)
        gate.current();gate.verify_copy();self.session.guard();result={'source_sha256':file_hashes(files),'bundle_sha256':bundle_hash(files),'scope':'fixed-public-in-memory-observations','observations':out}
        (directory/'observations.json').write_text(json.dumps(result,indent=2)+'\n');return result


def check_causality(results):
    original=results['saved-2']['observations']['observations'];guarded=results['guard-only']['observations']['observations'];both=results['both']['observations']['observations']
    if original['import-wire']!={'returned':True,'status':2,'value':None,'project_reads':0,'project_writes':0} or original['valid-build']['value'] is not None:raise ValueError('Import-time CLI exit did not reproduce')
    for observations in (guarded,both):
        if observations['import-wire']!={'returned':True,'status':0,'value':{'version':True,'build':True,'args':True},'project_reads':0,'project_writes':0} or observations['valid-build']['value']!=7 or observations['valid-build']['status']!=0:raise ValueError('Guard counterfactual did not restore pure exports')
    for observations in (original,guarded):
        if observations['unknown-cli']['status']!=0 or observations['unknown-cli']['project_writes']!=2:raise ValueError('Unknown flag acceptance did not reproduce')
    if guarded['unknown-args']['returned'] is not True or both['unknown-args']['returned'] is not False or both['unknown-cli']['status']!=1 or both['unknown-cli']['project_reads']!=0 or both['unknown-cli']['project_writes']!=0:raise ValueError('Flag counterfactual did not reject before IO')


def evaluate(base,work):
    r={'stage':'offline-mobile-entry-audit-105','passed':False,'audit_completed':False,'causal_diagnosis_verified':False,'models_evaluated':False,'model_requests_started':0,'model_generations':0,
        'candidate_qualified':False,'model_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,'production_services_changed':False,'original_source_edited':False,
        'historical_attempt_changed':False,'diagnostic_derivatives_created':False,'derivatives_are_model_repairs':False,'private_tests_run':False,'status':'blocked'}
    frozen=snapshot();controller=None;tool=None;trace=Trace(r)
    try:
        with trace.phase('bind_evidence'):
            bundles,binding=bind_saved(base);r['historical_binding']=binding;controller=Benchmark(base,work);controller.runner.write_bytes((ROOT/'mobile-policy-worker.mjs').read_bytes());original=controller.session.source_guard
            def guard():
                old.acquisition.guard(base,base/'models');original()
                if snapshot()!=frozen or old.sha(controller.runner.read_bytes())!=frozen['mobile-policy-worker.mjs'] or old.sha(controller.syntax_worker.read_bytes())!=frozen['mobile-syntax-worker.mjs']:raise ValueError('Entry audit runtime/source changed')
            controller.session.source_guard=guard;r['profile_sha256']=old.sha(json.dumps({'files':frozen,'historical_binding':binding},sort_keys=True).encode());tool=BundleTool(controller,r['profile_sha256'])
        with trace.phase('development_tests'):
            derivatives=diagnostic_derivatives(bundles[1]);r['diagnostic_derivatives_created']=True;cases=[('reference',task.reference()),('saved-1',bundles[0]),('saved-2',bundles[1]),*derivatives.items()];results={}
            expected={'reference':[],'saved-1':['cli_validation','wiring'],'saved-2':FAILURES,'guard-only':['cli_validation'],'flag-only':FAILURES,'both':[]}
            for label,source in cases:
                gate=controller.gate(label,source);sid=tool.add(gate);syntax=controller.syntax('parse-'+label,gate)
                if not all(d['syntax_valid'] for d in syntax['files'].values()):raise ValueError('Audit bundle unexpectedly failed compilation')
                public=tool.invoke({'snapshot_id':sid})
                if public['kind']!='behavioral' or public['failed_groups']!=expected[label] or public['passed'] is not (not expected[label]):raise ValueError('Counterfactual public result did not discriminate')
                result={'source_origin':'human diagnostic counterfactual, not model repair' if label in derivatives else 'trusted reference' if label=='reference' else 'exact saved model source','source_sha256':file_hashes(source),'syntax':syntax,'public':public}
                if label in ('saved-2','guard-only','both'):result['observations']=verified_observations(controller.observe('observe-'+label,gate),source)
                results[label]=result
            check_causality(results);r['results']=results;r['audit_completed']=True;r['causal_diagnosis_verified']=True;r['status']='offline_causal_diagnosis_only'
    except BaseException as error:r['error_type']=type(error).__name__
    finally:
        if controller is not None:r['actual_execution_counts']={'syntax_runs':controller.syntax_runs,'modules_parsed':controller.modules_parsed,'public':controller.counts['public'],'independent':controller.counts['independent'],'observation_runs':controller.observation_runs,'observation_calls':controller.observation_calls}
        try:
            with trace.phase('cleanup'):
                if controller is not None:controller.close()
                r['owned_containers_cleaned']=True
        except BaseException as error:r['owned_containers_cleaned']=False;r['cleanup_error_type']=type(error).__name__
        try:
            with trace.phase('final_guards'):
                old.acquisition.guard(base,base/'models');bind_saved(base)
                if snapshot()!=frozen:raise ValueError('Entry audit profile changed')
                for gate in getattr(controller,'gates',[]):gate.current()
        except BaseException as error:r['guard_error_type']=type(error).__name__
        r['passed']=r['audit_completed'] and r['causal_diagnosis_verified'] and r['owned_containers_cleaned'] and not any(k in r for k in ('error_type','cleanup_error_type','guard_error_type'))
        if not r['passed']:r['status']='blocked'
        r['source_sha256']=frozen;r['files']={str(p.relative_to(work)):old.sha(p.read_bytes()) for p in work.rglob('*') if p.is_file() and not p.is_symlink()};(work/'manifest.json').write_text(json.dumps(r,indent=2)+'\n')
        print('Manifest:',work/'manifest.json',flush=True);print('Entry/flag causal audit passed:',r['passed'],'| original candidates rejected; no model; both pauses remain required.',flush=True)
    return r


def main():
    os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);base=p.parse_args().base.absolute();old.acquisition.guard(base,base/'models');bind_saved(base)
    with os.fdopen(old.acquisition.private_open(base/'fbm-coder-19/worker.lock',os.O_RDWR|os.O_CREAT),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (base/'coder-tools/coder-105-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='mobile-entry-audit.',dir=base/'coder-tools'));marker.write(str(work)+'\n')
        print('=== CODER-105: exact replay and disclosed guard/flag diagnostic derivatives; no model ===',flush=True);print('Evidence:',work,flush=True)
        if not evaluate(base,work)['passed']:raise SystemExit(1)

if __name__=='__main__':
    def stopped(*_):raise InterruptedError('Entry audit interrupted')
    signal.signal(signal.SIGTERM,stopped);main()
