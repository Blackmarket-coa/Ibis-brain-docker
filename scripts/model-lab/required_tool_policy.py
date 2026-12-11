"""Only currently authorized tools may be required; host still rejects invalid native responses."""
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME

class RequiredCallMissing(ValueError):pass


def tool_policy(episode):
    names=episode.available();definitions=episode.tools()
    if len(names)!=len(set(names)) or not set(names)<={READ,SUBMIT,NAME}:
        raise ValueError('Unknown or duplicate authorized phase tools')
    if [t['function']['name'] for t in definitions]!=names:raise ValueError('Phase schema differs from authority')
    if not names:return {}
    if len(names)>1 and set(names)!={READ,NAME}:raise ValueError('Only initial read/test can share a phase')
    choice={'type':'function','function':{'name':names[0]}} if len(names)==1 else 'required'
    return {'tools':definitions,'tool_choice':choice}


def require_native_choice(choice,allowed):
    if allowed and (choice.get('finish_reason')!='tool_calls' or not choice.get('message',{}).get('tool_calls')):
        raise RequiredCallMissing('Required native phase returned no native call')
    # Actual tool names, IDs, argument schema, batching, snapshot and source are validated
    # independently by the unchanged shared dispatcher. Do not synthesize a native call.
