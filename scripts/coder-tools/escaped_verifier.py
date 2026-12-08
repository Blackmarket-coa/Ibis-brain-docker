"""Host-only regular-expression token oracle plus independent encoder round trips."""
import hashlib
import json
import random
import re
import escaped_task as task
import form_verifier as historical


def oracle(text, delimiter=','):
    if not isinstance(text,str) or not isinstance(delimiter,str) or delimiter not in (',','|') or '\r' in text or '\n' in text:
        raise ValueError('invalid record arguments')
    # Tokenize escaped pairs before splitting. Full coverage rejects dangling slashes.
    tokens=re.findall(r'\\[\s\S]|[^\\]',text)
    if ''.join(tokens)!=text:raise ValueError('dangling escape')
    mapping={'\\':'\\','n':'\n','r':'\r','t':'\t',delimiter:delimiter}
    result=['']
    for token in tokens:
        if token.startswith('\\'):
            if token[1] not in mapping:raise ValueError('unknown escape')
            result[-1]+=mapping[token[1]]
        elif token==delimiter:result.append('')
        else:result[-1]+=token
    return result


def render(fields,delimiter):
    mapping={'\\':'\\\\','\n':'\\n','\r':'\\r','\t':'\\t',delimiter:'\\'+delimiter}
    return delimiter.join(''.join(mapping.get(c,c) for c in field) for field in fields)


def bundle(seed,split):
    if type(seed) is not int or not 0<=seed<2**53 or split not in ('dev','holdout'):raise ValueError('Invalid escaped dataset identity')
    rng=random.Random(seed);cases=[]
    tokens=['a',',','|','\\','n','r','t',' ', '\t','\r\n','\x00','é','e\u0301','🚀',':','%3A']
    for index in range(80):
        fields=[f'{split}-{index}']+[''.join(rng.choices(tokens,k=rng.randint(0,8))) for _ in range(rng.randint(1,7))]
        fields+=[fields[-1],''];delimiter=rng.choice([',','|']);text=render(fields,delimiter)
        if oracle(text,delimiter)!=fields:raise ValueError('Encoder/oracle disagreement')
        cases.append({'text':text,'delimiter':delimiter,'fields':fields})
    return {'seed':seed,'split':split,'generated':cases}


input_ids=historical.input_ids


def independent_bundles(dev_seed,held_seed):
    if dev_seed==held_seed:raise ValueError('Distinct escaped seeds required')
    dev,held=bundle(dev_seed,'dev'),bundle(held_seed,'holdout')
    if input_ids(dev)&input_ids(held):raise ValueError('Generated escaped inputs overlap')
    return dev,held


class Verifier(historical.Verifier):
    def valid(self,text,delimiter=',',*,omitted=False,caller=False,fresh=False,expected=None):
        before=self.p.expect_valid_input;self.p.expect_valid_input=True
        try:
            packet={'text':text,'caller':caller}
            if not omitted:packet['delimiter']=delimiter
            self.witness={'input_sha256':hashlib.sha256(json.dumps(packet).encode()).hexdigest()}
            result=self.p.call('fresh' if fresh else 'parse',**packet)
            expected=oracle(text,delimiter) if expected is None else expected
            self.witness.update(expected=expected,observed=result)
            self.check(isinstance(result,dict) and result.get('threw') is False and result.get('valid') is True)
            self.check(result.get('fields')==expected)
            if fresh:self.check(result.get('fresh') is True)
        finally:self.p.expect_valid_input=before

    def basic_fields(self):
        for text in ('',',',',,',',a','a,','a,,b','a,b'):
            self.valid(text,omitted=True)

    def escaped_fields(self):
        for delimiter in (',','|'):
            for fields in ([delimiter],['\\n','\n'],['\\',delimiter,'n'],['\r\n\t'],['\\\\','']):
                self.valid(render(fields,delimiter),delimiter,expected=fields)

    def delimiters(self):
        self.valid('a|b,c',',');self.valid('a,b|c','|')
        for delimiter in (',','|'):
            self.valid(render([delimiter,'','x'],delimiter),delimiter,caller=True)
        self.valid('a,b',omitted=True,caller=True)

    def validation(self):
        packets=[{'text':v} for v in (None,0,False,[],{},1.5)]
        packets += [{'text':'a','delimiter':v} for v in ('',None,0,False,[],{},';','||','\t','🚀')]
        for delimiter in (',','|'):
            other='|' if delimiter==',' else ','
            packets += [{'text':v,'delimiter':delimiter} for v in ('\\','x\\','\\q','\\0','\\'+other,'a\nb','a\rb','\\\n','\\\r')]
        for packet in packets:
            self.witness={'input_sha256':hashlib.sha256(json.dumps(packet).encode()).hexdigest()}
            result=self.p.call('parse',**packet);self.witness['observed']=result
            self.check(isinstance(result,dict) and result.get('threw') is True)

    def unicode_and_controls(self):
        for delimiter in (',','|'):
            self.valid('é'+delimiter+'e\u0301'+delimiter+'🚀'+delimiter+'\x00\t A ',delimiter)
            self.valid(render(['\r\n','\t',' Case '],delimiter),delimiter)

    def duplicates_and_order(self):
        for delimiter in (',','|'):
            self.valid(render(['z','a','z','','','__proto__','constructor'],delimiter),delimiter)

    def fresh_results(self):
        for text in ('',',','a,a','\\n'):
            self.valid(text,fresh=True)

    def run(self):
        groups=[]
        for name in task.VIOLATIONS:
            self.witness=None
            try:getattr(self,name)();groups.append({'name':name,'passed':True})
            except AssertionError:groups.append({'name':name,'passed':False,'error':task.VIOLATIONS[name],'witness':self.witness})
        return {'passed':all(g['passed'] for g in groups),'groups':groups,'assertions':self.assertions,
            'dataset_split':self.data['split'],'generated_case_count':len(self.data['generated']),
            'generated_input_ids':sorted(input_ids(self.data)),
            'coverage_note':'Fixed grammar controls repeat; generated valid records are disjoint.'}
