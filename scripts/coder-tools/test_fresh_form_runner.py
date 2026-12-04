import contextlib
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import form_task as task
import form_verifier as checks
import qualify_fresh_form as runner
from source_gate import file_bytes, sha
from test_fresh_form import host_report, review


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
   runtime=object.__new__(runner.FormRuntime);runtime.work=work;runtime.dataset_hashes={'dev':sha(raw)}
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
  evidence={'passed':False,'worker_connected':False,'automatic_coding_enabled':False,'runtime_component':{}}
  with contextlib.ExitStack() as stack:
   stack.enter_context(patch.object(runner,'FormRuntime',Runtime));stack.enter_context(patch.object(runner.qualify_aider,'run_adapter',side_effect=author))
   ready=stack.enter_context(patch.object(runner.base_runtime,'ready_engine',return_value='client'))
   stack.enter_context(patch.object(runner.isolation,'docker',side_effect=docker));stack.enter_context(patch.object(runner.reuse,'verify_image'))
   stack.enter_context(patch.object(runner.sampler,'effective_sampling',return_value={'fixture':True}))
   def reviewer(controller,client,work,files):
    events.append('review');(work/'review').mkdir();(work/'review/response.json').write_text('{"usage":{"completion_tokens":4}}')
    return review(files)
   stack.enter_context(patch.object(runner,'request_review',side_effect=reviewer))
   stack.enter_context(patch.object(runner.foundation,'guard'));stack.enter_context(patch.object(runner,'verify_pins',return_value={}))
   stack.enter_context(patch.object(runner.reuse,'verify_oracle'));stack.enter_context(patch.object(runner,'bound_current'));stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
   result=runner.evaluate(base,work,dev,held,evidence)
  return result,events,ready.call_count

 def test_controls_precede_model_and_first_attempt_has_heldout_and_fresh_review(self):
  with tempfile.TemporaryDirectory() as tmp:
   result,events,loads=self.exercise(Path(tmp))
   self.assertTrue(result['passed']);self.assertEqual(loads,1)
   self.assertEqual(events,['baseline','reference','reference-holdout','mutation-plus','mutation-duplicates','author-1','candidate-1','holdout','review','closed'])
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
   argv=['form']
   for n in ('base','tool-receipt','application-receipt','prior-receipt','runtime-receipt'):argv+=['--'+n,str(base if n=='base' else base/n)]
   with contextlib.ExitStack() as stack:
    for obj,n,value in ((runner.os,'getuid',1001),(runner.os,'getgid',1001),(runner.foundation,'guard',None),
       (runner,'verify_pins',{}),(runner.reuse,'verify_oracle',None),(runner.reuse,'verified_prior',{}),
       (runner.environment,'qualified_application',{'fixture_count':7}),(runner.contracts,'prior_receipt',{}),(runner,'bound_runtime',{})):
     stack.enter_context(patch.object(obj,n,return_value=value))
    stack.enter_context(patch.object(runner.signal,'signal'));stack.enter_context(patch('sys.argv',argv))
    stack.enter_context(patch.object(runner.secrets,'randbits',side_effect=[11,22]));stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
    evaluate=stack.enter_context(patch.object(runner,'evaluate',return_value={'passed':False}))
    with self.assertRaises(SystemExit):runner.main()
    marker=base/'coder-tools/coder-61-once/attempt.json';original=marker.read_bytes()
    with self.assertRaisesRegex(ValueError,'already has an attempt'):runner.main()
    self.assertEqual(marker.read_bytes(),original);self.assertEqual(evaluate.call_count,1)

class BoundaryTests(unittest.TestCase):
 def runtime_fixture(self, base):
  import csv_task
  from test_fresh_csv import host_report as csv_report
  root=base/'coder-tools/runtime';root.mkdir(parents=True)
  original=base/'coder-tools/original';original.mkdir();raw=b'original receipt'
  (original/'manifest.json').write_bytes(raw)
  value={'experiment':'CODER-60','passed':True,'runtime_qualified':True,'saved_candidate_passed':False,
         'models_evaluated':False,'worker_connected':False,'automatic_coding_enabled':False,
         'owned_containers_cleaned':True,'results':{},'files':{},
         'original':{'path':str(original/'manifest.json'),'files':{'manifest.json':sha(raw)}}}
  def write(name,data):
   path=root/name;path.parent.mkdir(exist_ok=True,parents=True);path.write_bytes(data);value['files'][name]=sha(data)
  for label,_,expectation in runner.qualified_runtime.controls()+[('saved-candidate',{},'candidate_call_timeout')]:
   state={'Running':False,'OOMKilled':False,'ExitCode':0 if label in ('reference','baseline') else 124}
   if label in ('reference','baseline'):
    report=csv_report(label=='reference');report.update(outcome='completed',checks_completed=True,runtime_state=state)
   else:
    kind='node_heap_exhausted' if expectation=='memory_failure' else expectation
    report={'passed':False,'outcome':'runtime_failure','checks_completed':False,
            'runtime_failure':{'kind':kind},'runtime_state':state}
   value['results'][label]=report
   for name,data in (('host-verification.json',report),('state-before-stop.json',state),('state-after-stop.json',state)):
    write(label+'/'+name,json.dumps(data).encode())
  scripts=Path(runner.__file__).parent
  for name in ('csv_runtime.py','qualify_csv_runtime.py','csv-runtime/worker.mjs','csv_task.py','csv_verifier.py'):
   write('harness/'+name,(scripts/name).read_bytes())
  (root/'manifest.json').write_text(json.dumps(value))
  return root,value

 def test_runtime_receipt_binds_success_controls_exact_implementation_states_and_original(self):
  with tempfile.TemporaryDirectory() as tmp:
   base=Path(tmp);root,value=self.runtime_fixture(base)
   binding=runner.bound_runtime(base,root/'manifest.json');runner.bound_current(binding)
   (root/'infinite-call/state-after-stop.json').write_text('{}')
   with self.assertRaisesRegex(ValueError,'evidence changed'):runner.bound_current(binding)
   with self.assertRaisesRegex(ValueError,'evidence changed'):runner.bound_runtime(base,root/'manifest.json')

 def test_hash_consistent_wrong_control_state_outcome_or_harness_cannot_reuse_receipt(self):
  for mode in ('state','control','harness','root-type'):
   with self.subTest(mode=mode),tempfile.TemporaryDirectory() as tmp:
    base=Path(tmp);root,value=self.runtime_fixture(base)
    if mode=='root-type':value['passed']=1
    else:
     name={'state':'infinite-call/state-after-stop.json','control':'infinite-call/host-verification.json','harness':'harness/csv-runtime/worker.mjs'}[mode]
     path=root/name
     if mode=='state':
      data=json.loads(path.read_text());data['Running']=True;path.write_text(json.dumps(data))
     elif mode=='control':
      data=json.loads(path.read_text());data['runtime_failure']['kind']='unexpected';path.write_text(json.dumps(data));value['results']['infinite-call']=data
     else:path.write_text('changed trusted runtime')
     value['files'][name]=sha(path.read_bytes())
    (root/'manifest.json').write_text(json.dumps(value))
    with self.assertRaises(ValueError):runner.bound_runtime(base,root/'manifest.json')

 def test_pins_bind_new_oracle_and_exact_qualified_runtime_transaction(self):
  self.assertEqual(set(runner.verify_pins(Path(runner.__file__).parent)),runner.PINNED)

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

