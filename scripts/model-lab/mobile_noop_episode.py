"""Explicit unchanged-bundle rejection; every submission attempt spends the two-attempt budget."""
import copy
import json
from coding_episode import SUBMIT
from mobile_observed_episode import ObservedEpisode
from mobile_bundle_episode import candidate,read_bundle,file_hashes,bundle_hash,terminal_receipt
from mobile_bundle_request import packet as base_packet,SYSTEM

PROFILE='mobile-unchanged-submission-recovery-v1'
MAX_ATTEMPTS=2

class NoopEpisode(ObservedEpisode):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.submission_attempts=0;self.unchanged_rejections=[];self.last_submission_feedback=None
    def available(self):
        names=super().available()
        if getattr(self,'submission_attempts',0)>=MAX_ATTEMPTS:
            names=[n for n in names if n!=SUBMIT]
        return names
    def tools(self):
        tools=super().tools()
        for t in tools:
            if t['function']['name']==SUBMIT:
                t['function']['description']+=' Every attempted submission, including identical files, spends one of two total attempts. Identical files are rejected without applying or testing them; at most one remaining attempt can then change the source.'
        return tools
    def dispatch(self,name,args):
        if name!=SUBMIT:return super().dispatch(name,args)
        if name not in self.available():raise ValueError('Submission not available')
        self.current()
        if not isinstance(args,dict) or set(args)!={'parent_snapshot_id','files'} or args['parent_snapshot_id']!=self.sid:
            raise ValueError('Invalid current-parent submission')
        files=candidate(args['files'])
        # Invalid/stale/oversized proposals stay fail-closed; only exact no-op has recovery.
        if files!=self.files:
            result=super().dispatch(name,args)
            self.submission_attempts+=1;self.last_submission_feedback=None
            result.update(allowed_next=self.available(),submission_attempts_used=self.submission_attempts,
                          submission_attempts_remaining=MAX_ATTEMPTS-self.submission_attempts)
            result['submissions_remaining']=MAX_ATTEMPTS-self.submission_attempts
            return result
        current=read_bundle(self.gate)
        if current!=self.files or self.last is None or self.tool.invoke({'snapshot_id':self.sid})!=self.last:
            raise ValueError('No-op feedback requires current executed truth')
        self.current()
        used=self.submission_attempts+1
        data={'profile':PROFILE,'submitted':False,'code':'unchanged_source','snapshot_id':self.sid,
              'bundle_sha256':bundle_hash(current),'source_sha256':file_hashes(current),
              'unchanged_files':sorted(current),'submission_attempt':used,'attempts_remaining':MAX_ATTEMPTS-used,
              'candidate_applied':False,'execution_performed':False,'budget_exhausted':used==MAX_ATTEMPTS}
        self.submission_attempts=used;self.last_submission_feedback=copy.deepcopy(data)
        self.unchanged_rejections.append(copy.deepcopy(data))
        return {'result':data,'current_snapshot_id':self.sid,'allowed_next':self.available(),
                'submissions_remaining':MAX_ATTEMPTS-used,'submission_attempts_used':used,
                'submission_attempts_remaining':MAX_ATTEMPTS-used}


def packet(e):
    if not isinstance(e,NoopEpisode):raise ValueError('No-op profile requires its own episode')
    result,state=base_packet(e)
    if e.submission_attempts!=e.edits+len(e.unchanged_rejections):raise ValueError('Submission accounting differs')
    state.update(submission_policy=PROFILE,submission_attempts_used=e.submission_attempts,
                 submissions_remaining=MAX_ATTEMPTS-e.submission_attempts,
                 submission_attempts_remaining=MAX_ATTEMPTS-e.submission_attempts,
                 unchanged_rejections=len(e.unchanged_rejections),last_submission_feedback=copy.deepcopy(e.last_submission_feedback))
    result['messages'][0]['content']=SYSTEM.replace('No unchanged/partial/extra-path/stale submissions or automatic extra completions.',
        'Partial/extra-path/stale submissions fail closed. Identical files receive unchanged_source feedback and consume one of the two total submission attempts; they are never applied or tested. No attempt or request budget resets.')
    result['messages'][1]['content']=result['messages'][1]['content'].split('\nCURRENT HOST STATE (data):\n')[0]+'\nCURRENT HOST STATE (data):\n'+json.dumps(state,ensure_ascii=False,sort_keys=True,separators=(',',':'))
    if len(json.dumps(result,ensure_ascii=False).encode())>48000:raise ValueError('No-op request wire budget exceeded')
    e.current();return result,state


def completion(e):
    if e.available():return None
    if e.last_submission_feedback is not None:
        e.current()
        if e.last_submission_feedback['budget_exhausted'] is not True:raise ValueError('Invalid rejected terminal')
        return {'origin':PROFILE,'status':'blocked_unchanged_submission','development_passed':False,
                'snapshot_id':e.sid,'submission_attempts':e.submission_attempts,'submissions':e.edits,
                'unchanged_rejections':len(e.unchanged_rejections),'independent_allowed':False}
    return terminal_receipt(e)
