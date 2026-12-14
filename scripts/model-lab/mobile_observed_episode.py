"""Compiler/public feedback plus source-bound fixed import and argument observations."""
import copy
import json
import math
import audit_mobile_entry as backend
from mobile_compiler_episode import CompilerTool,CompilerEpisode
from mobile_bundle_episode import read_bundle,file_hashes,bundle_hash
from fixed_test_tool import NAME

PROFILE='mobile-policy-observed-native-v1'

OBSERVATION_PROFILE='fixed-public-in-memory-observations-v2'

def bounded_observation(label,raw):
    if (not isinstance(raw,dict) or type(raw.get('returned')) is not bool or type(raw.get('status')) is not int
        or not isinstance(raw.get('files'),dict) or set(raw['files'])!={backend.task.GRADLE,backend.task.PBX}
        or any(not isinstance(raw.get(k),list) or len(raw[k])>4 or any(p not in (backend.task.GRADLE,backend.task.PBX) for p in raw[k]) for k in ('reads','writes'))):raise ValueError('Malformed fixed observation frame')
    value=raw.get('value');safe=value is None
    if label=='import-wire':safe=safe or (isinstance(value,dict) and set(value)=={'version','build','args'} and all(type(v) is bool for v in value.values()))
    elif label=='valid-build':safe=safe or (type(value) in (int,float) and math.isfinite(value) and abs(value)<=backend.task.MAX)
    elif label=='unknown-args':safe=safe or (isinstance(value,dict) and set(value)=={'version','build','allowSame'} and value['version']=='1.2.3' and type(value['build']) is int and abs(value['build'])<=backend.task.MAX and type(value['allowSame']) is bool)
    elif label!='unknown-cli':raise ValueError('Unknown fixed observation')
    if not safe:
        kind='boolean' if type(value) is bool else 'number' if type(value) in (int,float) else 'string' if isinstance(value,str) else 'array' if isinstance(value,list) else 'object' if isinstance(value,dict) else 'unknown'
        value={'unexpected_value_type':kind}
    return {'returned':raw['returned'],'status':raw['status'],'value':value,'project_reads':len(raw['reads']),'project_writes':len(raw['writes'])}


def verified_report(report,files):
    if (not isinstance(report,dict) or set(report)!={'source_sha256','bundle_sha256','scope','observations'} or report['source_sha256']!=file_hashes(files)
        or report['bundle_sha256']!=bundle_hash(files) or report['scope']!=OBSERVATION_PROFILE
        or not isinstance(report['observations'],dict) or set(report['observations'])!={key for key,_ in backend.probe_requests()}):raise ValueError('Observation report source/profile differs')
    for summary in report['observations'].values():
        if (not isinstance(summary,dict) or set(summary)!={'returned','status','value','project_reads','project_writes'} or type(summary['returned']) is not bool or type(summary['status']) is not int
            or any(type(summary[k]) is not int or not 0<=summary[k]<=4 for k in ('project_reads','project_writes'))):raise ValueError('Malformed observed summary')
    if len(json.dumps(report['observations']).encode())>1600:raise ValueError('Oversized observed summaries')
    return copy.deepcopy(report)



def observation_failures(observations):
    expected={
        'import-wire':{'returned':True,'status':0,'value':{'version':True,'build':True,'args':True},'project_reads':0,'project_writes':0},
        'valid-build':{'returned':True,'status':0,'value':7,'project_reads':0,'project_writes':0},
        'unknown-args':{'returned':False,'status':0,'value':None,'project_reads':0,'project_writes':0},
        'unknown-cli':{'returned':True,'status':1,'value':None,'project_reads':0,'project_writes':0}}
    if set(observations)!=set(expected):raise ValueError('Missing fixed public observations')
    # Compare canonical JSON as well: bool/int equality must not grant a type-sensitive pass.
    return [key for key in expected if json.dumps(observations[key],sort_keys=True,separators=(',',':'))!=json.dumps(expected[key],sort_keys=True,separators=(',',':'))]


class ObservedTool(CompilerTool):
    def invoke(self,args):
        sid=args.get('snapshot_id') if isinstance(args,dict) else None;cached=sid in self.cache if isinstance(sid,str) else False
        result=super().invoke(args);gate=self.registered[sid]
        if cached:
            valid=all(d['syntax_valid'] for d in result['syntax']['files'].values())
            if result.get('test_profile')!=PROFILE or (valid and ('observations' not in result or 'public_contract_passed' not in result)):
                self.cache.pop(sid,None);raise ValueError('Incomplete observed cache')
            return copy.deepcopy(result)
        try:
            result['test_profile']=PROFILE
            if all(d['syntax_valid'] for d in result['syntax']['files'].values()):
                files=read_bundle(gate);report=verified_report(self.controller.observe('observe-test-'+str(self.executions),gate),files)
                self.current(sid,gate);observations=report['observations']
                if len(json.dumps(observations).encode())>1600:raise ValueError('Oversized fixed observations')
                failures=observation_failures(observations);result.update(observations=copy.deepcopy(observations),observation_profile=report['scope'],
                    public_contract_passed=result['passed'],supplemental_observations_passed=not failures,observation_failures=failures)
                if failures:
                    if result['passed']:result['failed_groups']=sorted(set(result['failed_groups'])|{'supplemental_observations'});result['failure_code']='supplemental_public_observation_failed'
                    result['passed']=False
            self.current(sid,gate)
            if len(json.dumps(result).encode())>6000:raise ValueError('Oversized observed public feedback')
            self.cache[sid]=copy.deepcopy(result);return copy.deepcopy(result)
        except BaseException:
            self.cache.pop(sid,None);raise


class ObservedEpisode(CompilerEpisode):
    def __init__(self,controller,tool,label,files):
        if not isinstance(tool,ObservedTool):raise ValueError('Observed profile requires its test tool')
        super().__init__(controller,tool,label,files)
    def tools(self):
        result=super().tools()
        for item in result:
            if item['function']['name']==NAME:
                item['function']['description']='Compile both current modules first; invalid syntax skips execution. Otherwise run fixed public tests and four fixed import/value/unknown-flag observations on an in-memory native project. Non-CLI exit status can mask helper results. Observe returned/status/value and project I/O, not candidate error strings. Both the original public suite and supplemental observations must pass. No caller parameters beyond the exact current snapshot.'
        return result
