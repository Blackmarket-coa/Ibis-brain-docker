"""Bind bounded parser evidence to the approved source; excerpts are source data, never authority."""
import json
import re
from episode_diagnostics import syntax_reply


def evidence_reply(raw,source):
    if not isinstance(raw,bytes) or len(raw)>1024:raise ValueError('Invalid evidence envelope')
    def unique(pairs):
        result={}
        for k,v in pairs:
            if k in result:raise ValueError('Duplicate evidence field')
            result[k]=v
        return result
    r=json.loads(raw,object_pairs_hook=unique)
    if not isinstance(r,dict) or set(r)!={'syntax_valid','category','line','identifier'}:raise ValueError('Invalid evidence schema')
    base=syntax_reply(json.dumps({k:r[k] for k in ('syntax_valid','category','line')}).encode(),source)
    name=r['identifier']
    if name is not None and (r['category']!='duplicate_binding' or not isinstance(name,str)
            or not re.fullmatch('[A-Za-z_$][A-Za-z0-9_$]{0,79}',name) or name not in source):
        raise ValueError('Parser identifier is not bound to approved source')
    if r['syntax_valid'] and name is not None:raise ValueError('Valid syntax cannot carry an offending identifier')
    context=[];omitted=False
    if r['line'] is not None:
        lines=source.split('\n')
        for number in range(max(1,r['line']-2),min(len(lines),r['line']+2)+1):
            text=lines[number-1]
            if len(text.encode())<=240 and len(json.dumps(text).encode())<=480:context.append({'line':number,'text':text})
            else:context.append({'line':number,'omitted':True});omitted=True
    reply={**base,'identifier':name,'context':context,'context_has_omissions':omitted,
        'context_scope':'untrusted-approved-source-lines','binding_analysis':'parser name only; no inferred declaration scope or repair'}
    if len(json.dumps(reply).encode())>4096:raise ValueError('Oversized source evidence reply')
    return reply
