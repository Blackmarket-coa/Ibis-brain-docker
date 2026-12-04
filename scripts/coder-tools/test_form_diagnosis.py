import contextlib
import io
import json
from pathlib import Path
import subprocess as sp
import tempfile
import unittest
from unittest.mock import patch

import csv_runtime
import form_diagnosis as audit
import form_task as task
import form_verifier as verifier
import qualify_form_diagnosis as runner
from source_gate import sha
from test_fresh_form import host_report
from test_reservation_benchmark import response

# Trusted behavioral reproduction of the supplied helper, not a saved-model hash claim.
REPRODUCTION = {**task.BASELINE, 'keys.mjs': '''import {validDelimiter} from './inventory.mjs';
function decodeURIComponentStrict(str) {
 const result=[];let i=0;
 while(i<str.length) {
  if(str[i]==='%') {
   if(i+2>=str.length) throw new Error('Invalid percent encoding');
   const hex=str.substring(i+1,i+3);
   if(!/^[0-9a-fA-F]{2}$/.test(hex)) throw new Error('Invalid percent encoding');
   result.push(String.fromCharCode(parseInt(hex,16)));i+=3;
  } else if(str[i]==='+') {result.push(' ');i++;}
  else {result.push(str[i]);i++;}
 }
 const utf8Bytes=result.join('').split('').map(c=>c.charCodeAt(0));
 try {return new TextDecoder('UTF-8',{fatal:true}).decode(new Uint8Array(utf8Bytes));}
 catch(e) {throw new Error('Invalid UTF-8 encoding');}
}
export function parseRecord(text,delimiter='&') {
 if(typeof text!=='string') throw new TypeError('Text must be a string');
 if(delimiter!==undefined&&!validDelimiter(delimiter)) throw new Error('Invalid delimiter');
 const actualDelimiter=delimiter===undefined?'&':delimiter;
 if(text==='')return [];
 const segments=text.split(actualDelimiter);
 for(const segment of segments)if(segment==='')throw new Error('Empty segments not allowed');
 const result=[];
 for(const segment of segments) {
  const equalsIndex=segment.indexOf('=');
  if(equalsIndex===-1)throw new Error('Missing equals sign in segment');
  result.push(decodeURIComponentStrict(segment.substring(0,equalsIndex)),decodeURIComponentStrict(segment.substring(equalsIndex+1)));
 }
 return result;
}
'''}


def native(source, exposed):
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);code=Path(__file__).parent/'csv-runtime/worker.mjs'
        worker=root/'worker.mjs';worker.write_text(audit.diagnostic_worker(code.read_text()) if exposed else code.read_text())
        for n,t in source.items():(root/n).write_text(t)
        with (root/'runtime.log').open('wb') as log:
            process=sp.Popen(['node','--max-old-space-size=128','--experimental-vm-modules',str(worker),str(root)],
                stdin=sp.PIPE,stdout=sp.PIPE,stderr=log,bufsize=0)
            try:
                report=verifier.Verifier(csv_runtime.CsvProtocol(process),verifier.bundle(62,'dev')).run()
                process.stdin.close();process.wait(timeout=5)
                if process.returncode:raise AssertionError('Trusted diagnostic fixture did not exit normally')
                report.update(runtime_exit=0,outcome='completed',checks_completed=True)
            finally:
                if process.poll() is None:process.kill();process.wait(timeout=5)
                process.stdout.close()
        return report,(root/'runtime.log').read_bytes()


class NativeTests(unittest.TestCase):
    def test_reference_passes_both_profiles_and_probe_truth_contradicts_saved_review_claims(self):
        for exposed in (False,True):
            report,log=native(task.REFERENCE,exposed)
            self.assertEqual(audit.score(report),set(task.VIOLATIONS))
            if exposed:audit.verify_probe_pattern(audit.log_probes(log)['probes'],False)

    def test_missing_api_explains_seven_failures_but_exposure_preserves_actual_wire_defect(self):
        report,_=native(REPRODUCTION,False)
        self.assertEqual(audit.score(report),{'validation'})
        report,log=native(REPRODUCTION,True)
        self.assertEqual(audit.score(report),set(task.VIOLATIONS)-{'validation'})
        observations=audit.log_probes(log)
        self.assertEqual(observations['capabilities']['missingDecoderError'],'ReferenceError')
        audit.verify_probe_pattern(observations['probes'],True)
        self.assertFalse(report['passed'])

    def test_always_throwing_negative_group_is_not_overall_acceptance(self):
        source={**task.BASELINE,'keys.mjs':"export function parseRecord() { throw new Error('always'); }\n"}
        report,_=native(source,False)
        self.assertEqual(audit.score(report),{'validation'});self.assertFalse(report['passed'])

    def test_worker_recipe_rejects_changed_anchor_and_diagnostic_frames_reject_incomplete_output(self):
        with self.assertRaises(ValueError):audit.diagnostic_worker('changed context')
        with self.assertRaises(ValueError):audit.log_probes(b'')
        report,log=native(task.REFERENCE,True)
        with self.assertRaises(ValueError):audit.log_probes(log+log)


class ReceiptTests(unittest.TestCase):
    def fixture(self,base):
        root=base/'coder-tools/form';root.mkdir(parents=True)
        value={'experiment':'CODER-61','passed':False,'models_evaluated':True,'owned_containers_cleaned':True,
            'worker_connected':False,'automatic_coding_enabled':False,'first_attempt_development_passed':False,
            'repair_used':True,'author_generations_started':2,'review_generations_started':1,
            'error':'CSV review is incomplete or not source-grounded','attempts':[],'files':{}}
        def write(name,raw):
            p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw);value['files'][name]=sha(raw)
        data=verifier.bundle(62,'dev');write('cases/dev.json',json.dumps(data).encode())
        value['dataset_ids']={'dev':sorted(verifier.input_ids(data))}
        for number in (1,2):
            for n,t in REPRODUCTION.items():write('candidate-'+str(number)+'/source/'+n,t.encode())
            report=host_report(False)
            for g in report['groups']:g['passed']=g['name']=='validation'
            write('candidate-'+str(number)+'/host-verification.json',json.dumps(report).encode())
            value['attempts'].append({'number':number,'development':report})
            write('author-'+str(number)+'/state/response.json',json.dumps({'choices':[{'finish_reason':'stop'}],'usage':{'completion_tokens':10}}).encode())
        scripts=Path(__file__).parent
        for n in ('form_task.py','form_verifier.py','form_runtime.py','csv_runtime.py','csv-runtime/worker.mjs'):
            write('harness/'+n,(scripts/n).read_bytes())
        review=response({'disposition':'needs_changes','quote':'Reject every malformed escape.',
            'comment':'Fixture review claims, not verified reasoning.','limitations':'Fixture limitations only.'})
        write('review/response.json',json.dumps(review).encode())
        (root/'manifest.json').write_text(json.dumps(value))
        return root,value

    def test_saved_bytes_reports_reconstruction_harness_and_quote_binding_are_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);root,_=self.fixture(base)
            sources,data,binding,review=audit.saved_trial(base,root/'manifest.json')
            self.assertEqual(sources['candidate-1'],REPRODUCTION)
            self.assertTrue(review['quote_matches_contract']);self.assertFalse(review['quote_matches_candidate'])
            audit.unchanged(binding)
            (root/'candidate-1/source/keys.mjs').write_text('changed')
            with self.assertRaises(ValueError):audit.unchanged(binding)
            with self.assertRaises(ValueError):audit.saved_trial(base,root/'manifest.json')

    def test_hash_consistent_wrong_report_readonly_source_dataset_or_valid_quote_cannot_pass(self):
        for kind in ('score','readonly','dataset','quote'):
            with self.subTest(kind=kind),tempfile.TemporaryDirectory() as tmp:
                base=Path(tmp);root,value=self.fixture(base)
                if kind=='score':
                    name='candidate-1/host-verification.json';data=json.loads((root/name).read_text())
                    data['groups'][0]['passed']=True;value['attempts'][0]['development']=data
                    (root/name).write_text(json.dumps(data))
                elif kind=='readonly':
                    name='candidate-1/source/inventory.mjs';(root/name).write_text(task.BASELINE['inventory.mjs']+'\n')
                elif kind=='dataset':
                    name='cases/dev.json';data=json.loads((root/name).read_text());data['generated'][0]['fields']=['forged'];(root/name).write_text(json.dumps(data))
                else:
                    name='review/response.json';data=json.loads((root/name).read_text());content=json.loads(data['choices'][0]['message']['content'])
                    content['quote']='return result;';data['choices'][0]['message']['content']=json.dumps(content);(root/name).write_text(json.dumps(data))
                value['files'][name]=sha((root/name).read_bytes());(root/'manifest.json').write_text(json.dumps(value))
                with self.assertRaises(ValueError):audit.saved_trial(base,root/'manifest.json')

    def test_pin_inventory_includes_audit_and_preserves_qualified_dependencies(self):
        self.assertEqual(set(runner.verify_pins(Path(__file__).parent)),runner.PINNED)

    def test_unexpected_control_stops_replay_and_cleans_up_without_inference(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);root,_=self.fixture(base);work=base/'audit';work.mkdir()
            sources,data,binding,review=audit.saved_trial(base,root/'manifest.json');events=[]
            class Runtime:
                def __init__(self,*args):pass
                def gate(self,label,files):return None
                def verify(self,label,*args):events.append(label);return host_report(False)
                def close(self):events.append('closed')
            with patch.object(runner,'FormRuntime',Runtime),patch.object(runner.foundation,'guard'):
                result=runner.evaluate(base,work,sources,data,binding,review)
            self.assertFalse(result['passed']);self.assertFalse(result['models_evaluated']);self.assertFalse(result['candidate_accepted'])
            self.assertTrue(result['owned_containers_cleaned']);self.assertEqual(events,['historical-reference','closed'])

    def test_audit_success_never_accepts_candidate_and_cleanup_failure_invalidates_success(self):
        samples={(exposed,candidate):native(REPRODUCTION if candidate else task.REFERENCE,exposed)
                 for exposed in (False,True) for candidate in (False,True)}
        for cleanup_fail in (False,True):
            with self.subTest(cleanup_fail=cleanup_fail),tempfile.TemporaryDirectory() as tmp:
                base=Path(tmp);root,_=self.fixture(base);work=base/'audit';work.mkdir()
                sources,data,binding,review=audit.saved_trial(base,root/'manifest.json');events=[]
                class Runtime:
                    def __init__(self,*args):pass
                    def gate(self,label,files):
                        (work/label).mkdir();return None
                    def verify(self,label,*args):
                        events.append(label)
                        report,log=samples[(label.startswith('diagnostic'),not label.endswith('reference'))]
                        (work/label/'runtime.log').write_bytes(log)
                        return report
                    def close(self):
                        events.append('closed')
                        if cleanup_fail:raise ValueError('fixture cleanup failure')
                with patch.object(runner,'FormRuntime',Runtime),patch.object(runner.foundation,'guard'):
                    result=runner.evaluate(base,work,sources,data,binding,review)
                self.assertIs(result['passed'],not cleanup_fail);self.assertTrue(result['completed'])
                self.assertFalse(result['candidate_accepted']);self.assertFalse(result['candidate_modified'])
                self.assertFalse(result['models_evaluated']);self.assertEqual(len(result['results']),6)
                self.assertEqual(events[-1],'closed')

    def test_duplicate_attempt_preserves_marker_and_original_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);root,_=self.fixture(base);(base/'fbm-coder-19').mkdir()
            argv=['audit','--base',str(base),'--failed-receipt',str(root/'manifest.json')]
            with contextlib.ExitStack() as stack:
                for obj,name,value in ((runner.os,'getuid',1001),(runner.os,'getgid',1001),(runner.foundation,'guard',None)):
                    stack.enter_context(patch.object(obj,name,return_value=value))
                stack.enter_context(patch.object(runner.signal,'signal'));stack.enter_context(patch('sys.argv',argv))
                stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                evaluate=stack.enter_context(patch.object(runner,'evaluate',return_value={'passed':False}))
                with self.assertRaises(SystemExit):runner.main()
                marker=base/'coder-tools/coder-62-once/attempt.json';original=marker.read_bytes()
                with self.assertRaisesRegex(ValueError,'already has an attempt'):runner.main()
                self.assertEqual(marker.read_bytes(),original);self.assertEqual(evaluate.call_count,1)


if __name__=='__main__':unittest.main()
