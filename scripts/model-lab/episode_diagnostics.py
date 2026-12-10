"""Bounded trusted diagnostics; no raw logs, candidate exception strings or guessed causes."""
import hashlib
import json
from contextlib import contextmanager


def syntax_reply(raw, source):
    if not isinstance(raw, bytes) or len(raw) > 512:
        raise ValueError('Invalid syntax diagnostic envelope')
    def unique(pairs):
        out = {}
        for key, value in pairs:
            if key in out: raise ValueError('Duplicate diagnostic field')
            out[key] = value
        return out
    r = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(r, dict) or set(r) != {'syntax_valid', 'category', 'line'}:
        raise ValueError('Invalid syntax diagnostic schema')
    if type(r['syntax_valid']) is not bool or r['category'] not in ('none', 'duplicate_binding', 'syntax_error'):
        raise ValueError('Invalid syntax diagnostic category')
    line = r['line']
    if line is not None and (type(line) is not int or not 1 <= line <= source.count('\n') + 1):
        raise ValueError('Invalid candidate line')
    if r['syntax_valid'] != (r['category'] == 'none') or (r['syntax_valid'] and line is not None):
        raise ValueError('Inconsistent syntax diagnostic')
    return {**r, 'path': 'fresh-cache.mjs', 'source_sha256': hashlib.sha256(source.encode()).hexdigest(),
            'scope': 'parse-only-not-behavioral-acceptance'}


def runtime_category(*, timed_out=False, oom_killed=False, exit_code=None):
    # Only trusted host observations. Never inspect error.name, messages or raw log text.
    if type(timed_out) is not bool or type(oom_killed) is not bool or (exit_code is not None and type(exit_code) is not int):
        raise ValueError('Invalid host observations')
    if oom_killed: return 'container_oom'
    if timed_out: return 'host_deadline'
    if exit_code is None: return 'runtime_unavailable'
    if exit_code < 0: return 'terminated_by_signal'
    if exit_code != 0: return 'nonzero_exit'
    return 'clean_exit_not_test_pass'


class DiagnosticStop(ValueError):
    def __init__(self, code): self.code = code; super().__init__(code)


def require_changed(previous, proposed):
    if proposed == previous: raise DiagnosticStop('unchanged_source')


class Trace:
    """Explicit trusted phase metadata, preserved on failure; never serializes exception text."""
    PHASES = {'bind_evidence', 'syntax_preflight', 'model_request', 'validate_submission', 'development_tests', 'independent_acceptance', 'cleanup', 'final_guards'}
    def __init__(self, report): self.report = report
    @contextmanager
    def phase(self, name, *, turn=None, submission=None):
        if name not in self.PHASES or any(v is not None and (type(v) is not int or v < 1) for v in (turn, submission)):
            raise ValueError('Invalid trusted phase metadata')
        self.report.update(active_phase=name, active_turn=turn, active_submission=submission)
        try: yield
        except BaseException as error:
            # Keep first failure separate from subsequent cleanup/final guard failures.
            self.report.setdefault('failure', {'phase': name, 'turn': turn, 'submission': submission,
                'code': error.code if isinstance(error, DiagnosticStop) and error.code == 'unchanged_source' else 'phase_failed'})
            raise
