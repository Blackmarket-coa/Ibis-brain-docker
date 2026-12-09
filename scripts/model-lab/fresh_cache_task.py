"""Fresh related-family transfer task. Oracle and reference never enter model requests."""
import json
import re
from reservation_contracts import answer

NAME = 'fresh-cache.mjs'
CONTRACT = '''Repair fresh-cache.mjs. Export class FreshCache with constructor(load), read(owner, name),
invalidate(owner, name), and refresh(owner, name). The supplied load(owner, name) is trusted and
returns a promise for a primitive string, or rejects. No I/O or dependencies are needed.
Owner and name must be nonempty primitive strings; no coercion, trimming or normalization.
All characters are meaningful. Distinct ordered pairs must be independent.
read returns the last successfully published string, or undefined when absent; it never loads.
Every refresh after a previous refresh has settled starts a new load, even if cached. Concurrent
refresh calls for the exact same pair coalesce into one load and settle to that load's value
or rejection. Different pairs are independent. A pending refresh leaves any cached value visible.
A rejection leaves the cached value unchanged and permits a later refresh to retry.
invalidate removes the cached value and detaches any pending refresh for that pair. It does
not cancel existing callers: they still receive their original result or rejection. A refresh
after invalidation must start a new load. A detached old load must never publish a stale result,
remove a newer pending operation, or otherwise affect the new generation, regardless of the
order of resolution or rejection. Repeated invalidations obey the same rules.
Validate owner/name for all three methods before any mutation or loader call. Constructor load
is trusted. Preserve exports/API. Return JSON only: {"files":{"fresh-cache.mjs":"complete source"}}.
Runtime: standard JavaScript primitives, Map, Promise and JSON; no imports, process/global access,
TextDecoder, timers, dynamic loading, eval, I/O, dependencies or test access. No tests in output.
'''
BASELINE = '''export class FreshCache {
  constructor(load) { this.load = load; this.values = new Map(); }
  read(owner, name) { return this.values.get(owner + ':' + name); }
  invalidate(owner, name) { this.values.delete(owner + ':' + name); }
  async refresh(owner, name) {
    const value = await this.load(owner, name);
    this.values.set(owner + ':' + name, value);
    return value;
  }
}
'''
REFERENCE = '''function identity(owner, name) {
  if (typeof owner !== 'string' || owner === '' || typeof name !== 'string' || name === '') {
    throw new TypeError('invalid identity');
  }
  return JSON.stringify([owner, name]);
}
export class FreshCache {
  constructor(load) { this.load = load; this.entries = new Map(); }
  read(owner, name) { return this.entries.get(identity(owner, name))?.value; }
  invalidate(owner, name) { this.entries.delete(identity(owner, name)); }
  refresh(owner, name) {
    const key = identity(owner, name);
    let entry = this.entries.get(key);
    if (!entry) { entry = { value: undefined, pending: null }; this.entries.set(key, entry); }
    if (entry.pending) return entry.pending;
    const promise = Promise.resolve().then(() => this.load(owner, name)).then(value => {
      if (this.entries.get(key) === entry) entry.value = value;
      return value;
    }).finally(() => { if (entry.pending === promise) entry.pending = null; });
    entry.pending = promise;
    return promise;
  }
}
'''
MUTATIONS = {
 'nul-key': REFERENCE.replace('return JSON.stringify([owner, name]);', "return '\\x00' + owner + '\\x00' + name;"),
 'stale-publish': REFERENCE.replace('if (this.entries.get(key) === entry) entry.value = value;',
     'this.entries.set(key, { value, pending: null });'),
 'old-cleanup': REFERENCE.replace('if (entry.pending === promise) entry.pending = null;',
     'const current = this.entries.get(key); if (current) current.pending = null;'),
 'no-coalesce': REFERENCE.replace('if (entry.pending) return entry.pending;', ''),
}
GROUPS = {'validation','basic_refresh','coalescing','identity','failure_retry',
          'invalidate_pending','late_cleanup','repeated_invalidation'}


def candidate(response):
    value = answer(response)
    if not isinstance(value, dict) or set(value) != {'files'} or not isinstance(value['files'], dict) or set(value['files']) != {NAME}:
        raise ValueError('Expected exactly the approved cache source')
    text = value['files'][NAME]
    if (not isinstance(text,str) or not text.strip() or len(text.encode()) > 16000
            or any(ord(c)<32 and c not in '\n\r\t' for c in text)
            or any(len(line)>2000 for line in text.splitlines())
            or re.search(r'\b(?:import|process|globalThis|global|require|eval|Function|WebAssembly|console)\b',text)):
        raise ValueError('Cache source exceeds the declared runtime/scope')
    return {NAME:text}


def complete(report):
    groups = report.get('groups',[])
    if (type(report.get('runtime_exit')) is not int or report['runtime_exit'] != 0
            or report.get('runtime_error') or type(report.get('assertions')) is not int or report['assertions'] <= 0
            or not isinstance(groups,list) or len(groups)!=len(GROUPS)
            or any(not isinstance(g,dict) or type(g.get('passed')) is not bool for g in groups)
            or {g.get('name') for g in groups} != GROUPS or type(report.get('passed')) is not bool
            or report['passed'] != all(g['passed'] for g in groups)):
        raise ValueError('Incomplete cache verification report')
    return report['passed']


class Verifier:
    def __init__(self,p): self.p=p; self.assertions=0
    def check(self,condition,message):
        self.assertions+=1
        if not condition: raise AssertionError(message)
    def reset(self): self.p.call('reset')
    def start(self,job,owner='o',name='n'): self.p.call('start',job=job,owner=owner,name=name)
    def settle(self,number,value='value',fail=False): self.p.call('settle',number=number,value=value,fail=fail)
    def read(self,owner='o',name='n'): return self.p.call('read',owner=owner,name=name)
    def invalidate(self,owner='o',name='n'): self.p.call('invalidate',owner=owner,name=name)
    def wait(self,*jobs): return self.p.call('wait',jobs=list(jobs))
    def calls(self): return self.p.call('calls')
    def value(self,job,value): self.check(self.wait(job)==[{'ok':True,'value':value}],'Caller result differs')
    def validation(self):
        for field in ('owner','name'):
            for bad in ('',None,0,False,[],{}):
                self.reset();args={'owner':'o','name':'n',field:bad}
                for op in ('read','invalidate'): self.p.call(op,expect_error=True,**args);self.assertions+=1
                self.p.call('start',job='bad',**args)
                self.check(self.wait('bad')[0]['ok'] is False,'Invalid refresh accepted')
                self.check(self.calls()==[],'Invalid identity called loader')
    def basic_refresh(self):
        self.reset();self.check(self.read()=={'present':False},'Unexpected cached value')
        self.start('a');self.settle(0,'first');self.value('a','first')
        self.check(self.read()=={'present':True,'value':'first'},'Success not published')
        self.start('b');self.check(len(self.calls())==2,'Settled cache suppressed refresh')
        self.check(self.read()=={'present':True,'value':'first'},'Pending load removed cached value')
        self.settle(1,'second');self.value('b','second');self.check(self.read()['value']=='second','New value absent')
        self.start('empty');self.settle(2,'');self.value('empty','')
        self.check(self.read()=={'present':True,'value':''},'Empty cached string confused with absence')
        self.invalidate();self.check(self.read()=={'present':False},'Invalidation retained value')
    def coalescing(self):
        self.reset()
        for i in range(8): self.start(str(i))
        self.check(len(self.calls())==1,'Concurrent refreshes did not coalesce')
        self.settle(0,'shared')
        self.check(all(r=={'ok':True,'value':'shared'} for r in self.wait(*map(str,range(8)))),'Duplicate callers differ')
    def identity(self):
        self.reset()
        pairs=[('a:b','c'),('a','b:c'),('a\x00b','c'),('a','b\x00c'),('a%3Ab','c'),
               ('o','n'),(' o','n'),('o','n '),('é','x'),('e\u0301','x'),('🚀','\t'),('\ud800','\nname')]
        for i,(owner,name) in enumerate(pairs):
            self.start(str(i),owner,name);self.settle(i,str(i));self.value(str(i),str(i))
        self.check(len(self.calls())==len(pairs),'Independent tuples shared pending work')
        for i,(owner,name) in enumerate(pairs): self.check(self.read(owner,name)=={'present':True,'value':str(i)},'Distinct tuples collide')
    def failure_retry(self):
        self.reset();self.start('a');self.settle(0,'old');self.value('a','old')
        self.start('b');self.start('c');self.check(len(self.calls())==2,'Failed pending generation not shared')
        self.settle(1,fail=True)
        self.check(all(r['ok'] is False for r in self.wait('b','c')),'Loader rejection swallowed')
        self.check(self.read()=={'present':True,'value':'old'},'Failure changed cached value')
        self.start('d');self.check(len(self.calls())==3,'Failure poisoned retry')
        self.settle(2,'retry');self.value('d','retry');self.check(self.read()['value']=='retry','Retry did not publish')
    def invalidate_pending(self):
        self.reset();self.start('old');self.invalidate();self.start('new')
        self.check(len(self.calls())==2,'Invalidation failed to detach pending load')
        self.settle(0,'stale');self.value('old','stale')
        self.check(self.read()=={'present':False},'Detached load published stale value')
        self.settle(1,'current');self.value('new','current');self.check(self.read()['value']=='current','New generation did not publish')
    def late_cleanup(self):
        for fail in (False,True):
            self.reset();self.start('old');self.invalidate();self.start('new')
            self.check(len(self.calls())==2,'New generation missing')
            self.settle(0,'stale',fail);self.wait('old');self.start('duplicate')
            self.check(len(self.calls())==2,'Detached completion removed newer pending work')
            self.settle(1,'current');self.value('new','current');self.value('duplicate','current')
            self.check(self.read()['value']=='current','Late completion changed current value')
    def repeated_invalidation(self):
        self.reset();self.start('one');self.invalidate();self.start('two');self.invalidate();self.start('three')
        self.check(len(self.calls())==3,'Repeated invalidation reused stale generation')
        self.settle(2,'current');self.value('three','current')
        self.settle(1,'middle');self.value('two','middle');self.settle(0,'oldest');self.value('one','oldest')
        self.check(self.read()=={'present':True,'value':'current'},'Late old result replaced current generation')
    def run(self):
        groups=[]
        for name in sorted(GROUPS):
            try:getattr(self,name)();groups.append({'name':name,'passed':True})
            except AssertionError as error:groups.append({'name':name,'passed':False,'error':str(error)[:250]})
        return {'passed':all(g['passed'] for g in groups),'groups':groups,'assertions':self.assertions}
