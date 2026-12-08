import contextlib
import inspect
import io
import json
from pathlib import Path
import subprocess as sp
import tempfile
import unittest
from unittest.mock import patch

import csv_runtime
import escaped_task as task
import escaped_verifier as checks
import escaped_runtime
import qualify_fresh_escaped as runner
import record_runtime as runtime
from source_gate import file_bytes,sha
from test_reservation_benchmark import response


def frame():
    return {'event':'capabilities','profile':runtime.PROFILE,'types':runtime.TYPES,'self_check':True}


def report(passed):
    return {'passed':passed,'runtime_exit':0,'assertions':8,'outcome':'completed','checks_completed':True,
        'groups':[{'name':n,'passed':passed,'witness':'HIDDEN_INPUT'} for n in task.VIOLATIONS],
        'diagnostics':{'runtime_profile':runtime.PROFILE,'capabilities_validated':True,
                      'unexpected_exception_categories':['ReferenceError'] if not passed else []}}


def review(files,disposition='approve'):
    return response({'disposition':disposition,'quote':files['keys.mjs'].splitlines()[0],
        'comment':'Source-bound fixture; not independent runtime evidence.','limitations':'Same-model static review.'})


def native(source,data):
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for n,t in source.items():(root/n).write_text(t)
        with (root/'stderr').open('wb') as log:
            p=sp.Popen(['node','--max-old-space-size=128','--experimental-vm-modules',
                str(Path(__file__).parent/'record-runtime/worker.mjs'),str(root)],
                stdin=sp.PIPE,stdout=sp.PIPE,stderr=log,bufsize=0)
            protocol=runtime.RecordProtocol(p)
            try:
                r=checks.Verifier(protocol,data).run()
                p.stdin.close();p.wait(timeout=5)
                if p.returncode:raise AssertionError('Native runtime exited unexpectedly')
                r.update(runtime_exit=0,outcome='completed',checks_completed=True,diagnostics=protocol.diagnostics())
                return r
            finally:
                if p.poll() is None:p.kill();p.wait(timeout=5)
                p.stdin.close();p.stdout.close()


class OracleTests(unittest.TestCase):
    def test_reference_passes_fixed_and_disjoint_generated_records_in_actual_qualified_worker(self):
        dev,held=checks.independent_bundles(64001,64002)
        self.assertEqual(len(checks.input_ids(dev)),80)
        self.assertFalse(checks.input_ids(dev)&checks.input_ids(held))
        for data in (dev,held):
            self.assertTrue(task.validate_report(native(task.REFERENCE,data)))
            for c in data['generated']:self.assertEqual(checks.oracle(c['text'],c['delimiter']),c['fields'])
        with self.assertRaises(ValueError):checks.independent_bundles(1,1)

    def test_oracle_boundary_cases_are_independent_of_javascript_reference(self):
        cases=[('',',',['']),(',,',',',['','','']),('a|b,c',',',['a|b','c']),
            (r'a\,b,c',',',['a,b','c']),(r'\\n,\n',',',['\\n','\n']),('é|e\u0301|🚀','|',['é','e\u0301','🚀'])]
        for text,d,expected in cases:self.assertEqual(checks.oracle(text,d),expected)
        for text,d in [('\\',','),(r'\q',','),(r'\|',','),(r'\,','|'),('a\nb',','),('a\rb',',')]:
            with self.subTest(text=text),self.assertRaises(ValueError):checks.oracle(text,d)

    def test_actual_worker_rejects_baseline_and_behavioral_mutations(self):
        ref=task.REFERENCE['keys.mjs'];variants=[task.BASELINE]
        for old,new in [('return fields;','return fields.map(v => v.trim());'),
                        ('return fields;','return fields.filter(v => v.length);'),
                        ('return fields;','return [...new Set(fields)];'),
                        (" || /[\\r\\n]/.test(text)",''),
                        ("else throw new Error('unknown escape');","else field += escaped;")]:
            self.assertIn(old,ref);variants.append({**task.REFERENCE,'keys.mjs':ref.replace(old,new)})
        for source in variants:
            with self.subTest(source=source['keys.mjs'][-90:]):self.assertFalse(task.validate_report(native(source,checks.bundle(64003,'dev'))))

    def test_execution_transaction_and_protocol_are_exact_qualified_components(self):
        self.assertEqual(inspect.getsource(escaped_runtime.EscapedRuntime.verify),inspect.getsource(runtime.RecordRuntime.verify))
        self.assertIs(escaped_runtime.EscapedRuntime.verify.__globals__['RecordProtocol'],runtime.RecordProtocol)
        self.assertIs(escaped_runtime.EscapedRuntime.verify.__globals__['Verifier'],checks.Verifier)
        self.assertIsNot(runtime.RecordRuntime.verify.__globals__['Verifier'],checks.Verifier)
        self.assertEqual(set(runner.verify_pins(Path(runner.__file__).parent)),runner.PINNED)

    def test_public_prompts_are_bounded_and_feedback_releases_no_hidden_material(self):
        texts=[task.CONTRACT+'\n'+runtime.public_contract(frame())+'\n'+json.dumps(task.public_feedback(report(False)))]
        texts += [m['content'] for m in task.review_messages(task.REFERENCE)]
        with tempfile.TemporaryDirectory() as tmp:
            for i,t in enumerate(texts):
                n=str(i)+'.txt';(Path(tmp)/n).write_text(t);self.assertTrue(file_bytes(Path(tmp),n))
        self.assertNotIn('HIDDEN_INPUT',json.dumps(task.public_feedback(report(False))))
        self.assertIn('TextDecoder and TextEncoder are NOT provided',texts[1+1])
        r=report(False);r['diagnostics']['unexpected_exception_categories']=['invented']
        with self.assertRaises(ValueError):task.public_feedback(r)
        with self.assertRaises(ValueError):task.public_feedback(report(True))


class WorkflowTests(unittest.TestCase):
    def exercise(self,fail_first=False,fail_second=False,fail_held=False,reject=False,runtime_error=False):
        events=[];prompts=[];evidence={'runtime_contract':runtime.public_contract(frame())}
        def author(n,message,current):
            events.append('author-'+str(n));prompts.append(message)
            return {**task.REFERENCE,'keys.mjs':task.REFERENCE['keys.mjs']+'\n'*n},{}
        def verify(label,source,data):
            events.append(label)
            if runtime_error:return csv_runtime.failure_report('candidate_call_timeout',{},b'',True)
            return report(not ((label=='candidate-1' and fail_first) or (label=='candidate-2' and fail_second) or (label=='holdout' and fail_held)))
        def reviewer(source):events.append('review');return review(source,'needs_changes' if reject else 'approve')
        if runtime_error:
            with self.assertRaisesRegex(ValueError,'candidate_call_timeout'):task.workflow(author,verify,reviewer,{'hidden':'DEV'},{'hidden':'HELD'},evidence)
        else:task.workflow(author,verify,reviewer,{'hidden':'DEV'},{'hidden':'HELD'},evidence)
        return evidence,events,prompts

    def test_fixed_author_repair_holdout_review_order_and_explicit_runtime_contract(self):
        evidence,events,prompts=self.exercise(fail_first=True)
        self.assertTrue(evidence['passed']);self.assertFalse(evidence['first_attempt_development_passed']);self.assertTrue(evidence['repair_used'])
        self.assertEqual(events,['author-1','candidate-1','author-2','candidate-2','holdout','review'])
        for text in prompts:self.assertIn('TextDecoder and TextEncoder are NOT provided',text)
        self.assertIn('ReferenceError',prompts[-1]);self.assertNotIn('HIDDEN_INPUT',prompts[-1]);self.assertNotIn('HELD',prompts[-1])
        evidence,events,_=self.exercise();self.assertTrue(evidence['first_attempt_development_passed']);self.assertNotIn('author-2',events)

    def test_runtime_failure_never_authorizes_repair_or_review(self):
        evidence,events,_=self.exercise(runtime_error=True)
        self.assertEqual(events,['author-1','candidate-1']);self.assertEqual(len(evidence['attempts']),1)

    def test_failed_development_holdout_or_review_cannot_be_overridden(self):
        for options in ({'fail_first':True,'fail_second':True},{'fail_held':True},{'reject':True}):
            with self.subTest(options=options):
                e,events,_=self.exercise(**options);self.assertFalse(e['passed']);self.assertLessEqual(events.count('author-2'),1)
                if options.get('fail_second'):self.assertNotIn('holdout',events)

    def test_noop_scope_error_incomplete_report_or_ungrounded_review_rejects(self):
        for kind in ('noop','outside','incomplete','review'):
            events=[]
            def author(n,msg,current):
                events.append(n);s=dict(current if kind=='noop' else task.REFERENCE)
                if kind=='outside':s['inventory.mjs']+='\n'
                return s,{}
            with self.subTest(kind=kind),self.assertRaises(ValueError):
                task.workflow(author,lambda *a: {'passed':False} if kind=='incomplete' else report(True),
                    lambda s:response({'disposition':'approve','quote':'not in candidate','comment':'fixture','limitations':'fixture'}),
                    {},{}, {'runtime_contract':runtime.public_contract(frame())})
            self.assertEqual(events,[1])
