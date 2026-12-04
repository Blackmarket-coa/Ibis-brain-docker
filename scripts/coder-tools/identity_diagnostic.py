"""Separate expanded identity audit. The historical verifier remains unchanged."""
import math
import random


def units(text):
    return text.encode('utf-16-le', errors='surrogatepass')


def fingerprint(value):
    # Match JS primitive identity rather than Python's True == 1 behavior.
    if isinstance(value, str): return ('string', units(value))
    if value is None: return ('null',)
    if type(value) is bool: return ('boolean', value)
    if type(value) in (int, float):
        value = float(value)
        if not math.isfinite(value): raise AssertionError('Protocol returned a non-finite key')
        return ('number', 0.0 if value == 0 else value)
    raise AssertionError('Identity key is not a primitive supported by the existing JSON protocol')


def cases(seed=580031):
    rng = random.Random(seed)
    aliases = [('a:b', 'c'), ('a%3Ab', 'c'), ('a', 'b:c'), ('a', 'b%3Ac'),
               (':', 'r'), ('%3A', 'r'), ('a::b', 'c'), ('a%3A:b', 'c'),
               ('a', 'b::c'), ('a', 'b%3A:c'), ('%253A', 'r'), ('%3a', 'r')]
    tokens = ['', ':', '%3A', '%', '\\', '/', '\x00', 'é', 'e\u0301', '🚀', '\ud800', '\udfff', ' ', '\t', '\n', 'a:b']
    boundary = [('o' + a, 'r' + b) for a in tokens for b in tokens]
    sensitivity = [(a, b) for a in ('owner', ' owner', 'owner ', 'OWNER', '\towner', 'é', 'e\u0301', '\ud800', '🚀')
                   for b in ('id', ' id', 'id ', 'ID', '\nid', '%3A', ':')]
    generated = [('o' + ''.join(rng.choices(tokens, k=rng.randint(1, 4))),
                  'r' + ''.join(rng.choices(tokens, k=rng.randint(1, 4)))) for _ in range(256)]
    return [('escape_aliases', aliases), ('boundaries_and_unicode', boundary),
            ('meaningful_input_distinctions', sensitivity), ('generated_compositions', generated)]


class IdentityAudit:
    def __init__(self, protocol):
        self.p = protocol; self.seen = {}; self.stable = {}; self.assertions = 0; self.operations = 0

    def call(self, *args, **kwargs):
        self.operations += 1
        return self.p.call(*args, **kwargs)

    def pair(self, owner, request):
        identity = (units(owner), units(request))
        for _ in range(2):
            key = self.call('key', owner=owner, requestId=request); token = fingerprint(key)
            self.assertions += 1
            if identity in self.stable and self.stable[identity] != token:
                raise AssertionError('Identity key changed across repeated calls')
            self.stable[identity] = token
            self.assertions += 1
            if token in self.seen and self.seen[token]['identity'] != identity:
                return {'first': self.seen[token]['pair'], 'second': {'owner': owner, 'requestId': request}, 'key': key}
            self.seen[token] = {'identity': identity, 'pair': {'owner': owner, 'requestId': request}}
        return None

    def run(self):
        self.call('reset', stock={'tea': 20, 'coffee': 20}, mode='immediate')
        groups = []
        for name, pairs in cases():
            item = {'name': name, 'passed': True, 'pairs_checked': 0}
            try:
                seen_inputs = set()
                for owner, request in pairs:
                    identity = (units(owner), units(request))
                    if identity in seen_inputs: continue
                    seen_inputs.add(identity); item['pairs_checked'] += 1
                    witness = self.pair(owner, request)
                    if witness:
                        item.update(passed=False, error='Distinct valid identities collide', counterexample=witness)
                        break
            except AssertionError as error:
                item.update(passed=False, error=str(error)[:300])
            groups.append(item)
        validation = {'name': 'invalid_arguments', 'passed': True}
        try:
            for invalid in ('', None, 0, False, [], {}, 1.5):
                self.call('key', owner=invalid, requestId='id', expect_error=True); self.assertions += 1
                self.call('key', owner='owner', requestId=invalid, expect_error=True); self.assertions += 1
        except AssertionError as error: validation.update(passed=False, error=str(error)[:300])
        groups.append(validation)
        return {'passed': all(g['passed'] for g in groups), 'groups': groups,
                'assertions': self.assertions, 'operations': self.operations,
                'scope': 'Finite expanded identity cases only; not proof of injectivity or whole-package correctness'}
