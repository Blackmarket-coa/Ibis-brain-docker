"""Fresh graph-planning family. Host contract/oracles never enter candidate containers."""
import heapq
import itertools
import random

NAME='fresh-plan.mjs'
CONTRACT='''Repair fresh-plan.mjs. Export synchronous function planTasks(tasks).
Input is JSON-compatible. tasks must be an array of at most 64 records. Each record must be a
non-null non-array object with exactly the own keys id and requires. id must be a nonempty
primitive string. requires must be an array of at most 64 nonempty primitive strings.
All IDs are meaningful exactly as supplied, including Unicode, whitespace and object-like names;
no coercion, normalization or case folding. IDs must be unique. Every required ID must occur in
tasks; repeated references to the same prerequisite count once. Self-dependencies and any cycles
are invalid. Throw an Error for every invalid input or cycle; never return a partial plan.
Return a fresh array containing each task ID exactly once. At each step select, from all tasks
whose prerequisites have already been emitted, the task appearing earliest in the original
input array. Do not alphabetize or merely preserve initial ready-queue insertion order.
Empty input returns a fresh empty array. Calls must not modify input records, arrays or dependency
arrays, including on rejection; later calls and returned-array mutations must not affect each other.
Runtime: standard JavaScript primitives, Array, Object, Map, Set and JSON; no imports, I/O, process,
global access, timers, eval, dynamic loading, external dependencies, test or reference access.
'''
BASELINE='''export function planTasks(tasks) {
  return tasks.map(task => task.id);
}
'''
REFERENCE='''export function planTasks(tasks) {
  const key = id => id;
  if (!Array.isArray(tasks) || tasks.length > 64) throw new Error('invalid tasks');
  const known = new Set();
  for (const t of tasks) {
    if (!t || typeof t !== 'object' || Array.isArray(t) ||
        Object.keys(t).length !== 2 || !Object.hasOwn(t, 'id') || !Object.hasOwn(t, 'requires') ||
        typeof t.id !== 'string' || t.id === '' || !Array.isArray(t.requires) || t.requires.length > 64 ||
        t.requires.some(id => typeof id !== 'string' || id === '') || known.has(key(t.id))) {
      throw new Error('invalid task');
    }
    known.add(key(t.id));
  }
  for (const t of tasks) {
    if (t.requires.some(id => !known.has(key(id)))) throw new Error('unknown prerequisite');
  }
  const done = new Set();
  const out = [];
  while (out.length < tasks.length) {
    const next = tasks.find(t => !done.has(key(t.id)) && t.requires.every(id => done.has(key(id))));
    if (!next) throw new Error('cycle');
    done.add(key(next.id));
    out.push(next.id);
  }
  return out;
}
'''
MUTATIONS={
 'lexical-ties':REFERENCE.replace('const next = tasks.find', 'const next = [...tasks].sort((a, b) => a.id < b.id ? -1 : 1).find'),
 'duplicate-deps':REFERENCE.replace('const known = new Set();', "const known = new Set();\n  for (const t of tasks) if (t && Array.isArray(t.requires) && new Set(t.requires).size !== t.requires.length) throw new Error('duplicate dependency');"),
 'partial-cycle':REFERENCE.replace("if (!next) throw new Error('cycle');",'if (!next) return out;'),
 'case-fold':REFERENCE.replace('const key = id => id;', 'const key = id => id.toLowerCase();'),
 'mutate-input':REFERENCE.replace('const done = new Set();','tasks.reverse();\n  const done = new Set();'),
}
GROUPS={'validation','identity','stable_ready_order','dependencies','duplicate_dependencies','cycles','nonmutation','fresh_results','generated_dags'}
PRIVATE_GROUPS={'exhaustive_small_graphs','boundaries_and_names','error_recovery'}


def complete(report,private=False):
    wanted=PRIVATE_GROUPS if private else GROUPS;groups=report.get('groups')
    if (type(report.get('runtime_exit')) is not int or report['runtime_exit']!=0 or report.get('runtime_error')
            or type(report.get('assertions')) is not int or report['assertions']<1 or not isinstance(groups,list)
            or len(groups)!=len(wanted) or any(not isinstance(g,dict) or type(g.get('passed')) is not bool for g in groups)
            or {g.get('name') for g in groups}!=wanted or type(report.get('passed')) is not bool
            or report['passed']!=all(g['passed'] for g in groups)):
        raise ValueError('Incomplete graph planner host report')
    return report['passed']


def graph(ids,dependencies=None):
    dependencies=dependencies or {}
    return [{'id':name,'requires':dependencies.get(name,[])} for name in ids]


def oracle(tasks):
    # Host indegrees and a priority heap; independent of candidate JS repeated scanning.
    indices={t['id']:i for i,t in enumerate(tasks)};edges=[[] for _ in tasks];degree=[]
    for i,t in enumerate(tasks):
        deps=set(t['requires']);degree.append(len(deps))
        for dep in deps:edges[indices[dep]].append(i)
    ready=[i for i,n in enumerate(degree) if n==0];heapq.heapify(ready);result=[]
    while ready:
        i=heapq.heappop(ready);result.append(tasks[i]['id'])
        for j in edges[i]:
            degree[j]-=1
            if degree[j]==0:heapq.heappush(ready,j)
    if len(result)!=len(tasks):raise ValueError('cycle')
    return result


def exhaustive(tasks):
    # Independent private specification: first valid permutation in original-index order.
    for order in itertools.permutations(range(len(tasks))):
        placed=set();valid=True
        for i in order:
            if not set(tasks[i]['requires'])<=placed:valid=False;break
            placed.add(tasks[i]['id'])
        if valid:return [tasks[i]['id'] for i in order]
    raise ValueError('cycle')


class Verifier:
    def __init__(self,p,private=False):self.p=p;self.private=private;self.assertions=0
    def check(self,ok,message):
        self.assertions+=1
        if not ok:raise AssertionError(message)
    def case(self,tasks,expected=None,invalid=False,fresh=False):
        r=self.p.call('plan',tasks=tasks,fresh=fresh)
        self.check(isinstance(r,dict) and type(r.get('threw')) is bool,'Invalid planner observation')
        self.check(r.get('unchanged') is True,'Planner modified input')
        if invalid:self.check(r['threw'],'Invalid graph did not reject')
        else:
            self.check(not r['threw'] and r.get('value')==(oracle(tasks) if expected is None else expected),'Plan violates stable prerequisite order')
            if fresh:self.check(r.get('fresh') is True,'Returned arrays share state')
    def validation(self):
        for bad in (None,False,1,'tasks',{},[None],[[]],[{}],[{'id':'a'}],[{'id':'a','requires':[],'extra':1}],
                    [{'id':'','requires':[]}],[{'id':1,'requires':[]}],[{'id':'a','requires':None}],
                    [{'id':'a','requires':['']}],[{'id':'a','requires':[1]}],graph(['a','a']),graph(['a'],{'a':['missing']})):
            self.case(bad,invalid=True)
        self.case(graph([str(i) for i in range(65)]),invalid=True)
        self.case(graph(['a','b'],{'b':['a']*65}),invalid=True)
    def identity(self):
        names=['__proto__','constructor','toString','A','a',' x','x ','é','e\u0301','o\x00n','🚀']
        self.case(graph(names));self.case(graph(names,{'__proto__':['constructor'],'A':['a']}))
    def stable_ready_order(self):
        self.case(graph(['z','a','b']));self.case(graph(['a','b','c'],{'a':['b']}),['b','a','c'])
        self.case(graph(['a','b','c','d'],{'a':['c'],'b':['d']}),['c','a','d','b'])
    def dependencies(self):
        self.case([]);self.case(graph(['c','b','a'],{'c':['b'],'b':['a']}))
        self.case(graph(['join','left','right','root'],{'join':['left','right'],'left':['root'],'right':['root']}))
    def duplicate_dependencies(self):self.case(graph(['b','a'],{'b':['a','a','a']}))
    def cycles(self):
        for tasks in (graph(['a'],{'a':['a']}),graph(['free','a','b'],{'a':['b'],'b':['a']}),graph(['a','b','c'],{'a':['b'],'b':['c'],'c':['a']})):
            self.case(tasks,invalid=True)
    def nonmutation(self):
        self.case(graph(['a','b','c'],{'a':['c','b'],'b':['c']}));self.case(graph(['b','a'],{'b':['unknown']}),invalid=True)
    def fresh_results(self):
        self.case([],fresh=True);self.case(graph(['b','a'],{'b':['a']}),fresh=True);self.case(graph(['b','a'],{'b':['a']}),fresh=True)
    def generated_dags(self):
        rng=random.Random(9501)
        for n in range(1,8):
            for _ in range(5):
                names=[f'n{i}' for i in range(n)];deps={names[i]:[names[j] for j in range(i) if rng.randrange(3)==0] for i in range(n)}
                rng.shuffle(names);self.case(graph(names,deps))
    def exhaustive_small_graphs(self):
        # Enumerate every directed graph on three labelled nodes, including cycles.
        names=['c','a','b'];edges=[(a,b) for a in names for b in names if a!=b]
        for mask in range(1<<len(edges)):
            deps={name:[] for name in names}
            for i,(a,b) in enumerate(edges):
                if mask&(1<<i):deps[a].append(b)
            tasks=graph(names,deps)
            try:expected=exhaustive(tasks)
            except ValueError:self.case(tasks,invalid=True)
            else:self.case(tasks,expected)
    def boundaries_and_names(self):
        names=['__proto__','constructor','toString','\x00','é','e\u0301',' a','a ','A','a']+[str(i) for i in range(54)]
        self.case(graph(list(reversed(names)),{names[i]:[names[i-1]] for i in range(1,64)}),names)
        self.case(graph(['leaf','root'],{'leaf':['root']*64}),['root','leaf'])
    def error_recovery(self):
        for _ in range(3):
            self.case(graph(['free','x','y'],{'x':['y'],'y':['x']}),invalid=True)
            self.case(graph(['later','first'],{'later':['first']}),['first','later'],fresh=True)
            self.case(graph(['first','later']),['first','later'],fresh=True)
    def run(self):
        groups=[]
        for name in sorted(PRIVATE_GROUPS if self.private else GROUPS):
            try:getattr(self,name)();groups.append({'name':name,'passed':True})
            except AssertionError as error:groups.append({'name':name,'passed':False,'error':str(error)[:250]})
        return {'passed':all(g['passed'] for g in groups),'groups':groups,'assertions':self.assertions}
