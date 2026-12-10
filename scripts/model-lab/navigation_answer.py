"""Explicit final-answer framing profile; native calls and evidence validation stay separate."""
import copy
import json
import re
from reservation_contracts import unique


def decode_choice(choice):
    message=choice.get('message',{})
    raw=message.get('content')
    if (choice.get('finish_reason')!='stop' or message.get('role')!='assistant' or message.get('tool_calls')
            or not isinstance(raw,str) or len(raw.encode())>4000):
        raise ValueError('Expected one bounded final assistant answer, without native calls')
    text=raw.strip(' \t\r\n');framed=text.startswith('```')
    if framed:
        match=re.fullmatch(r'```json\r?\n(.*)\r?\n```',text,re.S)
        if match is None:raise ValueError('Expected exactly one complete json fence')
        text=match.group(1)
    def invalid_constant(value):raise ValueError('Nonstandard JSON constant')
    value=json.loads(text,object_pairs_hook=unique,parse_constant=invalid_constant)
    if not isinstance(value,dict):raise ValueError('Expected one JSON object')
    decoded=copy.deepcopy(choice)
    decoded['message']['content']=json.dumps(value,ensure_ascii=True,allow_nan=False)
    return decoded,{'profile':'raw-json-or-single-json-fence-v1','framed':framed,
        'raw_json_only_compliant':not framed}
