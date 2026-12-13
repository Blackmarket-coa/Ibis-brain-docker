"""Pinned real-repository shell task; all Docker commands are mocked inside isolation."""
import hashlib
from pathlib import Path
import subprocess as sp

REPOSITORY='Blackmarket-coa/Ibis-brain-docker'
REVISION='14406d0ed9af7d6172e5ca335a77b02e3b3f905e'
TARGET='scripts/update_all.sh'
BLOB='72050a6a9184d9aff9d05cedda0d3acf4a5f277e'
SOURCE_SHA='0108ef28dc491939f94afb14ad3a32f7c9565ba9cceb61dbbd7fe15f4a55164e'
ROOT=Path(__file__).resolve().parents[2]
CONTRACT='''Repair only scripts/update_all.sh from the pinned Ibis repository snapshot.
Keep it a Bash script with #!/bin/bash and Unix LF line endings. Accept no arguments: when any
argument is supplied, exit 64 before running Docker. For no arguments, run from the repository
root determined by the script's own location, independently of the caller's current directory.
Repository paths may contain spaces or shell metacharacters. Preserve exactly these commands
and their argument order: docker compose build --parallel, then docker compose up -d.
Run up exactly once only if build succeeds. If build fails, never run up and return the build's
exact exit status. If up fails, return its exact exit status. Success returns zero. Do not mask
failures, add pulls/retries/extra Docker commands, or change repository files when the script runs.
The model may change only this file's complete text, at most 4000 UTF-8 bytes. No package install,
network, daemon access, credentials, tests, other source files, production changes or extra tools.
Qualification runs only with a fake Docker executable in a disposable network-isolated runtime;
no real Compose project or daemon socket is available. A passing patch still needs human review.
'''
ARG_CHECK='''if (( $# != 0 )); then
  printf 'Usage: %s\\n' "$0" >&2
  exit 64
fi
'''
REFERENCE='''#!/bin/bash
set -euo pipefail
'''+ARG_CHECK+'''script_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
cd -- "$script_dir/.."
docker compose build --parallel
docker compose up -d
'''
MUTATIONS={
 'continue-after-build':REFERENCE.replace('set -euo pipefail','set -uo pipefail'),
 'caller-cwd':REFERENCE.replace('cd -- "$script_dir/.."\n',''),
 'mask-up-failure':REFERENCE.replace('docker compose up -d\n','docker compose up -d || true\n'),
 'unquoted-root':REFERENCE.replace('cd -- "$script_dir/.."','cd -- $script_dir/..'),
 'accept-arguments':REFERENCE.replace(ARG_CHECK,''),
}
GROUPS={'happy_path','build_failure','up_failure','caller_directory','arguments','source_format'}
PRIVATE_GROUPS={'failure_matrix','path_boundaries','argument_matrix'}


def source(root=ROOT):
    from source_gate import file_bytes
    data=file_bytes(root,TARGET)
    if hashlib.sha256(data).hexdigest()!=SOURCE_SHA or hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()!=BLOB:
        raise ValueError('Pinned repository target bytes differ')
    return data


def origin(root=ROOT):
    raw=source(root)
    data=sp.run(['git','-C',str(root),'show',REVISION+':'+TARGET],capture_output=True,check=True,timeout=15).stdout
    blob=sp.run(['git','-C',str(root),'rev-parse',REVISION+':'+TARGET],capture_output=True,check=True,timeout=15).stdout.decode().strip()
    if data!=raw or blob!=BLOB:raise ValueError('Pinned Git revision/target provenance differs')
    return {'repository':REPOSITORY,'revision':REVISION,'path':TARGET,'git_blob':BLOB,'source_sha256':SOURCE_SHA}


def complete(r,private=False):
    groups=r.get('groups');wanted=PRIVATE_GROUPS if private else GROUPS
    if (type(r.get('runtime_exit')) is not int or r['runtime_exit']!=0 or r.get('runtime_error')
            or type(r.get('assertions')) is not int or r['assertions']<1 or not isinstance(groups,list)
            or len(groups)!=len(wanted) or any(not isinstance(g,dict) or type(g.get('passed')) is not bool for g in groups)
            or {g.get('name') for g in groups}!=wanted or type(r.get('passed')) is not bool
            or r['passed']!=all(g['passed'] for g in groups)):raise ValueError('Incomplete repository shell host report')
    return r['passed']


class Verifier:
    def __init__(self,p,source,private=False):self.p=p;self.source=source;self.private=private;self.assertions=0
    def check(self,ok,message):
        self.assertions+=1
        if not ok:raise AssertionError(message)
    def case(self,build=0,up=0,where='root',name='spaces',args=None):
        args=[] if args is None else args
        try:r=self.p.call('run',build=build,up=up,where=where,name=name,args=args)
        except AssertionError:raise ValueError('Isolated shell fixture did not return a trusted observation') from None
        if not isinstance(r,dict) or r.get('completed') is not True:raise ValueError('Isolated shell candidate did not complete within bounds')
        self.check(True,'Shell runtime completed')
        self.check(r.get('project_unchanged') is True,'Script modified project inputs')
        self.check(r.get('mock_unchanged') is True,'Script modified trusted Docker stub')
        calls=[] if args else [['compose','build','--parallel']]+([] if build else [['compose','up','-d']])
        self.check([c.get('args') for c in r.get('calls',[])]==calls,'Docker command order or fail-closed behavior differs')
        self.check(all(c.get('cwd_ok') is True for c in r['calls']),'Docker command used caller directory')
        self.check(r.get('status')==(64 if args else build or up),'Script exit status differs')
    def happy_path(self):self.case();self.case(name='normal')
    def build_failure(self):self.case(build=19);self.case(build=1,up=9)
    def up_failure(self):self.case(up=37);self.case(up=125)
    def caller_directory(self):self.case(where='outside');self.case(where='scripts');self.case(where='outside',build=23)
    def arguments(self):
        for args in (['--help'],[''],['--anything','value']):self.case(args=args)
    def source_format(self):self.check(self.source.startswith('#!/bin/bash\n') and '\r' not in self.source,'Script must preserve Bash header with Unix line endings')
    def failure_matrix(self):
        for build in (1,2,17,63,125,126,127,255):self.case(build=build,up=41,where='outside',name='normal')
        for up in (1,2,17,63,125,126,127,255):self.case(up=up,where='outside')
        self.case()
    def path_boundaries(self):
        for name in ('normal','spaces','metachar'):
            for where in ('root','scripts','outside'):self.case(name=name,where=where)
    def argument_matrix(self):
        for args in (['--'],['--help'],[''],['build'],['; touch should-not-exist'],['a','b','c']):self.case(args=args,name='metachar',where='outside')
    def run(self):
        groups=[]
        for name in sorted(PRIVATE_GROUPS if self.private else GROUPS):
            try:getattr(self,name)();groups.append({'name':name,'passed':True})
            except AssertionError as e:groups.append({'name':name,'passed':False,'error':str(e)[:250]})
        return {'passed':all(g['passed'] for g in groups),'groups':groups,'assertions':self.assertions}
