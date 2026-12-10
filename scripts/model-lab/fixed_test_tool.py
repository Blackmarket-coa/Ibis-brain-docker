"""Snapshot-bound fixed test profile. No commands, paths or test selection in model arguments."""
import json
import re

import compare_fresh_cache as profile
from reservation_contracts import unique

NAME='run_acceptance'
PROFILE='fresh-cache-contract-v1'


def tools():
    return [{'type':'function','function':{'name':NAME,
        'description':'Run the registered fixed development test profile for the exact approved snapshot. No edits or shell.',
        'parameters':{'type':'object','properties':{'snapshot_id':{'type':'string','pattern':'^[a-f0-9]{64}$'}},
            'required':['snapshot_id'],'additionalProperties':False}}}]


class FixedTestTool:
    def __init__(self,execute,guard,profile_sha):
        if not re.fullmatch('[a-f0-9]{64}',profile_sha):raise ValueError('Invalid trusted profile digest')
        self.execute,self.guard,self.profile_sha=execute,guard,profile_sha
        self.registered={};self.cache={};self.spent=set();self.executions=0
    def add(self,gate):
        self.guard();gate.current();gate.verify_copy()
        if set(gate.policy['files'])!={profile.task.NAME}:raise ValueError('Unexpected registered source scope')
        binding={'profile':PROFILE,'profile_sha256':self.profile_sha,'source_binding_sha256':gate.receipt['binding_sha256']}
        snapshot=profile.sha(json.dumps(binding,sort_keys=True,separators=(',',':')).encode())
        if snapshot in self.registered:raise ValueError('Snapshot already registered; budget cannot be reset')
        self.registered[snapshot]=gate
        return snapshot
    def current(self,snapshot,gate):
        try:self.guard();gate.current();gate.verify_copy()
        except BaseException:
            self.cache.pop(snapshot,None);self.registered.pop(snapshot,None);gate.close();raise
    def invoke_json(self,raw):
        if not isinstance(raw,str) or len(raw)>4096:raise ValueError('Oversized test-tool arguments')
        return self.invoke(json.loads(raw,object_pairs_hook=unique))
    def invoke(self,args):
        if (not isinstance(args,dict) or set(args)!={'snapshot_id'} or not isinstance(args['snapshot_id'],str)
                or not re.fullmatch('[a-f0-9]{64}',args['snapshot_id']) or args['snapshot_id'] not in self.registered):
            raise ValueError('Only an exact registered snapshot may be tested')
        snapshot=args['snapshot_id'];gate=self.registered[snapshot];self.current(snapshot,gate)
        if snapshot in self.cache:return json.loads(json.dumps(self.cache[snapshot]))
        if snapshot in self.spent:raise ValueError('Snapshot execution budget spent')
        self.spent.add(snapshot);self.executions+=1
        try:
            result=self.execute('test-run-'+str(self.executions),gate)
            self.current(snapshot,gate)
        except BaseException:
            self.current(snapshot,gate)
            raise
        if isinstance(result,dict) and result.get('passed') is False and isinstance(result.get('runtime_error'),str):
            reply={'snapshot_id':snapshot,'test_profile':PROFILE,'profile_sha256':self.profile_sha,
                'passed':False,'kind':'runtime_failure','failed_groups':[],
                'failure_code':'candidate_runtime_failed','scope':'public-development-only'}
        else:
            passed=profile.task.complete(result)
            reply={'snapshot_id':snapshot,'test_profile':PROFILE,'profile_sha256':self.profile_sha,
                'passed':passed,'kind':'behavioral','failed_groups':sorted(g['name'] for g in result['groups'] if not g['passed']),
                'failures':[{'group':g['name'],'violation':str(g.get('error','Contract check failed'))[:250]}
                    for g in result['groups'] if not g['passed']],
                'scope':'public-development-only'}
        if len(json.dumps(reply).encode())>5000:raise ValueError('Oversized public tool reply')
        self.cache[snapshot]=reply
        return json.loads(json.dumps(reply))
