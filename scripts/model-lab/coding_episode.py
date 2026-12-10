"""One-file immutable submissions with mandatory tests, maximum two edits, no shell."""
import json

import qualify_test_execution as backend
from navigation_answer import decode_choice

READ='read_source'
SUBMIT='submit_candidate'
MAX_SOURCE_BYTES=4000


class Episode:
    def __init__(self,controller,tool,label,source):
        self.controller,self.tool,self.label=controller,tool,label
        self.gate=controller.gate(label+'-initial',{backend.task.NAME:source})
        self.sid=tool.add(self.gate);self.source=source;self.read=False;self.last=None;self.edits=0;self.submissions=[];self.development_reports=[]
    def available(self):
        names=[]
        if not self.read:names.append(READ)
        if self.last is None:names.append(backend.NAME)
        if self.read and self.last is not None and self.edits<2 and (not self.last['passed'] or self.edits==0):names.append(SUBMIT)
        return names
    def tools(self):
        definitions={READ:{'name':READ,'description':'Read the complete approved fresh-cache.mjs snapshot.',
            'parameters':{'type':'object','properties':{'snapshot_id':{'type':'string','pattern':'^[a-f0-9]{64}$'}},
                'required':['snapshot_id'],'additionalProperties':False}},
            SUBMIT:{'name':SUBMIT,'description':'Submit complete fresh-cache.mjs source, maximum 4000 UTF-8 bytes and 2000 characters per line, against the exact current parent. No paths or other files.',
                'parameters':{'type':'object','properties':{'parent_snapshot_id':{'type':'string','pattern':'^[a-f0-9]{64}$'},
                    'source':{'type':'string','maxLength':4000}},'required':['parent_snapshot_id','source'],'additionalProperties':False}},
            backend.NAME:backend.tools()[0]['function']}
        return [{'type':'function','function':definitions[n]} for n in self.available()]
    def current(self):
        self.tool.current(self.sid,self.gate)
    def dispatch(self,name,args):
        if name not in self.available():raise ValueError('Action is not allowed in the current episode phase')
        self.current()
        if name in (READ,backend.NAME):
            if args!={'snapshot_id':self.sid}:raise ValueError('Only the current approved snapshot may be addressed')
            if name==READ:
                source=backend.prior.previous.file_bytes(self.gate.cache,backend.task.NAME).decode()
                if source!=self.source:raise ValueError('Current source differs')
                self.read=True;data={'snapshot_id':self.sid,'filename':backend.task.NAME,'source':source,'source_sha256':backend.sha(source.encode())}
            else:
                self.last=self.tool.invoke(args);data=self.last
                if self.edits:self.development_reports.append({'submission':self.edits,'snapshot_id':self.sid,'result':self.last})
        else:
            if (not isinstance(args,dict) or set(args)!={'parent_snapshot_id','source'} or args['parent_snapshot_id']!=self.sid
                    or not isinstance(args['source'],str) or len(args['source'].encode())>MAX_SOURCE_BYTES):
                raise ValueError('Invalid complete-file submission or stale parent')
            source=args['source']
            backend.task.candidate({'choices':[{'finish_reason':'stop','message':{'role':'assistant',
                'content':json.dumps({'files':{backend.task.NAME:source}})}}]})
            if source==self.source:raise ValueError('Unchanged source; no automatic additional completion')
            parent=self.sid;old_gate=self.gate;self.edits+=1
            gate=self.controller.gate(self.label+'-revision-'+str(self.edits),{backend.task.NAME:source})
            try:
                self.tool.current(parent,old_gate);sid=self.tool.add(gate)
            except BaseException:gate.close();raise
            self.sid,self.gate,self.source,self.last,self.read=sid,gate,source,None,True
            data={'submitted':True,'parent_snapshot_id':parent,'snapshot_id':sid,'source_sha256':backend.sha(source.encode()),'changed_files':[backend.task.NAME]}
            self.submissions.append(data)
        self.current()
        return {'result':data,'current_snapshot_id':self.sid,'allowed_next':self.available(),'submissions_remaining':2-self.edits}
    def finish(self,choice):
        if self.available() or self.edits<1 or self.last is None:raise ValueError('Final report before mandatory edit/test completion')
        self.current();decoded,framing=decode_choice(choice);answer=json.loads(decoded['message']['content'])
        expected={'snapshot_id':self.sid,'passed':self.last['passed'],'runtime_failure':self.last['kind']=='runtime_failure','failed_groups':self.last['failed_groups']}
        if type(answer.get('passed')) is not bool or type(answer.get('runtime_failure')) is not bool or answer!=expected:
            raise ValueError('Final report differs from current executed evidence')
        return answer,framing
