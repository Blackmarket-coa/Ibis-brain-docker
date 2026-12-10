"""Source-bound syntax feedback and shared native choice handling; no model transport or new authority."""
import json
from coding_episode import Episode, READ, SUBMIT
from fixed_test_tool import FixedTestTool, NAME
from episode_diagnostics import syntax_reply, require_changed, Trace
import qualify_coding_episode as old


class DiagnosticTestTool(FixedTestTool):
    def __init__(self,controller,profile_sha):
        self.controller=controller;self.syntax={};self.parse_executions=0;self.behavioral_executions=0
        super().__init__(self.execute_checked,controller.session.guard,profile_sha)
    def execute_checked(self,label,gate):
        gate.current();gate.verify_copy()
        source=old.reuse.read_artifact(gate.cache,old.task.NAME).decode()
        diagnostic=self.controller.parse(label+'-syntax',gate,source)
        core={k:diagnostic.get(k) for k in ('syntax_valid','category','line')}
        checked=syntax_reply(json.dumps(core).encode(),source)
        if diagnostic!=checked:raise ValueError('Unbound or malformed syntax diagnostic')
        self.parse_executions+=1;self.syntax[gate.receipt['binding_sha256']]=checked
        if not checked['syntax_valid']:return {'passed':False,'runtime_error':'candidate syntax rejected'}
        self.behavioral_executions+=1
        return self.controller.verify_snapshot(label,gate)
    def invoke(self,args):
        reply=super().invoke(args);sid=reply['snapshot_id'];gate=self.registered[sid]
        self.current(sid,gate)
        diagnostic=self.syntax[gate.receipt['binding_sha256']]
        source=old.reuse.read_artifact(gate.cache,old.task.NAME).decode()
        if diagnostic['source_sha256']!=old.sha(source.encode()):raise ValueError('Syntax belongs to a different source')
        reply['syntax']=dict(diagnostic)
        if not diagnostic['syntax_valid']:reply['failure_code']='candidate_syntax_invalid'
        if len(json.dumps(reply).encode())>6000:raise ValueError('Oversized diagnostic tool reply')
        self.current(sid,gate);self.cache[sid]=reply
        return json.loads(json.dumps(reply))


class DiagnosticEpisode(Episode):
    def dispatch(self,name,args):
        if (name==SUBMIT and name in self.available() and isinstance(args,dict)
                and set(args)=={'parent_snapshot_id','source'} and args['parent_snapshot_id']==self.sid
                and isinstance(args['source'],str) and args['source']==self.source):
            self.current();require_changed(self.source,args['source'])
        return super().dispatch(name,args)


def process_choice(choice,episode,ids,history,report,turn):
    """One validated native response. Future live transport must use this same function."""
    trace=Trace(report);message=choice.get('message',{});calls=message.get('tool_calls')
    if not calls:
        with trace.phase('development_tests',turn=turn,submission=episode.edits or None):
            answer,framing=episode.finish(choice)
            report.update(episode_completed=True,development_passed=episode.last['passed'],answer=answer,final_framing=framing)
        return True
    with trace.phase('model_request',turn=turn,submission=episode.edits or None):
        if (choice.get('finish_reason')!='tool_calls' or message.get('role')!='assistant' or not isinstance(calls,list)
                or not 1<=len(calls)<=2 or len(history)+len(calls)>8):raise ValueError('Invalid bounded native calls')
        parsed=[];seen=set();allowed=episode.available()
        for call in calls:
            ident=call.get('id');function=call.get('function',{});name=function.get('name');raw=function.get('arguments')
            if (call.get('type')!='function' or not isinstance(ident,str) or not 1<=len(ident)<=160 or ident in ids or ident in seen
                    or name not in allowed or not isinstance(raw,str) or len(raw)>20000):raise ValueError('Invalid native authority')
            args=json.loads(raw,object_pairs_hook=old.prior.contracts.unique);seen.add(ident);parsed.append((ident,name,args))
        if len(parsed)>1 and any(name not in (READ,NAME) for _,name,_ in parsed):raise ValueError('Submission must be alone')
    for ident,name,args in parsed:
        phase='validate_submission' if name==SUBMIT else 'development_tests' if name==NAME else 'bind_evidence'
        submission=episode.edits+1 if name==SUBMIT else episode.edits or None
        with trace.phase(phase,turn=turn,submission=submission):
            before=episode.tool.executions;result=episode.dispatch(name,args);ids.add(ident)
            history.append({'id':ident,'tool':name,'args':args,'result':result,'execution_performed':episode.tool.executions>before})
    return False
