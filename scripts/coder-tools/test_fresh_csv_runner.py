import contextlib
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import csv_task as task
import csv_verifier as checks
import qualify_fresh_csv as runner
from source_gate import file_bytes, sha
from test_fresh_csv import host_report, review


class RunnerTests(unittest.TestCase):
 def test_model_input_plaintext_satisfies_real_source_gate_bounds(self):
  text = task.CONTRACT + '\n' + json.dumps(task.feedback(host_report(False)))
  texts = [text] + [m['content'] for m in task.review_messages(task.REFERENCE)]
  with tempfile.TemporaryDirectory() as tmp:
   root = Path(tmp)
   for i, text in enumerate(texts):
    name = 'message-'+str(i)+'.txt'; (root/name).write_text(text)
    self.assertEqual(file_bytes(root,name).decode(),text)

 def test_case_immutability_uses_bounded_artifact_reader_not_source_line_limits(self):
  with tempfile.TemporaryDirectory() as tmp:
   work=Path(tmp);(work/'cases').mkdir();data=checks.bundle(123,'dev');raw=runner.serialized(data)
   self.assertGreater(len(raw),2000);(work/'cases/dev.json').write_bytes(raw)
   runtime=object.__new__(runner.CsvRuntime);runtime.work=work;runtime.dataset_hashes={'dev':sha(raw)}
   with patch.object(runner.base_runtime.Benchmark,'check'):
    runtime.check()
    (work/'cases/dev.json').write_bytes(raw+b' ')
    with self.assertRaisesRegex(ValueError,'dataset changed'):runtime.check()

 def exercise(self, base, *, bad_control=False, fail_author=False, cleanup_fail=False):
  work=base/'trial';work.mkdir();dev,held=checks.independent_bundles(1,2);(work/'cases').mkdir()
  for data in (dev,held):(work/'cases'/(data['split']+'.json')).write_bytes(runner.serialized(data))
  events=[]
  class Runtime:
   def __init__(self,base,work,datasets):self.session=SimpleNamespace(owned=['engine'])
   def gate(self,label,files):
    cache=work/label/'cache';cache.mkdir(parents=True)
    for n,t in files.items():(cache/n).write_text(t)
    return SimpleNamespace(cache=cache)
   def verify(self,label,gate,data):
    events.append(label)
    return host_report(not (label=='baseline' or label.startswith('mutation-') or (bad_control and label=='reference')))
   def close(self):
    events.append('closed')
    if cleanup_fail:raise ValueError('fixture cleanup failure')
  def author(session,image,root,state,script,label,**kwargs):
   events.append(label)
   if fail_author:raise ValueError('fixture author failure')
   self.assertEqual(kwargs['writable_file'],'keys.mjs');self.assertEqual(kwargs['sampling_profile'],'qwen-publisher-v1')
   state.mkdir();(state/'response.json').write_text('{"usage":{"completion_tokens":5}}')
   (root/'keys.mjs').write_text(task.REFERENCE['keys.mjs'])
   return {'fixture':True}
  def docker(*args):
   if args[:2]==('image','inspect'):return '[{}]'
   if args==('inspect','client'):return json.dumps([{'HostConfig':{'NetworkMode':'container:engine'}}])
   raise AssertionError('unexpected Docker operation')
  evidence={'passed':False,'worker_connected':False,'automatic_coding_enabled':False}
  with contextlib.ExitStack() as stack:
   stack.enter_context(patch.object(runner,'CsvRuntime',Runtime));stack.enter_context(patch.object(runner.qualify_aider,'run_adapter',side_effect=author))
   ready=stack.enter_context(patch.object(runner.base_runtime,'ready_engine',return_value='client'))
   stack.enter_context(patch.object(runner.isolation,'docker',side_effect=docker));stack.enter_context(patch.object(runner.reuse,'verify_image'))
   stack.enter_context(patch.object(runner.sampler,'effective_sampling',return_value={'fixture':True}))
   def reviewer(controller,client,work,files):
    events.append('review');(work/'review').mkdir();(work/'review/response.json').write_text('{"usage":{"completion_tokens":4}}')
    return review(files)
   stack.enter_context(patch.object(runner,'request_review',side_effect=reviewer))
   stack.enter_context(patch.object(runner.foundation,'guard'));stack.enter_context(patch.object(runner,'verify_pins',return_value={}))
   stack.enter_context(patch.object(runner.reuse,'verify_oracle'));stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
   result=runner.evaluate(base,work,dev,held,evidence)
  return result,events,ready.call_count

 def test_controls_precede_model_and_first_attempt_has_heldout_and_fresh_review(self):
  with tempfile.TemporaryDirectory() as tmp:
   result,events,loads=self.exercise(Path(tmp))
   self.assertTrue(result['passed']);self.assertEqual(loads,1)
   self.assertEqual(events,['baseline','reference','reference-holdout','mutation-trim','mutation-quote-boundary','author-1','candidate-1','holdout','review','closed'])
   self.assertTrue(result['first_attempt_development_passed']);self.assertFalse(result['repair_used'])
   self.assertFalse(result['worker_connected']);self.assertTrue(result['owned_containers_cleaned'])

 def test_bad_controls_block_loading_and_author_or_cleanup_errors_cannot_pass(self):
  for kwargs in ({'bad_control':True},{'fail_author':True},{'cleanup_fail':True}):
   with self.subTest(kwargs=kwargs),tempfile.TemporaryDirectory() as tmp:
    result,events,loads=self.exercise(Path(tmp),**kwargs)
    self.assertFalse(result['passed'])
    self.assertEqual(events.count('closed'),1)
    self.assertEqual(loads,0 if kwargs.get('bad_control') else 1)

 def test_durable_launch_guard_rejects_second_attempt_without_resetting_budget(self):
  with tempfile.TemporaryDirectory() as tmp:
   base=Path(tmp);(base/'coder-tools').mkdir();(base/'fbm-coder-19').mkdir()
   argv=['csv']
   for n in ('base','tool-receipt','application-receipt','prior-receipt','audit-receipt'):argv+=['--'+n,str(base if n=='base' else base/n)]
   with contextlib.ExitStack() as stack:
    for obj,n,value in ((runner.os,'getuid',1001),(runner.os,'getgid',1001),(runner.foundation,'guard',None),
       (runner,'verify_pins',{}),(runner.reuse,'verify_oracle',None),(runner.reuse,'verified_prior',{}),
       (runner.environment,'qualified_application',{'fixture_count':7}),(runner.contracts,'prior_receipt',{}),(runner,'prior_audit',{})):
     stack.enter_context(patch.object(obj,n,return_value=value))
    stack.enter_context(patch.object(runner.signal,'signal'));stack.enter_context(patch('sys.argv',argv))
    stack.enter_context(patch.object(runner.secrets,'randbits',side_effect=[11,22]));stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
    evaluate=stack.enter_context(patch.object(runner,'evaluate',return_value={'passed':False}))
    with self.assertRaises(SystemExit):runner.main()
    marker=base/'coder-tools/coder-59-once/attempt.json';original=marker.read_bytes()
    with self.assertRaisesRegex(ValueError,'already has an attempt'):runner.main()
    self.assertEqual(marker.read_bytes(),original);self.assertEqual(evaluate.call_count,1)

class BoundaryTests(unittest.TestCase):
 def test_review_packet_is_schema_constrained_fresh_and_checks_transport_exit(self):
  for exit_code in (0,1):
   with self.subTest(exit_code=exit_code),tempfile.TemporaryDirectory() as tmp:
    work=Path(tmp);captured={}
    class Session:
     def guard(self):pass
     def wait(self,process,timeout):self.timeout=timeout
    class Controller:
     session=Session()
     def gate(self,label,files):
      cache=work/'review-cache';cache.mkdir()
      for name,text in files.items():(cache/name).write_text(text)
      return SimpleNamespace(cache=cache)
    class Process:
     returncode=exit_code
     def __init__(self,args,*,stdin,stdout,stderr):
      captured.update(json.loads(stdin.read()))
      stdout.write(json.dumps(review(task.REFERENCE)).encode());stdout.flush()
     def poll(self):return self.returncode
    with patch.object(runner.sp,'Popen',Process):
     if exit_code:
      with self.assertRaisesRegex(ValueError,'transport failed'):runner.request_review(Controller(),'client',work,task.REFERENCE)
     else:self.assertEqual(task.validate_review(runner.request_review(Controller(),'client',work,task.REFERENCE),task.REFERENCE)['disposition'],'approve')
    self.assertEqual(captured['response_format'],task.review_schema());self.assertEqual(captured['temperature'],0)
    self.assertEqual(captured['max_tokens'],1024);self.assertFalse(captured['cache_prompt'])
    self.assertNotIn('development_failures',json.dumps(captured['messages']))

 def test_prior_audit_requires_bound_control_outcomes_before_fresh_generation(self):
  with tempfile.TemporaryDirectory() as tmp:
   base=Path(tmp);root=base/'coder-tools/audit';root.mkdir(parents=True)
   results={n:{'runtime_exit':0,'historical_fixed_cases':{'passed':old},'expanded':{'passed':new}}
            for n,(old,new) in {'reference':(True,True),'original':(False,False),'saved-repair':(True,False)}.items()}
   value={'experiment':'CODER-58','completed':True,'audit_controls_passed':True,'candidate_identity_passed':False,
          'models_evaluated':False,'owned_containers_cleaned':True,'worker_connected':False,'automatic_coding_enabled':False,
          'results':results,'files':{}}
   def save():
    for n,result in results.items():
     p=root/n/'identity-audit.json';p.parent.mkdir(exist_ok=True);raw=json.dumps(result).encode();p.write_bytes(raw)
     value['files'][n+'/identity-audit.json']=sha(raw)
    (root/'manifest.json').write_text(json.dumps(value))
   save();runner.prior_audit(base,root/'manifest.json')
   results['reference']['expanded']['passed']=False;save()
   with self.assertRaisesRegex(ValueError,'outcomes differ'):runner.prior_audit(base,root/'manifest.json')
