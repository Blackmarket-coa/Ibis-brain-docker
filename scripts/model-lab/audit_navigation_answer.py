"""CODER-76: verify saved native calls and one final JSON fence without inference."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import tempfile
from types import SimpleNamespace

import qualify_next_navigation as prior
from navigation_answer import decode_choice

reuse,sha,acquisition=prior.reuse,prior.sha,prior.acquisition
PATH='coder-tools/next-native-navigation.9ssykrcy/manifest.json'
SHA='7dc3dd66e71978fb4bc8b4c8761d1874877a0909d0a2b504b9ac0b8721e425a4'


def inspect_saved(base):
    raw=reuse.read_artifact(base,PATH)
    if sha(raw)!=SHA:raise ValueError('Exact CODER-75 receipt changed')
    r=json.loads(raw)
    required={'stage':'next-source-gated-navigation-75','passed':False,'active_phase':'python-present',
        'native_navigation_passed':False,'models_evaluated':True,'model_requests_started':3,
        'model_responses_with_usage':3,'owned_containers_cleaned':True,'error_type':'JSONDecodeError',
        'model_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,'production_services_changed':False}
    if (any(type(r.get(k)) is not type(v) or r.get(k)!=v for k,v in required.items())
            or r.get('cleanup_error_types') or r.get('guard_error_type') or r.get('results')!=[]
            or r.get('failed_comparison')!=prior.bind_failed(base)):
        raise ValueError('Expected the cleaned first-case framing failure')
    root=(base/PATH).parent
    def read(name):
        data=reuse.read_artifact(root,name)
        if sha(data)!=r.get('files',{}).get(name):raise ValueError('Saved navigation artifact changed')
        return data
    history=json.loads(read('python/present/tool-history.json'))
    requests=[json.loads(read(f'python/present/request-{i}.json')) for i in range(3)]
    responses=[json.loads(read(f'python/present/response-{i}.json')) for i in range(3)]
    for i in range(3):
        packet=requests[i]
        expected={'model':'Qwen-Coder-Tools','tool_choice':'auto','max_tokens':768,'stream':False,'cache_prompt':False,
            'tools':prior.navigation.tools(True),**prior.prior.previous.sampling()}
        if (set(packet)!={*expected,'messages'} or any(packet.get(k)!=v for k,v in expected.items())
                or not isinstance(packet.get('messages'),list) or len(responses[i].get('choices',[]))!=1):
            raise ValueError('Recorded native request profile differs')
        tokens=responses[i].get('usage',{}).get('completion_tokens')
        if type(tokens) is not int or not 1<=tokens<=768:raise ValueError('Missing bounded native output usage')
        prior.verify_sampler(json.loads(read(f'python/present/slot-{i}/sampling-slots.json')))
    if any(name in r.get('files',{}) for name in ('python/missing/result.json','typescript/present/result.json','typescript/missing/result.json')):
        raise ValueError('Other completed cases cannot be inferred from this failure')
    binding=r['source_authority']['bindings']['python']
    policy_raw=read('source-authority/python-scope.json');policy=json.loads(policy_raw)
    scan=json.loads(read('source-authority/python-scan-receipt.json'))
    source=prior.navigation.probe.SOURCES['python']
    if (scan!=binding or sha(policy_raw)!=binding.get('policy_sha256') or policy.get('active') is not True
            or policy.get('encrypted') is not False or policy.get('kind')!='source_code'
            or binding.get('files')!={n:sha(text.encode()) for n,text in source.items()}
            or policy.get('files')!=binding['files']
            or binding.get('scan',{}).get('exit_code')!=0 or binding['scan'].get('findings')!=[]):
        raise ValueError('Saved source/secret binding differs')
    for name,text in source.items():
        if read('source-authority/source-python/'+name)!=text.encode():raise ValueError('Saved fixture bytes differ')
    for field in ('scope_id','revision'):
        if policy.get(field)!=binding.get(field):raise ValueError('Scope identity differs')
    unsigned={k:v for k,v in binding.items() if k!='binding_sha256'}
    if sha(json.dumps(unsigned,sort_keys=True,separators=(',',':')).encode())!=binding.get('binding_sha256'):
        raise ValueError('Invalid source binding digest')
    messages=list(requests[0]['messages']);offset=0;used=set()
    if len(messages)!=2 or [m.get('role') for m in messages]!=['system','user']:
        raise ValueError('Expected the recorded fresh two-message context')
    for i in range(2):
        if requests[i]['messages']!=messages:raise ValueError('Native turn context differs')
        choice=responses[i]['choices'][0]
        calls=prior.navigation.tool_calls(choice,'python',True)
        messages.append(choice['message'])
        for identifier,tool,args in calls:
            if identifier in used or offset>=len(history):raise ValueError('Missing/duplicate actual native history')
            used.add(identifier);entry=history[offset];offset+=1
            if entry!={'id':identifier,'tool':tool,'args':args,'result':entry.get('result')}:
                raise ValueError('Native call/history does not match')
            if tool=='search_source':
                if args!={'query':'shipping_fee'}:raise ValueError('Wrong source query')
                packet=entry['result']
                for field in ('scope_id','revision','policy_sha256','binding_sha256'):
                    if packet.get(field)!=binding.get(field):raise ValueError('Search provenance differs')
                matches=packet.get('matches')
                if not isinstance(matches,list):raise ValueError('Missing search matches')
                for match in matches:
                    if (not isinstance(match,dict) or set(match)!={'path','line','text'}
                            or match['path'] not in source or type(match['line']) is not int):raise ValueError('Invalid search citation')
                    lines=source[match['path']].splitlines(keepends=True);line=match['line']
                    if not 1<=line<=len(lines) or match['text']!=lines[line-1] or 'shipping_fee' not in match['text']:
                        raise ValueError('Search excerpt differs from saved source')
            messages.append({'role':'tool','tool_call_id':identifier,'content':json.dumps(entry['result'])})
    if offset!=len(history) or requests[2]['messages']!=messages:raise ValueError('Final native context/history differs')
    final=responses[2]['choices'][0]
    try:prior.navigation.verify_answer(final,history,'python',False)
    except json.JSONDecodeError:pass
    else:raise ValueError('Original strict JSON failure did not reproduce')
    decoded,framing=decode_choice(final)
    if framing['framed'] is not True:raise ValueError('Expected the recorded single-fence mismatch')
    answer=prior.navigation.verify_answer(decoded,history,'python',False)
    saved_authority=SimpleNamespace(check=lambda:None,sources=prior.navigation.probe.SOURCES,
        gates={'python':SimpleNamespace(receipt=binding,policy=policy,policy_sha=sha(policy_raw))})
    prior.gated_navigation.SourceAuthority.verify_history(saved_authority,history,'python','shipping_fee',False)
    return {'path':str(base/PATH),'sha256':SHA,'framing':framing,'answer':answer,
        'actual_native_calls':len(history),'saved_python_present_passed':True,
        'source_binding_sha256':binding['binding_sha256'],
        'raw_final_sha256':sha(final['message']['content'].encode())}


def main():
    os.umask(0o077);parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--base',required=True,type=Path)
    base=parser.parse_args().base.absolute();acquisition.guard(base,base/'models')
    binding=inspect_saved(base)
    with os.fdopen(acquisition.private_open(base/'fbm-coder-19/worker.lock',os.O_RDWR|os.O_CREAT),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with (base/'coder-tools/coder-76-once').open('x') as marker:
            work=Path(tempfile.mkdtemp(prefix='navigation-framing.',dir=base/'coder-tools'));marker.write(str(work)+'\n')
        print('=== CODER-76: saved native evidence/framing audit; no inference ===',flush=True)
        print('Evidence:',work,flush=True)
        r={'stage':'navigation-answer-framing-audit-76','passed':False,'models_evaluated':False,'model_generations':0,
            'containers_created':0,'model_qualified':False,'native_navigation_qualified':False,
            'automatic_coding_enabled':False,'production_services_changed':False,'original_75_passed':False}
        try:
            if inspect_saved(base)!=binding:raise ValueError('Saved navigation evidence changed during audit')
            acquisition.guard(base,base/'models')
            r.update(passed=True,saved_case=binding,decoder_profile_qualified_offline=True,owned_containers_cleaned=True)
        except BaseException as error:r['error_type']=type(error).__name__
        (work/'manifest.json').write_text(json.dumps(r,indent=2)+'\n')
        print('Manifest:',work/'manifest.json',flush=True)
        print('Saved Python-present case with explicit framing profile:',r['passed'],flush=True)
        print('No model call or container. Original CODER-75 remains failed; both pauses remain required.',flush=True)
        if not r['passed']:raise SystemExit(1)


if __name__=='__main__':
    def stopped(*_):raise InterruptedError('Framing audit interrupted')
    signal.signal(signal.SIGTERM,stopped);main()
