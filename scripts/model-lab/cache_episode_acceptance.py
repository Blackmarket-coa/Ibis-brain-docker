"""Independent final sequences withheld from model context and public tool feedback."""
from fresh_cache_task import Verifier as Helpers

GROUPS={'cross_key_generations','late_failure_after_success','identity_compositions'}


class FinalVerifier(Helpers):
    def cross_key_generations(self):
        self.reset();self.start('old-a','A','key');self.start('b','B','key')
        self.invalidate('A','key');self.start('new-a','A','key');self.start('same-b','B','key')
        self.check(len(self.calls())==3,'Invalidation affected another key or reused old work')
        self.settle(0,'detached');self.value('old-a','detached')
        self.check(self.read('A','key')=={'present':False},'Detached result published')
        self.settle(1,'b-value');self.value('b','b-value');self.value('same-b','b-value')
        self.settle(2,fail=True);self.check(self.wait('new-a')[0]['ok'] is False,'Failure swallowed')
        self.check(self.read('B','key')=={'present':True,'value':'b-value'},'Other key cache changed')
        self.start('retry-a','A','key');self.settle(3,'');self.value('retry-a','')
        self.check(self.read('A','key')=={'present':True,'value':''},'Empty value lost after retry')
    def late_failure_after_success(self):
        self.reset();self.start('old');self.invalidate();self.start('middle')
        self.settle(1,'middle');self.value('middle','middle');self.start('new')
        self.settle(0,fail=True);self.check(self.wait('old')[0]['ok'] is False,'Detached rejection changed')
        self.check(self.read()=={'present':True,'value':'middle'},'Old failure erased successful value')
        self.start('same-new');self.check(len(self.calls())==3,'Old failure removed newer pending work')
        self.settle(2,'new');self.value('new','new');self.value('same-new','new')
        self.check(self.read()['value']=='new','Newest result absent')
    def identity_compositions(self):
        self.reset()
        pairs=[('Owner','id'),('owner','id'),('o\x00x','y'),('o','x\x00y'),('o::x','y'),('o','::x:y'),
            ('o%3Ax','y'),('o:x','y'),('é',' n'),('e\u0301',' n'),('\towner','id'),('owner\t','id')]
        for i,(owner,name) in enumerate(pairs):
            self.start(str(i),owner,name);self.settle(i,'value-'+str(i));self.value(str(i),'value-'+str(i))
        for i,(owner,name) in enumerate(pairs):self.check(self.read(owner,name)=={'present':True,'value':'value-'+str(i)},'Meaningful tuple components merged')
    def run(self):
        groups=[]
        for name in sorted(GROUPS):
            try:getattr(self,name)();groups.append({'name':name,'passed':True})
            except AssertionError as error:groups.append({'name':name,'passed':False,'error':str(error)[:250]})
        return {'passed':all(g['passed'] for g in groups),'groups':groups,'assertions':self.assertions}


def complete(report):
    groups=report.get('groups',[])
    if (type(report.get('runtime_exit')) is not int or report['runtime_exit']!=0 or report.get('runtime_error')
            or type(report.get('assertions')) is not int or report['assertions']<=0 or not isinstance(groups,list)
            or len(groups)!=3 or any(not isinstance(g,dict) or type(g.get('passed')) is not bool for g in groups)
            or {g.get('name') for g in groups}!=GROUPS or type(report.get('passed')) is not bool
            or report['passed']!=all(g['passed'] for g in groups)):
        raise ValueError('Incomplete independent acceptance report')
    return report['passed']
