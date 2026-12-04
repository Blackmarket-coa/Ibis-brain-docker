import copy
import inspect
import json
from pathlib import Path
import subprocess as sp
import tempfile
import textwrap
import unittest

import csv_runtime
import form_runtime
import form_task as task
import form_verifier as verifier
from source_gate import file_bytes
from test_reservation_benchmark import response


def host_report(passed):
    return {'passed':passed,'runtime_exit':0,'assertions':8,'outcome':'completed','checks_completed':True,
            'groups':[{'name':n,'passed':passed, **({} if passed else {'witness':'HIDDEN_CASE','error':'HIDDEN_CASE'})} for n in task.VIOLATIONS]}


def review(files, disposition='approve'):
    return response({'disposition':disposition,'quote':files['keys.mjs'].splitlines()[0],
                     'comment':'Source-grounded fixture only.', 'limitations':'Same model; no runtime evidence.'})


def run_native(files, data):
    with tempfile.TemporaryDirectory() as tmp:
        for name,text in files.items():(Path(tmp)/name).write_text(text)
        worker=Path(__file__).parent/'csv-runtime/worker.mjs'
        process=sp.Popen(['node','--max-old-space-size=128','--experimental-vm-modules',str(worker),tmp],
                         stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.PIPE,bufsize=0)
        try:
            result=verifier.Verifier(csv_runtime.CsvProtocol(process),data).run()
            process.stdin.close();process.stdin=None;process.wait(timeout=5)
            if process.returncode:raise AssertionError('Native trusted form runtime did not exit normally')
            result.update(runtime_exit=0,outcome='completed',checks_completed=True)
            return result
        finally:
            if process.poll() is None:process.kill()
            process.communicate(timeout=5)


class OracleTests(unittest.TestCase):
    def test_native_reference_and_frozen_arrays_pass_both_independent_splits(self):
        dev,held=verifier.independent_bundles(61001,61002)
        frozen={**task.REFERENCE,'keys.mjs':task.REFERENCE['keys.mjs'].replace('return fields;','return Object.freeze(fields);')}
        for source in (task.REFERENCE,frozen):
            for data in (dev,held):
                with self.subTest(frozen=source is frozen,split=data['split']):
                    self.assertTrue(task.validate_report(run_native(source,data)))

    def test_python_oracle_roundtrips_order_duplicates_exact_unicode_and_disjoint_inputs(self):
        dev,held=verifier.independent_bundles(61003,61004)
        self.assertEqual(len(verifier.input_ids(dev)),80);self.assertFalse(verifier.input_ids(dev)&verifier.input_ids(held))
        for data in (dev,held):
            for case in data['generated']:self.assertEqual(verifier.oracle(case['text'],case['delimiter']),case['fields'])
        for text,expected in (('=', ['','']),('a=b=c',['a','b=c']),('a=%2526',['a','%26']),
                              ('x=%2B+%20',['x','+  ']),('a=1&%61=2',['a','1','a','2'])):
            self.assertEqual(verifier.oracle(text),expected)
        for malformed in ('a=%','a=%GG','a=%C0%AF','a=%ED%A0%80','a=%F4%90%80%80','a=b&','a=é','a=\n'):
            with self.subTest(malformed=malformed),self.assertRaises(ValueError):verifier.oracle(malformed)

    def test_real_runtime_rejects_baseline_and_plus_double_decode_duplicate_and_raw_unicode_mutations(self):
        reference=task.REFERENCE['keys.mjs'];variants=[task.BASELINE]
        replacements=[reference.replace("replace(/\\+/g, ' ')","replace(/x^/g, ' ')"),
            reference.replace('return fields;','return fields.map(v => decodeURIComponent(v));'),
            reference.replace('return fields;','return Array.from(new Map(Array.from({length:fields.length/2},(_,i)=>[fields[2*i],fields[2*i+1]])).entries()).flat();'),
            reference.replace(" || /[^\\x20-\\x7e]/.test(text)",''),
            reference.replace('return fields;','return fields.map(v => v.trim());')]
        for changed in replacements:
            self.assertNotEqual(reference,changed)
            variants.append({**task.REFERENCE,'keys.mjs':changed})
        for source in variants:
            with self.subTest(source=source['keys.mjs'][-140:]):
                self.assertFalse(task.validate_report(run_native(source,verifier.bundle(61005,'dev'))))

    def test_transport_verification_transaction_is_identical_to_qualified_component(self):
        self.assertEqual(inspect.getsource(form_runtime.FormRuntime.verify),inspect.getsource(csv_runtime.CsvRuntime.verify))
        self.assertIs(form_runtime.FormRuntime.verify.__globals__['CsvProtocol'],csv_runtime.CsvProtocol)
        self.assertIs(form_runtime.FormRuntime.verify.__globals__['failure_report'],csv_runtime.failure_report)
        self.assertIs(form_runtime.FormRuntime.verify.__globals__['checks'],verifier)
        self.assertIsNot(csv_runtime.CsvRuntime.verify.__globals__['checks'],verifier)

    def test_prompt_and_review_pass_actual_source_line_bounds_without_hidden_material(self):
        texts=[task.CONTRACT+'\n'+json.dumps(task.feedback(host_report(False)))]+[m['content'] for m in task.review_messages(task.REFERENCE)]
        with tempfile.TemporaryDirectory() as tmp:
            for i,text in enumerate(texts):
                p=Path(tmp)/('message-'+str(i)+'.txt');p.write_text(text)
                self.assertEqual(file_bytes(Path(tmp),p.name).decode(),text)
        self.assertNotIn('HIDDEN_CASE',json.dumps(task.feedback(host_report(False))))


class WorkflowTests(unittest.TestCase):
    def exercise(self,first=False,second=False,held=False,reject=False,runtime=False):
        events=[];evidence={};prompts=[]
        def author(number,message,current):
            events.append('author-'+str(number));prompts.append(message)
            return {**task.REFERENCE,'keys.mjs':task.REFERENCE['keys.mjs']+'\n'*number},{'fixture':True}
        def verify(label,files,data):
            events.append(label)
            if runtime:return csv_runtime.failure_report('candidate_call_timeout',{'ExitCode':124},b'',True)
            return host_report(not ((label=='candidate-1' and first) or (label=='candidate-2' and second) or (label=='holdout' and held)))
        def reviewer(files):events.append('review');return review(files,'needs_changes' if reject else 'approve')
        if runtime:
            with self.assertRaisesRegex(ValueError,'candidate_call_timeout'):
                task.workflow(author,verify,reviewer,{'secret':1},{'secret':2},evidence)
        else:task.workflow(author,verify,reviewer,{'secret':1},{'secret':2},evidence)
        return evidence,events,prompts

    def test_first_attempt_and_single_feedback_repair_are_separate(self):
        evidence,events,_=self.exercise()
        self.assertTrue(evidence['passed']);self.assertTrue(evidence['first_attempt_development_passed']);self.assertFalse(evidence['repair_used'])
        evidence,events,prompts=self.exercise(first=True)
        self.assertTrue(evidence['passed']);self.assertFalse(evidence['first_attempt_development_passed']);self.assertTrue(evidence['repair_used'])
        self.assertEqual(events,['author-1','candidate-1','author-2','candidate-2','holdout','review'])
        self.assertNotIn('HIDDEN_CASE',prompts[-1]);self.assertNotIn('secret',prompts[-1])

    def test_runtime_failure_preserves_attempt_and_never_authorizes_repair_holdout_or_review(self):
        evidence,events,_=self.exercise(runtime=True)
        self.assertEqual(events,['author-1','candidate-1']);self.assertEqual(len(evidence['attempts']),1)
        self.assertFalse(evidence['passed']);self.assertFalse(evidence['repair_used'])

    def test_holdout_or_review_cannot_override_failure_or_expand_author_budget(self):
        for options in ({'held':True},{'first':True,'second':True},{'reject':True}):
            evidence,events,_=self.exercise(**options)
            self.assertFalse(evidence['passed']);self.assertLessEqual(events.count('author-2'),1)
            if options.get('held'):self.assertNotIn('author-2',events)
            if options.get('second'):self.assertNotIn('holdout',events)

    def test_noop_scope_violation_and_incomplete_report_stop_before_more_generation(self):
        for kind in ('noop','outside','incomplete'):
            events=[]
            def author(number,message,current):
                events.append(number);files=dict(current if kind=='noop' else task.REFERENCE)
                if kind=='outside':files['inventory.mjs']+='\n'
                return files,{}
            with self.subTest(kind=kind),self.assertRaises(ValueError):
                task.workflow(author,lambda *a:{'passed':False},lambda *a:self.fail('no review'),{},{},{})
            self.assertEqual(events,[1])

    def test_report_types_groups_and_runtime_outcome_fail_closed(self):
        for key,value in (('runtime_exit',True),('outcome','runtime_failure'),('groups',[]),('assertions',0),('passed',False)):
            report=host_report(True);report[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):task.validate_report(report)
        value=review(task.REFERENCE);task.validate_review(value,task.REFERENCE)
        self.assertEqual(task.review_schema()['json_schema']['name'],'bmc_form_review')


if __name__=='__main__':unittest.main()
