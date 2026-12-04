"""CODER-62 saved-byte audit. No source repair, inference or production runtime change."""
import json
from pathlib import Path

import form_task as task
import form_verifier as verifier
import qualify_fresh_form as trial
import qualify_sampling_comparison as reuse
import reservation_contracts as contracts
from source_gate import sha

PROBES = [
    {'name':'empty_pair','text':'='},
    {'name':'first_equals','text':'a=b=c'},
    {'name':'duplicate_order','text':'a=1&a=2'},
    {'name':'valid_utf8','text':'a=%E2%82%AC'},
    {'name':'invalid_utf8','text':'a=%C0%AF'},
    {'name':'empty_segment','text':'a=1&&b=2'},
    {'name':'raw_lf','text':'a=\n'},
    {'name':'raw_nul','text':'a=\x00'},
    {'name':'raw_unicode','text':'a=漢'},
]


def saved_trial(base, path):
    root = path.parent
    if path.name != 'manifest.json' or not root.is_relative_to(base/'coder-tools'):
        raise ValueError('Expected a saved coder-tools trial')
    raw = reuse.read_artifact(root, 'manifest.json'); value = json.loads(raw)
    expected = {'experiment':'CODER-61','passed':False,'models_evaluated':True,'owned_containers_cleaned':True,
        'worker_connected':False,'automatic_coding_enabled':False,'first_attempt_development_passed':False,
        'repair_used':True,'author_generations_started':2,'review_generations_started':1,
        'error':'CSV review is incomplete or not source-grounded'}
    if any(type(value.get(k)) is not type(v) or value.get(k) != v for k,v in expected.items()):
        raise ValueError('Expected the owner-observed failed CODER-61 result')
    if value.get('holdout') or value.get('review') or any(value.get(k) for k in ('cleanup_error','guard_error')):
        raise ValueError('Unexpected saved holdout/review/cleanup outcome')
    bound = {'manifest.json':sha(raw)}
    def read(name):
        data = reuse.read_artifact(root, name)
        if sha(data) != value.get('files', {}).get(name): raise ValueError('Saved trial changed: '+name)
        bound[name] = sha(data)
        return data
    data = json.loads(read('cases/dev.json'))
    if data.get('split') != 'dev' or data != verifier.bundle(data.get('seed'),'dev'):
        raise ValueError('Saved form development data differs')
    if sorted(verifier.input_ids(data)) != value.get('dataset_ids',{}).get('dev'):
        raise ValueError('Saved form inputs differ')
    sources = {}; usage = {}
    if len(value.get('attempts',[])) != 2: raise ValueError('Expected exactly two saved attempts')
    for number in (1,2):
        label = 'candidate-'+str(number)
        source = {n:read(label+'/source/'+n).decode() for n in sorted(task.BASELINE)}
        contracts.candidate({'choices':[{'finish_reason':'stop','message':{'role':'assistant','content':json.dumps({'files':source})}}]})
        if any(source[n] != task.BASELINE[n] for n in ('inventory.mjs','reservations.mjs')):
            raise ValueError('Saved read-only module changed')
        report = json.loads(read(label+'/host-verification.json'))
        attempt = value['attempts'][number-1]
        if attempt.get('number') != number or attempt.get('development') != report or task.validate_report(report):
            raise ValueError('Saved development report differs')
        if {g['name'] for g in report['groups'] if g['passed']} != {'validation'}:
            raise ValueError('Expected the owner-observed 1/8 validation-only result')
        sources[label] = source
        response = json.loads(read('author-'+str(number)+'/state/response.json'))
        choices = response.get('choices') or []
        if len(choices)!=1 or choices[0].get('finish_reason')!='stop': raise ValueError('Saved author was incomplete')
        usage['author-'+str(number)] = response.get('usage')
    scripts = Path(__file__).resolve().parent
    for name in ('form_task.py','form_verifier.py','form_runtime.py','csv_runtime.py','csv-runtime/worker.mjs'):
        if sha(read('harness/'+name)) != sha((scripts/name).read_bytes()):
            raise ValueError('Historical implementation differs: '+name)
    response = json.loads(read('review/response.json')); review = contracts.answer(response)
    if (not isinstance(review,dict) or set(review)!={'disposition','quote','comment','limitations'}
            or review.get('disposition')!='needs_changes'
            or not isinstance(review.get('quote'),str) or not 5<=len(review['quote'])<=1000
            or any(not isinstance(review.get(k),str) or not 5<=len(review[k])<=1500 for k in ('comment','limitations'))):
        raise ValueError('Review rejection is not limited to the observed quote binding')
    quote = review['quote']
    if quote in sources['candidate-2']['keys.mjs'] or quote not in task.CONTRACT:
        raise ValueError('Expected the saved contract quote rather than candidate source')
    try: task.validate_review(response,sources['candidate-2'])
    except ValueError: pass
    else: raise ValueError('Historical review rejection did not reproduce')
    usage['review'] = response.get('usage')
    return sources,data,{'path':str(path),'sha256':sha(raw),'files':bound}, {
        'saved_review':review,'quote_matches_candidate':False,'quote_matches_contract':True,
        'review_structure_lengths_valid':True,'usage':usage,
        'review_limitation':'Source quotation is invalid; a needs_changes label does not validate the explanation.'}


def unchanged(binding):
    root = Path(binding['path']).parent
    for name,digest in binding['files'].items():
        if sha(reuse.read_artifact(root,name)) != digest: raise ValueError('Original CODER-61 evidence changed')


def diagnostic_worker(original):
    """Only diagnostic contexts expose TextDecoder; historical worker stays unchanged."""
    anchor = 'const context = createContext({}, { codeGeneration: { strings: false, wasm: false } });'
    if original.count(anchor)!=1: raise ValueError('Qualified context initializer differs')
    replacement = '''import { TextDecoder } from 'node:util';
const before = createContext({}, { codeGeneration: { strings: false, wasm: false } });
const context = createContext({ TextDecoder }, { codeGeneration: { strings: false, wasm: false } });
const inspectCaps = new Script(`({TextDecoder:typeof TextDecoder,Uint8Array:typeof Uint8Array,decodeURIComponent:typeof decodeURIComponent})`);
const absentError = new Script(`(() => {try {new TextDecoder();return null;}catch(e){return e.name;}})()`);
console.error('BMC_FORM_CAPS ' + JSON.stringify({before:inspectCaps.runInContext(before,{timeout:250}),after:inspectCaps.runInContext(context,{timeout:250}),missingDecoderError:absentError.runInContext(before,{timeout:250})}));'''
    worker = original.replace(anchor,replacement)
    # Probe only after the ordinary verifier finishes, never before graded operations.
    worker += '\nconst auditProbes = '+json.dumps(PROBES,ensure_ascii=True)+';\n'
    worker += '''lines.on('close', () => {
  if (process.exitCode) return;
  for (const probe of auditProbes) {
    const packet = {op:'parse',text:probe.text};
    try {
      const result = new Script('__bmcDispatch('+JSON.stringify(packet)+')').runInContext(context,{timeout:250});
      console.error('BMC_FORM_PROBE '+JSON.stringify({name:probe.name,value:JSON.parse(result)}));
    } catch { console.error('BMC_FORM_PROBE '+JSON.stringify({name:probe.name,error:'diagnostic operation failed'})); }
  }
});
'''
    return worker


def log_probes(raw):
    caps=[];probes=[]
    for line in raw.decode(errors='replace').splitlines():
        if line.startswith('BMC_FORM_CAPS '):caps.append(json.loads(line[len('BMC_FORM_CAPS '):]))
        if line.startswith('BMC_FORM_PROBE '):probes.append(json.loads(line[len('BMC_FORM_PROBE '):]))
    if len(caps)!=1 or [p.get('name') for p in probes] != [p['name'] for p in PROBES]:
        raise ValueError('Incomplete or duplicate diagnostic capability/probe report')
    if (caps[0].get('before') != {'TextDecoder':'undefined','Uint8Array':'function','decodeURIComponent':'function'}
            or caps[0].get('after') != {'TextDecoder':'function','Uint8Array':'function','decodeURIComponent':'function'}
            or caps[0].get('missingDecoderError')!='ReferenceError' or any('error' in p for p in probes)):
        raise ValueError('Runtime capability observation differs')
    return {'capabilities':caps[0],'probes':{p['name']:p['value'] for p in probes}}


def score(report):
    task.validate_report(report)
    return {g['name'] for g in report['groups'] if g['passed']}


def verify_probe_pattern(probes, candidate):
    required = {'empty_pair':['',''],'first_equals':['a','b=c'],'duplicate_order':['a','1','a','2'],
                'valid_utf8':['a','€']}
    for name,fields in required.items():
        if probes.get(name) != {'threw':False,'valid':True,'fields':fields}: raise ValueError('Diagnostic valid result differs: '+name)
    for name in ('invalid_utf8','empty_segment'):
        if probes.get(name) != {'threw':True}: raise ValueError('Diagnostic rejection differs: '+name)
    for name,fields in {'raw_lf':['a','\n'],'raw_nul':['a','\x00'],'raw_unicode':['a','"']}.items():
        expected = {'threw':False,'valid':True,'fields':fields} if candidate else {'threw':True}
        if probes.get(name) != expected: raise ValueError('Diagnostic wire validation differs: '+name)
