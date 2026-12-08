"""Package-free GitHub host regression gate; never a Fedora/model qualification receipt."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

SCOPE='Host regression tests only; no Fedora Docker, model, editor-image or production qualification.'


def unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('Duplicate CI policy field')
        result[key]=value
    return result


def validate_policy(value):
    if not isinstance(value,dict) or set(value)!={'schema_version','required_tests','allowed_skips','node_version','python_minors'}:
        raise ValueError('CI policy shape differs')
    ids=value['required_tests'];skips=value['allowed_skips']
    if (type(value['schema_version']) is not int or value['schema_version']!=1
            or not isinstance(ids,list) or not ids
            or any(not isinstance(n,str) or not n.startswith('test_') or '\n' in n or len(n)>300 for n in ids)
            or len(set(ids))!=len(ids) or not isinstance(skips,dict) or not set(skips)<=set(ids)
            or any(not isinstance(r,str) or not r or len(r)>400 or '\n' in r for r in skips.values())
            or not isinstance(value['node_version'],str) or not re.fullmatch(r'v\d+\.\d+\.\d+',value['node_version'])
            or not isinstance(value['python_minors'],list) or not value['python_minors']
            or any(not isinstance(v,str) or not re.fullmatch(r'3\.\d+',v) for v in value['python_minors'])
            or len(set(value['python_minors']))!=len(value['python_minors'])):
        raise ValueError('CI policy values differ')
    return value


def read_policy(path):
    descriptor=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(descriptor,'rb') as source:
        info=os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size>1024**2:
            raise ValueError('CI policy must be bounded regular JSON')
        raw=source.read(1024**2+1)
    if len(raw)>1024**2:raise ValueError('Oversized CI policy')
    return validate_policy(json.loads(raw,object_pairs_hook=unique)),raw


def load_policy(path):
    return read_policy(path)[0]


def cases(suite):
    for item in suite:
        if isinstance(item,unittest.TestSuite):yield from cases(item)
        else:yield item


def source_digest(root):
    entries=[]
    for path in sorted(root.rglob('*')):
        if '__pycache__' in path.parts:continue
        if path.is_symlink():raise ValueError('Symlink in CI test/source scope')
        if path.is_file() and path.suffix in ('.py','.mjs','.json'):
            entries.append((str(path.relative_to(root)),hashlib.sha256(path.read_bytes()).hexdigest()))
    return hashlib.sha256(json.dumps(entries,separators=(',',':')).encode()).hexdigest()


def environment(repo):
    executable=shutil.which('node');version=None
    if executable:
        result=subprocess.run([executable,'--version'],capture_output=True,text=True,timeout=10)
        if result.returncode==0 and re.fullmatch(r'v\d+\.\d+\.\d+',result.stdout.strip()):version=result.stdout.strip()
    commit=subprocess.run(['git','-C',str(repo),'rev-parse','HEAD'],capture_output=True,text=True,timeout=10)
    revision=commit.stdout.strip() if commit.returncode==0 and re.fullmatch(r'[0-9a-f]{40}',commit.stdout.strip()) else None
    head=os.environ.get('CODER_CI_HEAD_SHA','')
    return {'python_version':platform.python_version(),'python_minor':f'{sys.version_info.major}.{sys.version_info.minor}',
        'node_version':version,'platform':sys.platform,'tested_revision':revision,
        'github_actions':os.environ.get('GITHUB_ACTIONS')=='true',
        'pull_request_head':head if re.fullmatch(r'[0-9a-f]{40}',head) else None}


def run_suite(suite,policy,metadata,*,stream=None,discovery_errors=(),snapshot=None):
    policy=validate_policy(policy);ids=[case.id() for case in cases(suite)]
    counts=Counter(ids);missing=sorted(set(policy['required_tests'])-set(ids))
    duplicates=sorted(n for n,c in counts.items() if c>1)
    report={'schema_version':1,'scope':SCOPE,'passed':False,'environment':metadata,
        'tests_discovered':len(ids),'baseline_tests_required':len(policy['required_tests']),
        'missing_required_tests':missing,'duplicate_test_ids':duplicates,'discovery_error_count':len(discovery_errors),
        'tests_run':0,'skipped':[],'failures':[],'errors':[],'expected_failures':[],'unexpected_successes':[],
        'unexpected_skips':[],'gate_errors':[],'test_ids':sorted(ids),
        'models_evaluated':False,'fedora_qualified':False,'production_changed':False}
    if missing:report['gate_errors'].append('required_tests_missing')
    if duplicates:report['gate_errors'].append('duplicate_test_ids')
    if discovery_errors:report['gate_errors'].append('test_discovery_failed')
    if metadata.get('node_version')!=policy['node_version']:report['gate_errors'].append('node_profile_mismatch')
    if metadata.get('python_minor') not in policy['python_minors']:report['gate_errors'].append('python_profile_mismatch')
    if metadata.get('platform')!='linux':report['gate_errors'].append('unsupported_host_platform')
    if metadata.get('github_actions') is True and not re.fullmatch(r'[0-9a-f]{40}',metadata.get('tested_revision') or ''):
        report['gate_errors'].append('ci_tested_revision_missing')
    before=snapshot() if snapshot else None
    report['source_digest_before']=before
    if not report['gate_errors']:
        result=unittest.TextTestRunner(stream=stream or sys.stderr,verbosity=2).run(suite)
        report.update(tests_run=result.testsRun,
            skipped=[{'test_id':t.id(),'reason':reason} for t,reason in result.skipped],
            failures=[t.id() for t,_ in result.failures],errors=[t.id() for t,_ in result.errors],
            expected_failures=[t.id() for t,_ in result.expectedFailures],
            unexpected_successes=[t.id() for t in result.unexpectedSuccesses])
        report['unexpected_skips']=[s for s in report['skipped'] if policy['allowed_skips'].get(s['test_id'])!=s['reason']]
        for field in ('failures','errors','expected_failures','unexpected_successes','unexpected_skips'):
            if report[field]:report['gate_errors'].append(field)
        if result.testsRun!=len(ids):report['gate_errors'].append('incomplete_test_run')
    after=snapshot() if snapshot else None
    report['source_digest_after']=after
    if before!=after:report['gate_errors'].append('test_or_source_changed_during_run')
    report['passed']=not report['gate_errors']
    return report


def write_receipt(path,report):
    path.parent.mkdir(parents=True,exist_ok=True)
    handle=tempfile.NamedTemporaryFile(mode='w',encoding='utf8',dir=path.parent,prefix=path.name+'.',delete=False)
    temporary=Path(handle.name)
    try:
        with handle:json.dump(report,handle,indent=2,sort_keys=True);handle.write('\n')
        os.replace(temporary,path)
    finally:
        if temporary.exists():temporary.unlink()


def main():
    parser=argparse.ArgumentParser(description=SCOPE)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--policy',type=Path,default=Path(__file__).with_name('ci-policy.json'))
    args=parser.parse_args();root=Path(__file__).resolve().parent
    report={'schema_version':1,'passed':False,'scope':SCOPE,'models_evaluated':False,'fedora_qualified':False,'production_changed':False}
    try:
        policy,raw=read_policy(args.policy)
        loader=unittest.TestLoader();suite=loader.discover(str(root),pattern='test_*.py')
        report=run_suite(suite,policy,environment(root.parents[1]),discovery_errors=loader.errors,
                         snapshot=lambda:source_digest(root))
        report['policy_sha256']=hashlib.sha256(raw).hexdigest()
    except Exception as error:
        report.update(passed=False,gate_error_type=type(error).__name__,gate_error='CI gate could not complete; no acceptance receipt')
    write_receipt(args.output,report)
    print(f"Coder host CI: passed={report['passed']} run={report.get('tests_run',0)} skipped={len(report.get('skipped',[]))}")
    summary=os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        with open(summary,'a') as out:
            out.write('### Coder host regression receipt\n\n')
            out.write(f"Passed: **{report['passed']}**. Tests: {report.get('tests_run',0)}; approved skips: {len(report.get('skipped',[]))}.\n\n")
            out.write(SCOPE+'\n')
    if not report['passed']:raise SystemExit(1)


if __name__=='__main__':main()
