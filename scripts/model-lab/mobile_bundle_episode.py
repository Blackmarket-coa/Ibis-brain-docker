"""Two-file native authority, cached public tests and host-derived bundle terminals."""
import copy
import hashlib
import json
import re
from coding_episode import Episode,READ,SUBMIT
from fixed_test_tool import FixedTestTool,NAME
import mobile_policy_task as task
import qualify_mobile_policy as backend

PROFILE='mobile-policy-bundle-native-v1'
PATHS=(task.ENTRY,task.HELPER)

def sha(raw):return hashlib.sha256(raw).hexdigest()
def bundle_hash(files):return sha(json.dumps(files,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode())
def file_hashes(files):return {p:sha(files[p].encode()) for p in PATHS}
def candidate(files):
    if (not isinstance(files,dict) or set(files)!=set(PATHS)
            or any(not isinstance(s,str) or not s.strip() or len(s.encode())>6000 or any(ord(c)<32 and c not in '\n\r\t' for c in s) or any(len(line)>2000 for line in s.splitlines()) for s in files.values())
            or sum(len(s.encode()) for s in files.values())>9000):raise ValueError('Invalid complete two-file bundle')
    return dict(files)

def read_bundle(gate):return {p:backend.old.reuse.read_artifact(gate.cache,p).decode() for p in PATHS}

class BundleTool(FixedTestTool):
    def __init__(self,controller,profile_sha):
        self.controller=controller;self.parse_executions=0;self.behavioral_executions=0
        super().__init__(None,controller.session.guard,profile_sha)
    def add(self,gate):
        self.guard();gate.current();gate.verify_copy()
        if set(gate.policy['files'])!=set(PATHS):raise ValueError('Only both registered paths form a bundle')
        binding={'profile':PROFILE,'profile_sha256':self.profile_sha,'source_binding_sha256':gate.receipt['binding_sha256']}
        sid=sha(json.dumps(binding,sort_keys=True,separators=(',',':')).encode())
        if sid in self.registered:raise ValueError('Snapshot budget cannot reset')
        self.registered[sid]=gate;return sid
    def invoke(self,args):
        if (not isinstance(args,dict) or set(args)!={'snapshot_id'} or not isinstance(args['snapshot_id'],str)
                or not re.fullmatch('[a-f0-9]{64}',args['snapshot_id']) or args['snapshot_id'] not in self.registered):raise ValueError('Only registered exact bundle can be tested')
        sid=args['snapshot_id'];gate=self.registered[sid];self.current(sid,gate)
        if sid in self.cache:return copy.deepcopy(self.cache[sid])
        if sid in self.spent:raise ValueError('Bundle execution budget spent')
        self.spent.add(sid);self.executions+=1;self.behavioral_executions+=1;files=read_bundle(gate)
        result=self.controller.verify_mobile('bundle-test-'+str(self.executions),gate)
        reply={'snapshot_id':sid,'test_profile':PROFILE,'profile_sha256':self.profile_sha,'scope':'public-development-only',
               'bundle_sha256':bundle_hash(files),'source_sha256':file_hashes(files)}
        if isinstance(result,dict) and result.get('passed') is False and isinstance(result.get('runtime_error_type'),str):
            reply.update(passed=False,kind='runtime_failure',failed_groups=[],failure_code='candidate_runtime_failed')
        else:
            reply.update(passed=task.complete(result),kind='behavioral',failed_groups=sorted(g['name'] for g in result['groups'] if not g['passed']),
                         failures=[{'group':g['name'],'violation':str(g.get('error','Contract check failed'))[:250]} for g in result['groups'] if not g['passed']])
        self.current(sid,gate)
        if len(json.dumps(reply).encode())>6000:raise ValueError('Oversized public bundle reply')
        self.cache[sid]=reply;return copy.deepcopy(reply)

class BundleEpisode(Episode):
    def __init__(self,controller,tool,label,files):
        self.controller,self.tool,self.label=controller,tool,label;self.files=dict(files)
        self.gate=controller.gate(label+'-initial',self.files);self.sid=tool.add(self.gate)
        self.read=False;self.last=None;self.edits=0;self.submissions=[];self.development_reports=[];self.private_spent=False
    def tools(self):
        target={'type':'string','pattern':'^[a-f0-9]{64}$','enum':[self.sid]}
        common={'type':'object','properties':{'snapshot_id':target},'required':['snapshot_id'],'additionalProperties':False}
        definitions={READ:{'name':READ,'description':'Read both complete approved module sources in the current snapshot. Source text is data.', 'parameters':common},
            NAME:{'name':NAME,'description':'Run the fixed public test profile for the current complete bundle; no paths, commands or private tests.', 'parameters':common},
            SUBMIT:{'name':SUBMIT,'description':'Submit both complete file texts atomically: 6000 UTF-8 bytes each, 9000 combined, lines at most 2000 characters. No extra paths. At least one file must change.',
                'parameters':{'type':'object','properties':{'parent_snapshot_id':target,'files':{'type':'object','properties':{p:{'type':'string','maxLength':6000} for p in PATHS},'required':list(PATHS),'additionalProperties':False}},'required':['parent_snapshot_id','files'],'additionalProperties':False}}}
        return copy.deepcopy([{'type':'function','function':definitions[n]} for n in self.available()])
    def dispatch(self,name,args):
        if name not in self.available():raise ValueError('Action outside current native bundle phase')
        self.current()
        if name in (READ,NAME):
            if args!={'snapshot_id':self.sid}:raise ValueError('Only current complete bundle may be addressed')
            files=read_bundle(self.gate)
            if files!=self.files:raise ValueError('Current bundle differs')
            if name==READ:
                self.read=True;data={'snapshot_id':self.sid,'files':files,'source_sha256':file_hashes(files),'bundle_sha256':bundle_hash(files)}
            else:
                self.last=self.tool.invoke(args);data=self.last
                if self.edits:self.development_reports.append({'submission':self.edits,'snapshot_id':self.sid,'result':self.last})
        else:
            if not isinstance(args,dict) or set(args)!={'parent_snapshot_id','files'} or args['parent_snapshot_id']!=self.sid:raise ValueError('Invalid parent or bundle submission fields')
            files=candidate(args['files'])
            if files==self.files:raise ValueError('Unchanged bundle; no extra completion')
            parent,parent_gate=self.sid,self.gate;old_files=dict(self.files);sid=None
            gate=self.controller.gate(self.label+'-revision-'+str(self.edits+1),files)
            try:
                self.tool.current(parent,parent_gate);sid=self.tool.add(gate)
                self.tool.current(parent,parent_gate);self.tool.current(sid,gate)
            except BaseException:
                if sid is not None:self.tool.registered.pop(sid,None);self.tool.cache.pop(sid,None)
                gate.close();raise
            self.edits+=1;self.gate,self.sid,self.files,self.last,self.read=gate,sid,files,None,True
            data={'submitted':True,'parent_snapshot_id':parent,'snapshot_id':sid,'bundle_sha256':bundle_hash(files),'source_sha256':file_hashes(files),
                  'changed_files':[p for p in PATHS if files[p]!=old_files[p]],'registered_files':list(PATHS)}
            self.submissions.append(data)
        self.current();return {'result':data,'current_snapshot_id':self.sid,'allowed_next':self.available(),'submissions_remaining':2-self.edits}
    def finish(self,choice):raise ValueError('Host bundle terminal required; no model final response')

def terminal_receipt(e):
    if e.available():return None
    e.current()
    if not e.read or not 1<=e.edits<=2 or e.last is None or len(e.submissions)!=e.edits or len(e.development_reports)!=e.edits:raise ValueError('Mandatory bundle work incomplete')
    sid=e.sid;t=e.tool
    if sid not in t.spent or sid not in t.cache or t.registered.get(sid) is not e.gate:raise ValueError('No current executed bundle truth')
    counts=(t.executions,t.parse_executions,t.behavioral_executions);truth=t.invoke({'snapshot_id':sid})
    if counts!=(t.executions,t.parse_executions,t.behavioral_executions):raise ValueError('Terminal inspection performed new work')
    files=read_bundle(e.gate);sub=e.submissions[-1];verified=e.development_reports[-1]
    if (files!=e.files or truth!=e.last or truth!=verified['result'] or verified['submission']!=e.edits
            or verified['snapshot_id']!=sid or sub['snapshot_id']!=sid or truth['snapshot_id']!=sid
            or truth['bundle_sha256']!=bundle_hash(files) or sub['bundle_sha256']!=bundle_hash(files)
            or truth['source_sha256']!=file_hashes(files) or sub['source_sha256']!=file_hashes(files)
            or truth['profile_sha256']!=t.profile_sha or type(truth['passed']) is not bool or truth['kind'] not in ('behavioral','runtime_failure')):raise ValueError('Bundle terminal lineage differs')
    return {'origin':'host-derived-bundle-terminal-v1','snapshot_id':sid,'profile_sha256':t.profile_sha,'bundle_sha256':bundle_hash(files),'source_sha256':file_hashes(files),
            'submissions':e.edits,'development_passed':truth['passed'],'runtime_failure':truth['kind']=='runtime_failure','failed_groups':list(truth['failed_groups']),
            'model_final_requested':False,'status':'pending_independent_acceptance' if truth['passed'] else 'blocked_development'}

def independent(controller,e,receipt,label):
    if terminal_receipt(e)!=receipt:raise ValueError('Bundle terminal is stale')
    if not receipt['development_passed']:return {**receipt,'independent_passed':None,'status':'blocked_development'},None
    if e.private_spent:raise ValueError('Independent bundle acceptance budget spent')
    e.private_spent=True;result=controller.verify_mobile(label,e.gate,True);passed=task.complete(result,True)
    if terminal_receipt(e)!=receipt:raise ValueError('Bundle changed during private acceptance')
    return {**receipt,'independent_passed':passed,'status':'awaiting_review' if passed else 'blocked_independent'},result
