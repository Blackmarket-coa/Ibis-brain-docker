import contextlib
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import escaped_task as task
import escaped_verifier as checks
import qualify_fresh_escaped as runner
from source_gate import file_bytes, sha
from test_fresh_escaped import report as host_report, review, frame


class RunnerTests(unittest.TestCase):
 def test_model_input_plaintext_satisfies_real_source_gate_bounds(self):
  text = task.CONTRACT + '\n' + json.dumps(task.public_feedback(host_report(False)))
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
   runtime=object.__new__(runner.EscapedRuntime);runtime.work=work;runtime.dataset_hashes={'dev':sha(raw)}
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
    if label=='reference':(work/label/'capabilities.json').write_text(json.dumps(frame()))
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
   stack.enter_context(patch.object(runner,'EscapedRuntime',Runtime));stack.enter_context(patch.object(runner.qualify_aider,'run_adapter',side_effect=author))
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
   self.assertEqual(events,['baseline','reference','reference-holdout','mutation-trim','mutation-empty','author-1','candidate-1','holdout','review','closed'])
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
    marker=base/'coder-tools/coder-64-once/attempt.json';original=marker.read_bytes()
    with self.assertRaisesRegex(ValueError,'already has an attempt'):runner.main()
    self.assertEqual(marker.read_bytes(),original);self.assertEqual(evaluate.call_count,1)


class ComponentBindingTests(unittest.TestCase):
 def fixture(self,base):
  import form_task
  from test_fresh_form import host_report as historical_report
  import record_runtime
  root=base/'coder-tools/component';root.mkdir(parents=True)
  value={'experiment':'CODER-63','passed':True,'component_qualified':True,'models_evaluated':False,
   'worker_connected':False,'automatic_coding_enabled':False,'installed_runtime_changed':False,
   'candidate_accepted':False,'owned_containers_cleaned':True,'prior_audit':{},'files':{},'results':{}}
  def write(n,raw):
   p=root/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw);value['files'][n]=sha(raw)
  for label,_,expectation,categories in runner.component63.fixtures():
   state={'Running':False,'ExitCode':0,'OOMKilled':False}
   if expectation in ('pass','failure'):r=historical_report(expectation=='pass')
   else:
    import csv_runtime
    r=csv_runtime.failure_report(expectation,state,b'',True)
   r['diagnostics']={'runtime_profile':record_runtime.PROFILE,'capabilities_validated':True,
    'unexpected_exception_categories':sorted(categories)}
   r['runtime_state']=state;value['results'][label]=r
   for n,obj in [('host-verification.json',r),('capabilities.json',frame()),('state-before-stop.json',state),('state-after-stop.json',state)]:
    write(label+'/'+n,json.dumps(obj).encode())
   write(label+'/runtime.log',b'')
  contract=record_runtime.public_contract(frame()).encode();write('public-runtime-contract.txt',contract)
  value['public_contract_sha256']=sha(contract)
  for n in ('record_runtime.py','record-runtime/worker.mjs','qualify_record_runtime.py'):
   write('harness/'+n,(Path(runner.__file__).parent/n).read_bytes())
  raw=json.dumps(value).encode();(root/'manifest.json').write_bytes(raw)
  return root,value,sha(raw)

 def test_exact_manifest_hash_and_bound_artifacts_are_required_before_reuse(self):
  self.assertEqual(runner.EXPECTED_RUNTIME_SHA,'d90476be752f098a7cc4963ff791b8565a02ee77fd9e1fe4e5cefd81d50741b7')
  with tempfile.TemporaryDirectory() as tmp:
   base=Path(tmp);root,value,digest=self.fixture(base)
   with self.assertRaisesRegex(ValueError,'manifest hash differs'):runner.bound_runtime(base,root/'manifest.json')
   with patch.object(runner,'EXPECTED_RUNTIME_SHA',digest),patch.object(runner.component63,'unchanged'):
    binding=runner.bound_runtime(base,root/'manifest.json');runner.bound_current(binding)
    (root/'reference/runtime.log').write_text('changed')
    with self.assertRaisesRegex(ValueError,'evidence changed'):runner.bound_current(binding)
    with self.assertRaisesRegex(ValueError,'evidence changed'):runner.bound_runtime(base,root/'manifest.json')

 def test_hash_consistent_bad_root_state_category_profile_or_implementation_still_rejects(self):
  for mode in ('root','state','category','profile','implementation','canary'):
   with self.subTest(mode=mode),tempfile.TemporaryDirectory() as tmp:
    base=Path(tmp);root,value,_=self.fixture(base)
    if mode=='root':value['component_qualified']=1
    else:
     name={'state':'reference/state-after-stop.json','category':'missing-api/host-verification.json',
      'profile':'reference/capabilities.json','implementation':'harness/record_runtime.py','canary':'reference/runtime.log'}[mode]
     path=root/name
     if mode in ('state','category','profile'):
      obj=json.loads(path.read_text())
      if mode=='state':obj['Running']=True
      elif mode=='category':obj['diagnostics']['unexpected_exception_categories']=[];value['results']['missing-api']=obj
      else:obj['types']['TextDecoder']='function'
      path.write_text(json.dumps(obj))
     elif mode=='canary':path.write_text(runner.component63.CANARY)
     else:path.write_text('changed trusted code')
     value['files'][name]=sha(path.read_bytes())
    raw=json.dumps(value).encode();(root/'manifest.json').write_bytes(raw)
    with patch.object(runner,'EXPECTED_RUNTIME_SHA',sha(raw)),patch.object(runner.component63,'unchanged'),self.assertRaises(ValueError):
     runner.bound_runtime(base,root/'manifest.json')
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

