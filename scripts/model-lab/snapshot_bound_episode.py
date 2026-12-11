"""Constrain native target IDs to current authority; never correct a model-supplied ID."""
import copy
import re
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME
from diagnostic_native_episode import DiagnosticEpisode


def bind_schema_targets(definitions,snapshot_id):
    if not isinstance(snapshot_id,str) or not re.fullmatch('[a-f0-9]{64}',snapshot_id):raise ValueError('Invalid current snapshot authority')
    result=copy.deepcopy(definitions)
    for definition in result:
        f=definition['function'];name=f['name'];schema=f['parameters']
        if name not in (READ,NAME,SUBMIT):raise ValueError('Unknown target tool')
        target='parent_snapshot_id' if name==SUBMIT else 'snapshot_id'
        fields={target,'source'} if name==SUBMIT else {target}
        if (schema.get('additionalProperties') is not False or set(schema.get('properties',{}))!=fields
                or set(schema.get('required',[]))!=fields or schema['properties'][target].get('type')!='string'):
            raise ValueError('Unexpected target authority schema')
        schema['properties'][target]['enum']=[snapshot_id]
    return result


class SnapshotBoundEpisode(DiagnosticEpisode):
    def tools(self):return bind_schema_targets(super().tools(),self.sid)
