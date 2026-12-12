"""Compose qualified evidence with fixed tests; preserve current-source authority and budgets."""
import json
from diagnostic_native_episode import DiagnosticTestTool,old
from syntax_evidence import evidence_reply


class EvidenceTestTool(DiagnosticTestTool):
    def execute_checked(self,label,gate):
        gate.current();gate.verify_copy()
        source=old.reuse.read_artifact(gate.cache,old.task.NAME).decode()
        diagnostic=self.controller.parse_evidence(label+'-syntax',gate,source)
        core={k:diagnostic.get(k) for k in ('syntax_valid','category','line','identifier')}
        checked=evidence_reply(json.dumps(core).encode(),source)
        if diagnostic!=checked:raise ValueError('Identifier/context is not bound to approved source')
        self.parse_executions+=1;self.syntax[gate.receipt['binding_sha256']]=checked
        if not checked['syntax_valid']:return {'passed':False,'runtime_error':'candidate syntax rejected'}
        self.behavioral_executions+=1
        return self.controller.verify_snapshot(label,gate)
