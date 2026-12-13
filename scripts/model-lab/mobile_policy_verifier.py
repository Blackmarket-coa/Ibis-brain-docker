"""Host-only assertions over candidate observations. Never mount this file in the runtime."""
import random
import mobile_policy_task as task

class Verifier:
    def __init__(self,p,private=False):self.p=p;self.private=private;self.assertions=0
    def check(self,ok,message):
        self.assertions+=1
        if not ok:raise AssertionError(message)
    def call(self,**args):
        try:r=self.p.call('run',**args)
        except AssertionError:raise ValueError('Multi-file adapter rejected a fixed observation') from None
        if (not isinstance(r,dict) or type(r.get('returned')) is not bool or type(r.get('status')) is not int
                or not isinstance(r.get('files'),dict) or set(r['files'])!={task.GRADLE,task.PBX}
                or not isinstance(r.get('reads'),list) or not isinstance(r.get('writes'),list) or not isinstance(r.get('logs'),list)):
            raise ValueError('Incomplete multi-file runtime observation')
        if args.get('action')!='cli':self.check(r['writes']==[],'Import or pure helper modified native inputs')
        return r
    def value(self,method,value=None,valid=True,expected=None,shape='plain'):
        r=self.call(action='value',method=method,value=value,shape=shape)
        self.check(r['returned'] is valid,'Primitive validation accepted/rejected the wrong value')
        if valid:
            self.check(type(r.get('value')) is type(expected) and r['value']==expected,'Parsed value/type differs')
    def cli(self,args,ok=True,gradle=None,pbx=None,helper_fault=False,before_io=False):
        params={'action':'cli','args':args,'helper_fault':helper_fault}
        if gradle is not None:params['gradle']=gradle
        if pbx is not None:params['pbx']=pbx
        r=self.call(**params)
        self.check(r['status']==(0 if ok else 2 if not args else 1),'CLI exit status differs')
        if before_io:self.check(r['reads']==[],'Invalid arguments read native inputs')
        if not ok:self.check(r['writes']==[],'Validation failure modified native inputs')
        else:
            self.check(r['writes']==[task.GRADLE,task.PBX],'Native write order/count differs')
        return r
    def version_types(self):
        for v in ('1.2.3','0.00.003','999999999999999999999.1.0'):self.value('parseVersion',v,expected=v)
        for v in ('','1.2','1.2.3\n',' 1.2.3','1.2.3-beta','١.2.3',1,None,True,[],{}):self.value('parseVersion',v,False)
        for shape in ('boxed','coercible','undefined'):self.value('parseVersion','1.2.3',False,shape=shape)
    def build_bounds(self):
        for v,n in ((1,1),('0007',7),(task.MAX,task.MAX),(str(task.MAX),task.MAX)):self.value('parseBuild',v,expected=n)
        for v in (0,-1,1.5,'','0','1e3','+1','1.0',' 7','7\n','9'*400,task.MAX+1,str(task.MAX+1),True,None,[],{}):self.value('parseBuild',v,False)
        for shape in ('boxed','coercible','undefined','nan','infinity'):self.value('parseBuild','7',False,shape=shape)
    def wiring(self):
        r=self.call(action='wire');self.check(r['returned'] and r['value']=={'version':True,'build':True,'args':True},'Updater exports are not wired to the policy module')
        r=self.cli(['1.2.3','6'],False,helper_fault=True,before_io=True)
        self.check(any('BMC_HELPER_WIRE' in line for line in r['logs']),'CLI bypassed the shared policy')
    def cli_success(self):
        r=self.cli(['1.2.3','0006']);self.check('versionName "1.2.3"' in r['files'][task.GRADLE] and 'versionCode 6' in r['files'][task.GRADLE],'Android version differs')
        self.check(r['files'][task.PBX].count('MARKETING_VERSION = 1.2.3;')==2 and r['files'][task.PBX].count('CURRENT_PROJECT_VERSION = 6;')==2,'Not every iOS configuration changed')
    def cli_validation(self):
        for args in ([],['1.2.3'],['1.2.3','6','extra'],['1.2.3','6','--unknown'],['1.2.3','6','--allow-same-build','--allow-same-build'],['bad','6'],['1.2.3','9'*100]):self.cli(args,False,before_io=True)
        r=self.call(action='args',value=['1.2.3','0006','--allow-same-build'])
        self.check(r['returned'] and r['value']=={'version':'1.2.3','build':6,'allowSame':True},'Shared parseArgs result differs')
        for value in (None,{},'1.2.3 6',[1,2],['1.2.3',6]):
            r=self.call(action='args',value=value);self.check(not r['returned'],'parseArgs coerced argv types')
    def monotonicity(self):
        self.cli(['1.2.3','4'],False);self.cli(['1.2.3','4','--allow-same-build'],False);self.cli(['1.2.3','5'],False)
        for args in (['--allow-same-build','1.2.3','5'],['1.2.3','--allow-same-build','5'],['1.2.3','5','--allow-same-build']):self.cli(args)
    def no_write_on_failure(self):
        for gradle,pbx in (('versionName "1.0.0"\n',None),(None,'MARKETING_VERSION = 1.0.0;\n'),('versionName "1.0.0"\nversionCode 5\nversionCode 5\n',None)):
            r=self.cli(['1.2.3','6'],False,gradle,pbx)
            if gradle is not None:self.check(r['files'][task.GRADLE]==gradle,'Failed rewrite changed Android content')
            if pbx is not None:self.check(r['files'][task.PBX]==pbx,'Failed rewrite changed iOS content')
    def rewrite_preservation(self):
        for method,text in (('bumpGradle','// keep\r\nversionName "1.0.0"\r\nversionCode 5\r\n'),('bumpPbxproj','// keep\r\nMARKETING_VERSION = 1.0.0;\r\nCURRENT_PROJECT_VERSION = 5;\r\n')):
            r=self.call(action='rewrite',method=method,text=text,version='2.3.4',build=9)
            expected=text.replace('1.0.0','2.3.4').replace(' 5',' 9')
            self.check(r['returned'] and r['value']==expected,'Unrelated text or native rewrite differs')
        r=self.call(action='read_current',text='versionName "3.4.5"\nversionCode 17\n');self.check(r['returned'] and r['value']=={'version':'3.4.5','build':17},'Existing readCurrent export differs')
    def generated_values(self):
        rng=random.Random(99137)
        for _ in range(20):
            n=rng.randrange(1,task.MAX);self.value('parseBuild',str(n),expected=n)
            v='.'.join(str(rng.randrange(10000)).zfill(5) for _ in range(3));self.value('parseVersion',v,expected=v)
        for shape in ('boxed','coercible'):self.value('parseVersion','4.5.6',False,shape=shape)
        for n in (task.MAX+17,task.MAX+9999):self.value('parseBuild',str(n),False)
    def config_matrix(self):
        for count in (1,3,5):
            pbx='// untouched\n'+('  MARKETING_VERSION = 1.0.0;\n  CURRENT_PROJECT_VERSION = 5;\n'*count)
            r=self.cli(['7.8.9','12'],pbx=pbx)
            self.check(r['files'][task.PBX]==pbx.replace('1.0.0','7.8.9').replace(' = 5;',' = 12;'),'iOS configuration matrix differs')
        self.cli(['7.8.9','12'],False,pbx='CURRENT_PROJECT_VERSION = 5;\n')
    def cli_boundaries(self):
        for args in (['1.2.3','6','--'],['--other','1.2.3','6'],['1.2.3','6','7'],['1.2.3','-7'],['1.2.3','6.0'],['1.2.3','6','--allow-same-build=false'],['1.2.3','6','--unknown']):self.cli(args,False,before_io=True)
        for current in (0,99):
            gradle=f'versionName "0.0.1"\nversionCode {current}\n'
            self.cli(['0.01.002',str(current+1)],gradle=gradle)
    def run(self):
        groups=[]
        for name in sorted(task.PRIVATE_GROUPS if self.private else task.GROUPS):
            try:getattr(self,name)();groups.append({'name':name,'passed':True})
            except AssertionError as e:groups.append({'name':name,'passed':False,'error':str(e)[:250]})
        return {'passed':all(g['passed'] for g in groups),'assertions':self.assertions,'groups':groups}
