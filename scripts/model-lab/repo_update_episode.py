"""Native authority for one pinned repository shell script; fake Docker only."""
import copy
import json
import re
import repo_update_task as task
from coding_episode import Episode,READ,SUBMIT
from fixed_test_tool import FixedTestTool,NAME
from snapshot_bound_episode import bind_schema_targets

from episode_diagnostics import require_changed
import qualify_host_terminal as host

old=host.old
PROFILE='repository-update-native-v1'


def candidate(source):
    if (not isinstance(source,str) or not source.strip() or len(source.encode())>4000
            or any(ord(c)<32 and c not in '\n\r\t' for c in source)
            or any(len(line)>2000 for line in source.splitlines())):
        raise ValueError('Repository script source exceeds fixed scope')
    return source


class UpdateTool(FixedTestTool):
    def __init__(self,controller,profile_sha):
        self.controller=controller;self.parse_executions=0;self.behavioral_executions=0
        super().__init__(None,controller.session.guard,profile_sha)
    def add(self,gate):
        self.guard();gate.current();gate.verify_copy()
        if set(gate.policy['files'])!={task.TARGET}:raise ValueError('Only the fixed repository script source may be registered')
        binding={'profile':PROFILE,'profile_sha256':self.profile_sha,'source_binding_sha256':gate.receipt['binding_sha256']}
        sid=old.sha(json.dumps(binding,sort_keys=True,separators=(',',':')).encode())
        if sid in self.registered:raise ValueError('Snapshot budget cannot be reset')
        self.registered[sid]=gate;return sid
    def invoke(self,args):
        if (not isinstance(args,dict) or set(args)!={'snapshot_id'} or not isinstance(args['snapshot_id'],str)
                or not re.fullmatch('[a-f0-9]{64}',args['snapshot_id']) or args['snapshot_id'] not in self.registered):
            raise ValueError('Only exact registered repository script snapshot may be tested')
        sid=args['snapshot_id'];gate=self.registered[sid];self.current(sid,gate)
        if sid in self.cache:return copy.deepcopy(self.cache[sid])
        if sid in self.spent:raise ValueError('Repository script execution budget spent')
        self.spent.add(sid);self.executions+=1;label='update-test-'+str(self.executions)
        source=old.reuse.read_artifact(gate.cache,task.TARGET).decode()
        self.behavioral_executions+=1
        result=self.controller.verify_update(label,gate)
        reply={'snapshot_id':sid,'test_profile':PROFILE,'profile_sha256':self.profile_sha,
               'scope':'public-development-only','source_sha256':old.sha(source.encode())}
        if isinstance(result,dict) and result.get('passed') is False and isinstance(result.get('runtime_error_type'),str):
            reply.update(passed=False,kind='runtime_failure',failed_groups=[],failure_code='candidate_runtime_failed')
        else:
            reply.update(passed=task.complete(result),kind='behavioral',failed_groups=sorted(g['name'] for g in result['groups'] if not g['passed']),
                         failures=[{'group':g['name'],'violation':str(g.get('error','Contract check failed'))[:250]} for g in result['groups'] if not g['passed']])
        self.current(sid,gate)
        if len(json.dumps(reply).encode())>6000:raise ValueError('Oversized repository script tool reply')
        self.cache[sid]=reply;return copy.deepcopy(reply)


class UpdateEpisode(Episode):
    def __init__(self,controller,tool,label,source):
        self.controller,self.tool,self.label=controller,tool,label
        self.gate=controller.gate(label+'-initial',{task.TARGET:source});self.sid=tool.add(self.gate)
        self.source=source;self.read=False;self.last=None;self.edits=0;self.submissions=[];self.development_reports=[]
    def tools(self):
        definitions=super().tools()
        for definition in definitions:
            definition['function']['description']=definition['function']['description'].replace('fresh-cache.mjs',task.TARGET)
        return bind_schema_targets(definitions,self.sid)
    def dispatch(self,name,args):
        if name not in self.available():raise ValueError('Action is not allowed in current repository script phase')
        self.current()
        if name in (READ,NAME):
            if args!={'snapshot_id':self.sid}:raise ValueError('Only current approved repository script snapshot may be addressed')
            if name==READ:
                source=old.reuse.read_artifact(self.gate.cache,task.TARGET).decode()
                if source!=self.source:raise ValueError('Current repository script source differs')
                self.read=True;data={'snapshot_id':self.sid,'filename':task.TARGET,'source':source,'source_sha256':old.sha(source.encode())}
            else:
                self.last=self.tool.invoke(args);data=self.last
                if self.edits:self.development_reports.append({'submission':self.edits,'snapshot_id':self.sid,'result':self.last})
        else:
            if not isinstance(args,dict) or set(args)!={'parent_snapshot_id','source'} or args['parent_snapshot_id']!=self.sid:raise ValueError('Invalid repository script submit authority')
            source=candidate(args['source']);require_changed(self.source,source)
            parent=self.sid;parent_gate=self.gate
            gate=self.controller.gate(self.label+'-revision-'+str(self.edits+1),{task.TARGET:source})
            try:self.tool.current(parent,parent_gate);sid=self.tool.add(gate)
            except BaseException:gate.close();raise
            self.edits+=1;self.sid,self.gate,self.source,self.last,self.read=sid,gate,source,None,True
            data={'submitted':True,'parent_snapshot_id':parent,'snapshot_id':sid,'source_sha256':old.sha(source.encode()),'changed_files':[task.TARGET]}
            self.submissions.append(data)
        self.current();return {'result':data,'current_snapshot_id':self.sid,'allowed_next':self.available(),'submissions_remaining':2-self.edits}
    def finish(self,choice):raise ValueError('Host terminal receipt required; no model final answer requested')


def independent(controller,episode,receipt,label):
    if terminal_receipt(episode)!=receipt:raise ValueError('Repository script terminal receipt is stale')
    if not receipt['development_passed']:return {**receipt,'independent_passed':None,'status':'blocked_development'},None
    result=controller.verify_update(label,episode.gate,True);passed=task.complete(result,True)
    if terminal_receipt(episode)!=receipt:raise ValueError('Repository script source/profile/authority changed during private checks')
    return {**receipt,'independent_passed':passed,'status':'awaiting_review' if passed else 'blocked_independent'},result


def terminal_receipt(episode):
    if episode.available():return None
    episode.current()
    if (not episode.read or not 1<=episode.edits<=2 or episode.last is None
            or len(episode.submissions)!=episode.edits or len(episode.development_reports)!=episode.edits):
        raise ValueError('Mandatory edit/test history is incomplete')
    sid=episode.sid;tool=episode.tool
    if sid not in tool.cache or sid not in tool.spent or tool.registered.get(sid) is not episode.gate:
        raise ValueError('No cached executed truth for current terminal snapshot')
    before=(tool.executions,tool.parse_executions,tool.behavioral_executions)
    truth=tool.invoke({'snapshot_id':sid})
    if before!=(tool.executions,tool.parse_executions,tool.behavioral_executions):raise ValueError('Terminal inspection performed new work')
    source_sha=old.sha(episode.source.encode());submission=episode.submissions[-1];verification=episode.development_reports[-1]
    if (truth!=episode.last or truth!=verification['result'] or verification['snapshot_id']!=sid
            or verification['submission']!=episode.edits or submission['snapshot_id']!=sid or submission['source_sha256']!=source_sha
            or truth['snapshot_id']!=sid or truth['profile_sha256']!=tool.profile_sha
            or truth['source_sha256']!=source_sha or type(truth['passed']) is not bool
            or truth['kind'] not in ('behavioral','runtime_failure')):
        raise ValueError('Terminal source, profile or execution lineage differs')
    return {'origin':'host-derived-terminal-v1','snapshot_id':sid,'source_sha256':source_sha,'profile_sha256':tool.profile_sha,
        'submissions':episode.edits,'development_passed':truth['passed'],'runtime_failure':truth['kind']=='runtime_failure',
        'failed_groups':list(truth['failed_groups']),'model_final_requested':False,
        'status':'pending_independent_acceptance' if truth['passed'] else 'blocked_development'}

