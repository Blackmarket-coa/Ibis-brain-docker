"""Explicit fresh-plan authority adapter; old cache scopes/profiles are never modified."""
import copy
import json
import re
import fresh_plan_task as task
from coding_episode import Episode,READ,SUBMIT
from fixed_test_tool import FixedTestTool,NAME
from snapshot_bound_episode import bind_schema_targets
from syntax_evidence import evidence_reply
from host_terminal import terminal_receipt
from episode_diagnostics import require_changed
import qualify_host_terminal as host

old=host.old
PROFILE='fresh-plan-native-v1'


def candidate(source):
    if (not isinstance(source,str) or not source.strip() or len(source.encode())>4000
            or any(ord(c)<32 and c not in '\n\r\t' for c in source) or any(len(line)>2000 for line in source.splitlines())
            or re.search(r'\b(?:import|process|globalThis|global|require|eval|Function|WebAssembly|console)\b',source)):
        raise ValueError('Planner source exceeds fixed scope')
    return source


def syntax(raw,source):
    # Same bounded parser/evidence validation; only the fixed registered filename changes.
    return {**evidence_reply(raw,source),'path':task.NAME}


class PlanTool(FixedTestTool):
    def __init__(self,controller,profile_sha):
        self.controller=controller;self.parse_executions=0;self.behavioral_executions=0
        super().__init__(None,controller.session.guard,profile_sha)
    def add(self,gate):
        self.guard();gate.current();gate.verify_copy()
        if set(gate.policy['files'])!={task.NAME}:raise ValueError('Only the fixed planner source may be registered')
        binding={'profile':PROFILE,'profile_sha256':self.profile_sha,'source_binding_sha256':gate.receipt['binding_sha256']}
        sid=old.sha(json.dumps(binding,sort_keys=True,separators=(',',':')).encode())
        if sid in self.registered:raise ValueError('Snapshot budget cannot be reset')
        self.registered[sid]=gate;return sid
    def invoke(self,args):
        if (not isinstance(args,dict) or set(args)!={'snapshot_id'} or not isinstance(args['snapshot_id'],str)
                or not re.fullmatch('[a-f0-9]{64}',args['snapshot_id']) or args['snapshot_id'] not in self.registered):
            raise ValueError('Only exact registered planner snapshot may be tested')
        sid=args['snapshot_id'];gate=self.registered[sid];self.current(sid,gate)
        if sid in self.cache:return copy.deepcopy(self.cache[sid])
        if sid in self.spent:raise ValueError('Planner execution budget spent')
        self.spent.add(sid);self.executions+=1;label='plan-test-'+str(self.executions)
        source=old.reuse.read_artifact(gate.cache,task.NAME).decode()
        diagnostic=self.controller.parse_plan(label+'-syntax',gate,source)
        checked=syntax(json.dumps({k:diagnostic[k] for k in ('syntax_valid','category','line','identifier')}).encode(),source)
        if diagnostic!=checked:raise ValueError('Planner syntax evidence differs from approved source')
        self.current(sid,gate);self.parse_executions+=1
        reply={'snapshot_id':sid,'test_profile':PROFILE,'profile_sha256':self.profile_sha,'scope':'public-development-only','syntax':checked}
        if not checked['syntax_valid']:
            reply.update(passed=False,kind='runtime_failure',failed_groups=[],failure_code='candidate_syntax_invalid')
        else:
            self.behavioral_executions+=1;result=self.controller.verify_plan(label,gate)
            if isinstance(result,dict) and result.get('passed') is False and isinstance(result.get('runtime_error_type'),str):
                reply.update(passed=False,kind='runtime_failure',failed_groups=[],failure_code='candidate_runtime_failed')
            else:
                reply.update(passed=task.complete(result),kind='behavioral',failed_groups=sorted(g['name'] for g in result['groups'] if not g['passed']),
                    failures=[{'group':g['name'],'violation':str(g.get('error','Contract check failed'))[:250]} for g in result['groups'] if not g['passed']])
        self.current(sid,gate)
        if len(json.dumps(reply).encode())>6000:raise ValueError('Oversized planner tool reply')
        self.cache[sid]=reply;return copy.deepcopy(reply)


class PlanEpisode(Episode):
    def __init__(self,controller,tool,label,source):
        self.controller,self.tool,self.label=controller,tool,label
        self.gate=controller.gate(label+'-initial',{task.NAME:source});self.sid=tool.add(self.gate)
        self.source=source;self.read=False;self.last=None;self.edits=0;self.submissions=[];self.development_reports=[]
    def tools(self):
        definitions=super().tools()
        for definition in definitions:
            definition['function']['description']=definition['function']['description'].replace('fresh-cache.mjs',task.NAME)
        return bind_schema_targets(definitions,self.sid)
    def dispatch(self,name,args):
        if name not in self.available():raise ValueError('Action is not allowed in current planner phase')
        self.current()
        if name in (READ,NAME):
            if args!={'snapshot_id':self.sid}:raise ValueError('Only current approved planner snapshot may be addressed')
            if name==READ:
                source=old.reuse.read_artifact(self.gate.cache,task.NAME).decode()
                if source!=self.source:raise ValueError('Current planner source differs')
                self.read=True;data={'snapshot_id':self.sid,'filename':task.NAME,'source':source,'source_sha256':old.sha(source.encode())}
            else:
                self.last=self.tool.invoke(args);data=self.last
                if self.edits:self.development_reports.append({'submission':self.edits,'snapshot_id':self.sid,'result':self.last})
        else:
            if not isinstance(args,dict) or set(args)!={'parent_snapshot_id','source'} or args['parent_snapshot_id']!=self.sid:raise ValueError('Invalid planner submit authority')
            source=candidate(args['source']);require_changed(self.source,source)
            parent=self.sid;parent_gate=self.gate
            gate=self.controller.gate(self.label+'-revision-'+str(self.edits+1),{task.NAME:source})
            try:self.tool.current(parent,parent_gate);sid=self.tool.add(gate)
            except BaseException:gate.close();raise
            self.edits+=1;self.sid,self.gate,self.source,self.last,self.read=sid,gate,source,None,True
            data={'submitted':True,'parent_snapshot_id':parent,'snapshot_id':sid,'source_sha256':old.sha(source.encode()),'changed_files':[task.NAME]}
            self.submissions.append(data)
        self.current();return {'result':data,'current_snapshot_id':self.sid,'allowed_next':self.available(),'submissions_remaining':2-self.edits}
    def finish(self,choice):raise ValueError('Host terminal receipt required; no model final answer requested')


def independent(controller,episode,receipt,label):
    if terminal_receipt(episode)!=receipt:raise ValueError('Planner terminal receipt is stale')
    if not receipt['development_passed']:return {**receipt,'independent_passed':None,'status':'blocked_development'},None
    result=controller.verify_plan(label,episode.gate,True);passed=task.complete(result,True)
    if terminal_receipt(episode)!=receipt:raise ValueError('Planner source/profile/authority changed during private checks')
    return {**receipt,'independent_passed':passed,'status':'awaiting_review' if passed else 'blocked_independent'},result
