"""Host-only independent CSV oracle and generated round-trip assertions."""
import csv
import hashlib
import io
import json
import random

import csv_task as task


def js_text(text):
    return text.encode('utf-16-le', 'surrogatepass').decode('utf-16-le', 'surrogatepass')


def oracle(text, delimiter=','):
    if text == '': return []
    rows = list(csv.reader(io.StringIO(text, newline=''), delimiter=delimiter, strict=True, skipinitialspace=False))
    if len(rows) != 1: raise ValueError('Valid fixture is not exactly one logical record')
    return rows[0]


def render(fields, delimiter=','):
    stream = io.StringIO(newline='')
    csv.writer(stream, delimiter=delimiter, lineterminator='\r\n').writerow(fields)
    result = stream.getvalue()
    if not result.endswith('\r\n'): raise ValueError('Writer omitted record terminator')
    return result[:-2]


def bundle(seed, split):
    if type(seed) is not int or not 0 <= seed < 2**53 or split not in ('dev', 'holdout'):
        raise ValueError('Invalid dataset identity')
    rng = random.Random(seed)
    tokens = ['a', ',', ';', '\t', '|', '"', '\r', '\n', '\r\n', '\\', '%3A', ' ', 'é', 'e\u0301', '🚀', '\ud800', '\udfff', '\x00']
    cases = []
    for index in range(80):
        fields = [f'{split}-{index}-field'] + [js_text(''.join(rng.choices(tokens, k=rng.randint(0, 7)))) for _ in range(rng.randint(0, 8))]
        delimiter = rng.choice([',', ';', '\t', '|']); text = render(fields, delimiter)
        if oracle(text, delimiter) != fields: raise ValueError('Independent writer/reader round trip disagrees')
        cases.append({'text': text, 'delimiter': delimiter, 'fields': fields})
    return {'seed': seed, 'split': split, 'generated': cases}


def input_ids(data):
    return {hashlib.sha256(json.dumps([c['text'], c['delimiter']], ensure_ascii=True).encode()).hexdigest() for c in data['generated']}


def independent_bundles(dev_seed, holdout_seed):
    if dev_seed == holdout_seed: raise ValueError('Distinct development/holdout seeds required')
    dev, held = bundle(dev_seed, 'dev'), bundle(holdout_seed, 'holdout')
    if input_ids(dev) & input_ids(held): raise ValueError('Generated development and holdout cases overlap')
    return dev, held


class Verifier:
    def __init__(self, protocol, data):
        self.p = protocol; self.data = data; self.assertions = 0; self.witness = None

    def check(self, condition):
        self.assertions += 1
        if not condition: raise AssertionError('Public CSV contract violation')

    def valid(self, text, delimiter=',', *, omitted=False, caller=False, fresh=False, expected=None):
        expected = oracle(text, delimiter) if expected is None else expected
        packet = {'text': text, 'caller': caller}
        if not omitted: packet['delimiter'] = delimiter
        self.witness = {'input_sha256': hashlib.sha256(json.dumps(packet, ensure_ascii=True).encode()).hexdigest()}
        result = self.p.call('fresh' if fresh else 'parse', **packet)
        self.witness.update(expected=expected, observed=result)
        self.check(isinstance(result, dict) and result.get('threw') is False and result.get('valid') is True)
        self.check(result.get('fields') == expected and isinstance(result.get('fields'), list)
                   and all(isinstance(v, str) for v in result['fields']))
        if fresh: self.check(result.get('fresh') is True)

    def basic_records(self):
        for text in ('', ',', ',,', 'a', 'a,b,', ',a,,', '""', '"",""'):
            self.valid(text, omitted=True)

    def quoted_records(self):
        for text in ('"a,b",c', '"a""b",c', '"a\r\nb",x', '"a\nb","c\rd"', '"\\a","x"', '""""', '"a",'):
            self.valid(text)

    def delimiters(self):
        for delimiter in (',', ';', '\t', '|'):
            text = render(['left' + delimiter + 'inside', 'right', ''], delimiter)
            self.valid(text, delimiter); self.valid(text, delimiter, caller=True)
        self.valid('a,b', omitted=True); self.valid('a,b', omitted=True, caller=True)

    def validation(self):
        packets = [{'text': value} for value in (None, 0, False, [], {}, 1.5)]
        packets += [{'text': 'a,b', 'delimiter': value} for value in ('', None, 1, False, [], {}, ',;', '"', '\r', '\n', '🚀')]
        packets += [{'text': value} for value in ('a"b,c', '"a" b', '"abc', '"a""', '"a"\n', 'a\r\nb', 'a\nb', 'a\rb', ' "a"')]
        for packet in packets:
            self.witness = {'input_sha256': hashlib.sha256(json.dumps(packet).encode()).hexdigest()}
            result = self.p.call('parse', **packet); self.witness['observed'] = result
            self.check(isinstance(result, dict) and result.get('threw') is True)

    def unicode_and_whitespace(self):
        fields = [' owner ', 'é', 'e\u0301', '🚀', '\ud800', '\udfff', '%3A', ':', '\\', '\t', '\r\n', '\x00', '']
        for delimiter in (',', ';', '\t', '|'): self.valid(render(fields, delimiter), delimiter, expected=fields)

    def generated_roundtrips(self):
        for index, case in enumerate(self.data['generated']):
            self.valid(case['text'], case['delimiter'], caller=bool(index % 2), expected=case['fields'])

    def fresh_results(self):
        for text in ('', '""', 'one,two', '"a,b",c'): self.valid(text, fresh=True)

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
                'coverage_note': 'Fixed grammar/negative controls repeat; 80 generated valid inputs are disjoint across splits.'}
