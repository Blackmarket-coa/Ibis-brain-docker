"""Current-bundle compiler feedback before public behavior; unchanged native edit authority."""
import copy
import json
import re
import audit_mobile_failure as backend
from mobile_bundle_episode import BundleTool,BundleEpisode,read_bundle,bundle_hash,file_hashes,PATHS
from fixed_test_tool import NAME

PROFILE='mobile-policy-compiler-native-v1'


def verified_syntax(diagnostic,files):
    if not isinstance(diagnostic,dict) or set(diagnostic)!={'files','scope','bundle_sha256'}:raise ValueError('Invalid compiler evidence')
    raw={'scope':diagnostic['scope'],'files':{p:{k:diagnostic['files'][p][k] for k in ('syntax_valid','category','identifier')} for p in PATHS}}
    expected=backend.syntax_reply(raw,files)
    if expected!=diagnostic or len(json.dumps(diagnostic).encode())>4096:raise ValueError('Compiler evidence differs from current bundle')
    return copy.deepcopy(diagnostic)


class CompilerTool(BundleTool):
    def invoke(self,args):
        if (not isinstance(args,dict) or set(args)!={'snapshot_id'} or not isinstance(args['snapshot_id'],str)
            or not re.fullmatch('[a-f0-9]{64}',args['snapshot_id']) or args['snapshot_id'] not in self.registered):raise ValueError('Only registered current bundle can be tested')
        sid=args['snapshot_id'];gate=self.registered[sid];self.current(sid,gate)
        if sid in self.cache:return copy.deepcopy(self.cache[sid])
        if sid in self.spent:raise ValueError('Compiler/test budget already spent')
        self.spent.add(sid);self.executions+=1;self.parse_executions+=1;files=read_bundle(gate)
        syntax=verified_syntax(self.controller.syntax('compiler-'+str(self.executions),gate),files)
        self.current(sid,gate)
        reply={'snapshot_id':sid,'test_profile':PROFILE,'profile_sha256':self.profile_sha,'scope':'public-development-only',
               'bundle_sha256':bundle_hash(files),'source_sha256':file_hashes(files),'syntax':syntax}
        if not all(d['syntax_valid'] for d in syntax['files'].values()):
            reply.update(passed=False,kind='runtime_failure',failed_groups=[],failure_code='candidate_syntax_invalid')
        else:
            self.behavioral_executions+=1;result=self.controller.verify_mobile('bundle-test-'+str(self.executions),gate)
            if isinstance(result,dict) and result.get('passed') is False and isinstance(result.get('runtime_error_type'),str):
                reply.update(passed=False,kind='runtime_failure',failed_groups=[],failure_code='candidate_runtime_failed')
            else:
                reply.update(passed=backend.task.complete(result),kind='behavioral',failed_groups=sorted(g['name'] for g in result['groups'] if not g['passed']),
                    failures=[{'group':g['name'],'violation':str(g.get('error','Contract check failed'))[:250]} for g in result['groups'] if not g['passed']])
        self.current(sid,gate)
        if len(json.dumps(reply).encode())>6000:raise ValueError('Oversized compiler/test feedback')
        self.cache[sid]=reply;return copy.deepcopy(reply)


class CompilerEpisode(BundleEpisode):
    def __init__(self,controller,tool,label,files):
        if not isinstance(tool,CompilerTool) or tool.controller is not controller:raise ValueError('Compiler profile requires its own test tool')
        super().__init__(controller,tool,label,files)
    def tools(self):
        result=super().tools()
        for tool in result:
            if tool['function']['name']==NAME:
                tool['function']['description']='Compile both current modules without linking or evaluation. Invalid syntax returns bounded compiler diagnostics and skips behavioral execution. If valid, run the fixed public behavior tests. Compile success alone does not establish linking, export wiring or behavioral correctness.'
        return result
