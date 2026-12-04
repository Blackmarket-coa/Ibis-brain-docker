"""Independent host-only urllib form oracle; never mounted into model/candidate containers."""
import hashlib
import json
import random
import re
from urllib.parse import parse_qsl, quote_plus

import form_task as task


def oracle(text, delimiter='&'):
    if (not isinstance(text, str) or not isinstance(delimiter, str) or delimiter not in ('&', ';')
            or any(not 0x20 <= ord(c) <= 0x7e for c in text) or re.search(r'%(?![0-9A-Fa-f]{2})', text)):
        raise ValueError('invalid wire arguments or percent escapes')
    pairs = parse_qsl(text, keep_blank_values=True, strict_parsing=True,
                     encoding='utf-8', errors='strict', separator=delimiter)
    return [value for pair in pairs for value in pair]


def render(pairs, delimiter):
    return delimiter.join(quote_plus(k, safe='')+'='+quote_plus(v, safe='') for k,v in pairs)


def bundle(seed, split):
    if type(seed) is not int or not 0 <= seed < 2**53 or split not in ('dev', 'holdout'):
        raise ValueError('Invalid form dataset identity')
    rng = random.Random(seed); cases = []
    tokens = ['a', '&', ';', '=', '+', '%', '%26', ' ', '\t', '\r\n', '\x00', 'é', 'e\u0301', '🚀', '\\', '/', ':']
    for index in range(80):
        repeated = ''.join(rng.choices(tokens, k=rng.randint(0, 5)))
        pairs = [(f'{split}-{index}', 'start')]
        for number in range(rng.randint(1, 7)):
            key = repeated if number % 2 == 0 else ''.join(rng.choices(tokens, k=rng.randint(0, 5)))
            value = ''.join(rng.choices(tokens, k=rng.randint(0, 7)))
            pairs.append((key, value))
        delimiter = rng.choice(['&', ';']); text = render(pairs, delimiter)
        expected = [v for pair in pairs for v in pair]
        if oracle(text, delimiter) != expected: raise ValueError('Independent encoder/decoder disagree')
        cases.append({'text': text, 'delimiter': delimiter, 'fields': expected})
    return {'seed': seed, 'split': split, 'generated': cases}


def input_ids(data):
    return {hashlib.sha256(json.dumps([c['text'], c['delimiter']]).encode()).hexdigest() for c in data['generated']}


def independent_bundles(dev_seed, holdout_seed):
    if dev_seed == holdout_seed: raise ValueError('Distinct form seeds required')
    dev, held = bundle(dev_seed, 'dev'), bundle(holdout_seed, 'holdout')
    if input_ids(dev) & input_ids(held): raise ValueError('Generated form inputs overlap')
    return dev, held


class Verifier:
    def __init__(self, protocol, data):
        self.p = protocol; self.data = data; self.assertions = 0; self.witness = None

    def check(self, condition):
        self.assertions += 1
        if not condition: raise AssertionError('Public form contract violation')

    def valid(self, text, delimiter='&', *, omitted=False, caller=False, fresh=False, expected=None):
        expected = oracle(text, delimiter) if expected is None else expected
        packet = {'text': text, 'caller': caller}
        if not omitted: packet['delimiter'] = delimiter
        self.witness = {'input_sha256': hashlib.sha256(json.dumps(packet).encode()).hexdigest()}
        result = self.p.call('fresh' if fresh else 'parse', **packet)
        self.witness.update(expected=expected, observed=result)
        self.check(isinstance(result, dict) and result.get('threw') is False and result.get('valid') is True)
        self.check(result.get('fields') == expected)
        if fresh: self.check(result.get('fresh') is True)

    def basic_pairs(self):
        for text in ('', '=', 'a=', '=b', 'a=b', 'a=b=c', 'a=b&x=y', 'a=&=b'):
            self.valid(text, omitted=True)

    def percent_and_plus(self):
        for text in ('a+b=c+d', 'a=%2B+%20', 'x=%26%3D%3B', '%26=%3d', 'x=%2526', 'x=%25', 'x=%2f%2F'):
            self.valid(text)

    def delimiters(self):
        for delimiter in ('&', ';'):
            text = render([('a'+delimiter, 'b=c'), ('', '')], delimiter)
            self.valid(text, delimiter); self.valid(text, delimiter, caller=True)
        self.valid('a=b', omitted=True, caller=True)
        self.valid('x=a;b', '&'); self.valid('x=a&b', ';')

    def validation(self):
        packets = [{'text': v} for v in (None, 0, False, [], {}, 1.5)]
        packets += [{'text': 'a=b', 'delimiter': v} for v in ('', None, 0, False, [], {}, ',', '&&', '\t', '🚀')]
        malformed = ('a', '&', 'a=b&', '&a=b', 'a=b&&c=d', 'a=%', 'a=%0', 'a=%GG',
                     'a=%FF', 'a=%80', 'a=%C0%AF', 'a=%E2%82', 'a=%ED%A0%80', 'a=%F4%90%80%80',
                     'a=é', 'a=🚀', 'a=\n', 'a=\r', 'a=\t', 'a=\x00', 'a=\x7f')
        packets += [{'text': text} for text in malformed]
        for delimiter in ('&', ';'):
            packets += [{'text': text, 'delimiter': delimiter} for text in
                        (delimiter+'a=b', 'a=b'+delimiter, 'a=b'+delimiter+delimiter+'c=d')]
        for packet in packets:
            self.witness = {'input_sha256': hashlib.sha256(json.dumps(packet).encode()).hexdigest()}
            result = self.p.call('parse', **packet); self.witness['observed'] = result
            self.check(isinstance(result, dict) and result.get('threw') is True)

    def unicode_and_control_values(self):
        pairs = [(' owner ', 'é'), ('e\u0301', '🚀'), ('nul', '\x00\r\n\t'), ('Case', ' A+B%26 '), ('', '')]
        for delimiter in ('&', ';'):
            self.valid(render(pairs, delimiter), delimiter, expected=[v for pair in pairs for v in pair])

    def duplicates_and_order(self):
        for text in ('z=1&a=2&z=3', 'a=1&a=2&a=1', '=first&=second', 'a=1&%61=2', 'x=hello world',
                     '__proto__=x&constructor=y&__proto__=z'):
            self.valid(text)

    def generated_roundtrips(self):
        for index, case in enumerate(self.data['generated']):
            self.valid(case['text'], case['delimiter'], caller=bool(index % 2), expected=case['fields'])

    def fresh_results(self):
        for text in ('', '=', 'a=b', 'a=one&a=two'): self.valid(text, fresh=True)

    def run(self):
        groups = []
        for name in task.VIOLATIONS:
            self.witness = None
            try:
                getattr(self, name)(); groups.append({'name': name, 'passed': True})
            except AssertionError:
                groups.append({'name': name, 'passed': False, 'error': task.VIOLATIONS[name], 'witness': self.witness})
        return {'passed': all(g['passed'] for g in groups), 'groups': groups, 'assertions': self.assertions,
                'dataset_split': self.data['split'], 'generated_case_count': len(self.data['generated']),
                'generated_input_ids': sorted(input_ids(self.data)),
                'coverage_note': 'Fixed grammar/negative controls repeat; generated valid wire inputs are disjoint.'}
