import contextlib
import copy
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import qualify_review_model as runner
import review_calibration as calibration
import review_protocol as protocol
from source_gate import sha,file_bytes
from test_reservation_benchmark import response
import test_review_protocol as audit_tests


def slots():
 return [{'id':0,'is_processing':False,'params':{**runner.SAMPLING,'n_predict':runner.MAX_TOKENS,
  'samplers':['penalties','dry','top_n_sigma','top_k','typ_p','top_p','min_p','xtc','temperature']}}]


def reviewed(case,wrong=False):
 value=calibration.fixture_response(case['source'],case['expected'])
 if wrong:
  if case['expected']:value.update(disposition='approve',findings=[])
  else:value.update(disposition='needs_changes',findings=[{'requirement_id':'R-ESCAPES','line_id':'L001','comment':'Synthetic false positive response.'}])
 r=response(value);r['usage']={'completion_tokens':30,'prompt_tokens':100,'total_tokens':130}
 return r


class GradingTests(unittest.TestCase):
 def test_known_rubric_grades_are_separate_from_general_reviewer_or_comment_accuracy(self):
  cases=[]
  for label,source,expected in calibration.fixtures():
   case={'label':label,'source':source,'expected':expected}
   result=runner.grade(reviewed(case),case);self.assertTrue(result['passed']);cases.append(result)
   wrong=runner.grade(reviewed(case,True),case);self.assertFalse(wrong['passed'])
   self.assertTrue(wrong['false_negative'] if expected else wrong['false_positive'])
  metrics=runner.metrics(cases);self.assertEqual(metrics['rubric_passes'],5);self.assertEqual(metrics['protocol_invalid'],0)

 def test_bad_finish_protocol_digest_or_shape_never_counts_as_a_valid_verdict(self):
  label,source,expected=calibration.fixtures()[0];case={'label':label,'source':source,'expected':expected}
  for mode in ('length','shape','digest','tool-call'):
   r=reviewed(case)
   if mode=='length':r['choices'][0]['finish_reason']='length'
   elif mode=='shape':r['choices'][0]['message']['content']='{}'
   elif mode=='digest':
    v=json.loads(r['choices'][0]['message']['content']);v['source_sha256']='0'*64;r['choices'][0]['message']['content']=json.dumps(v)
   else:r['choices'][0]['message']['tool_calls']=[{'id':'forged'}]
   with self.subTest(mode=mode):
    result=runner.grade(r,case);self.assertFalse(result['passed']);self.assertFalse(result['protocol_valid'])
    self.assertEqual(runner.metrics([result])['protocol_invalid'],1)

 def test_effective_sampler_rejects_wrong_chain_output_budget_busy_or_numeric_values(self):
  self.assertEqual(runner.verify_slots(slots())['n_predict'],1024)
  for mode in ('chain','budget','busy','temperature','nonfinite','missing','multiple'):
   v=slots()
   if mode=='chain':v[0]['params']['samplers']=[]
   elif mode=='budget':v[0]['params']['n_predict']=3072
   elif mode=='busy':v[0]['is_processing']=True
   elif mode=='temperature':v[0]['params']['temperature']=0.7
   elif mode=='nonfinite':v[0]['params']['top_p']=float('nan')
   elif mode=='missing':v[0]['params'].pop('seed')
   else:v*=2
   with self.subTest(mode=mode),self.assertRaises(ValueError):runner.verify_slots(v)


class BoundaryTests(unittest.TestCase):
 def fixture(self,base):
  trial,m,trial_sha=audit_tests.SavedAuditTests().fixture(base)
  with patch.object(runner.component,'EXPECTED_TRIAL_SHA',trial_sha):
   source,binding,diagnosis=runner.component.audit_trial(base,trial/'manifest.json')
  root=base/'coder-tools/component';root.mkdir()
  value={'experiment':'CODER-65','passed':True,'protocol_qualified_offline':True,'models_evaluated':False,
   'model_qualified':False,'worker_connected':False,'automatic_coding_enabled':False,'candidate_modified':False,
   'candidate_accepted':False,'containers_created':0,'prior_trial':binding,'diagnosis':diagnosis,'files':{},
   'controls':{n:{'transport_fixture_passed':True,'wrong_verdict_rejected':True,'models_evaluated':False} for n,_,_ in calibration.fixtures()}}
  def write(n,data):
   p=root/n;p.write_bytes(data);value['files'][n]=sha(data)
  write('binding.json',json.dumps(binding).encode())
  for i,message in enumerate(protocol.messages(source)):write('message-'+str(i)+'.txt',message['content'].encode())
  write('review-schema.json',json.dumps(protocol.response_format(source)).encode())
  raw=json.dumps(value).encode();(root/'manifest.json').write_bytes(raw)
  return root,value,sha(raw),trial_sha

 def test_exact_offline_component_and_saved_original_request_response_are_bound(self):
  self.assertEqual(runner.EXPECTED_COMPONENT_SHA,'61f5f8a070ebbf873feb4e2691ea8c40ae85b9ab24a2ece07c8a8f5c599e65e9')
  with tempfile.TemporaryDirectory() as tmp:
   base=Path(tmp);root,value,digest,trial_sha=self.fixture(base)
   with self.assertRaisesRegex(ValueError,'hash differs'):runner.bound_component(base,root/'manifest.json')
   with patch.object(runner,'EXPECTED_COMPONENT_SHA',digest),patch.object(runner.component,'EXPECTED_TRIAL_SHA',trial_sha):
    binding=runner.bound_component(base,root/'manifest.json');runner.current(binding)
    (root/'message-0.txt').write_text('tampered')
    with self.assertRaises(ValueError):runner.current(binding)
    with self.assertRaises(ValueError):runner.bound_component(base,root/'manifest.json')

 def test_hash_consistent_changed_control_types_schema_messages_or_diagnosis_reject(self):
  for mode in ('root','controls','control-type','schema','message','diagnosis'):
   with self.subTest(mode=mode),tempfile.TemporaryDirectory() as tmp:
    base=Path(tmp);root,value,_,trial_sha=self.fixture(base)
    if mode=='root':value['containers_created']=False
    elif mode=='controls':value['controls']['correct']['models_evaluated']=True
    elif mode=='control-type':value['controls']['correct']['transport_fixture_passed']=1
    elif mode=='diagnosis':value['diagnosis']['holdout_passed']=False
    else:
     n='review-schema.json' if mode=='schema' else 'message-0.txt';p=root/n;p.write_text('{}' if mode=='schema' else 'changed')
     value['files'][n]=sha(p.read_bytes())
    raw=json.dumps(value).encode();(root/'manifest.json').write_bytes(raw)
    with patch.object(runner,'EXPECTED_COMPONENT_SHA',sha(raw)),patch.object(runner.component,'EXPECTED_TRIAL_SHA',trial_sha),self.assertRaises(ValueError):
     runner.bound_component(base,root/'manifest.json')

 def test_prepared_packets_are_fresh_bounded_and_do_not_expose_private_rubric_or_old_reviews(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);labels=[]
   class Controller:
    def gate(self,label,files):
     labels.append(label);cache=root/label;cache.mkdir()
     for name,text in files.items():(cache/name).write_text(text)
     return SimpleNamespace(cache=cache)
   cases=runner.prepare(Controller(),root);self.assertEqual(len(cases),5);self.assertEqual(len(labels),10)
   for case in cases:
    encoded=json.dumps(case['messages'])
    self.assertNotIn('expected_requirement_ids',encoded);self.assertNotIn('rubric',encoded)
    self.assertEqual(len(case['messages']),2)
    packet=json.loads(case['messages'][1]['content']);self.assertEqual(set(packet),{'source_sha256','requirements','source_lines','read_only_context'})
    self.assertEqual(packet['read_only_context'],{n:runner.escaped_task.BASELINE[n] for n in ('inventory.mjs','reservations.mjs')})
    self.assertNotIn(case['label'],packet)

 def test_request_has_fixed_budget_fresh_messages_schema_and_verified_effective_sampler(self):
  for exit_code in (0,1):
   with self.subTest(exit_code=exit_code),tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp);label,source,expected=calibration.fixtures()[0];case={'label':label,'source':source,'expected':expected,'messages':protocol.messages(source)}
    captured={}
    class Session:
     def wait(self,p,timeout):self.timeout=timeout
     def guard(self):pass
    class Process:
     returncode=exit_code
     def __init__(self,args,*,stdin,stdout,stderr):
      captured.update(json.loads(stdin.read()));stdout.write(json.dumps(reviewed(case)).encode());stdout.flush()
     def poll(self):return self.returncode
    with patch.object(runner.sp,'Popen',Process),patch.object(runner.sp,'run',return_value=SimpleNamespace(stdout=json.dumps(slots()).encode())):
     if exit_code:
      with self.assertRaisesRegex(ValueError,'transport failed'):runner.request(SimpleNamespace(session=Session()),'client',root,case)
     else:
      response,effective=runner.request(SimpleNamespace(session=Session()),'client',root,case)
      self.assertTrue(runner.grade(response,case)['passed']);self.assertEqual(effective['n_predict'],1024)
    self.assertEqual(captured['max_tokens'],1024);self.assertEqual(captured['messages'],case['messages']);self.assertFalse(captured['cache_prompt'])
    self.assertEqual(captured['response_format'],protocol.response_format(source));self.assertEqual(captured['temperature'],0)
    self.assertNotIn('expected',captured);self.assertNotIn('label',captured)

class RunnerTests(unittest.TestCase):
 def exercise(self,base,*,wrong=False,invalid=False,transport=False,cleanup=False,guard=False,prep=False):
  work=base/'trial';work.mkdir();events=[];requests=[]
  class Session:
   def guard(self):pass
  class Controller:
   session=Session()
   def __init__(self,*args,**kwargs):self.timeout=kwargs['timeout_seconds']
   def gate(self,label,files):
    events.append(label)
    if prep:raise ValueError('fixture preflight failure')
    cache=work/label;cache.mkdir()
    for n,t in files.items():(cache/n).write_text(t)
    return SimpleNamespace(cache=cache)
   def close(self):
    events.append('closed')
    if cleanup:raise ValueError('fixture cleanup failure')
  def request(controller,client,directory,case):
   requests.append(case)
   if transport:raise ValueError('fixture transport failure')
   r=reviewed(case,wrong)
   if invalid:r['choices'][0]['message']['content']='{}'
   (directory/'response.json').write_text(json.dumps(r))
   return r,{'fixture':True}
  with contextlib.ExitStack() as stack:
   stack.enter_context(patch.object(runner.engine_runtime,'Benchmark',Controller))
   ready=stack.enter_context(patch.object(runner.engine_runtime,'ready_engine',return_value='client'))
   stack.enter_context(patch.object(runner,'request',side_effect=request))
   stack.enter_context(patch.object(runner,'current',side_effect=ValueError('fixture prior changed') if guard else None))
   stack.enter_context(patch.object(runner.foundation,'guard'))
   stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
   result=runner.evaluate(base,work,{})
  return result,events,requests,ready.call_count

 def test_exactly_five_responses_without_author_repair_or_case_feedback(self):
  with tempfile.TemporaryDirectory() as tmp:
   result,events,requests,loads=self.exercise(Path(tmp))
   self.assertTrue(result['passed']);self.assertEqual(len(requests),5);self.assertEqual(result['model_calls_started'],5)
   self.assertEqual(loads,1);self.assertEqual(events[-1],'closed');self.assertEqual(result['metrics']['rubric_passes'],5)
   self.assertFalse(result['reviewer_qualified']);self.assertFalse(result['comment_accuracy_verified']);self.assertEqual(result['max_repairs'],0)
   self.assertTrue(result['models_evaluated']);self.assertTrue(result['owned_containers_cleaned']);self.assertFalse(result['worker_connected'])

 def test_wrong_or_invalid_model_replies_are_recorded_without_retry_or_hidden_failure(self):
  for options in ({'wrong':True},{'invalid':True}):
   with self.subTest(options=options),tempfile.TemporaryDirectory() as tmp:
    result,events,requests,_=self.exercise(Path(tmp),**options)
    self.assertFalse(result['passed']);self.assertEqual(len(requests),5)
    if options.get('wrong'):
     self.assertEqual(result['metrics']['false_positive_cases'],1);self.assertEqual(result['metrics']['false_negative_cases'],4)
    else:self.assertEqual(result['metrics']['protocol_invalid'],5)

 def test_preflight_transport_cleanup_and_final_guard_failures_cannot_pass(self):
  for option in ('prep','transport','cleanup','guard'):
   with self.subTest(option=option),tempfile.TemporaryDirectory() as tmp:
    result,events,requests,loads=self.exercise(Path(tmp),**{option:True})
    self.assertFalse(result['passed']);self.assertEqual(events.count('closed'),1)
    if option in ('prep','guard'):self.assertEqual(loads,0);self.assertFalse(requests)
    if option=='transport':self.assertEqual(len(requests),1)
    if option=='cleanup':self.assertTrue(result['calibration_passed']);self.assertIn('cleanup_error',result)

 def test_durable_attempt_marker_blocks_second_model_run(self):
  with tempfile.TemporaryDirectory() as tmp:
   base=Path(tmp);(base/'coder-tools').mkdir();(base/'fbm-coder-19').mkdir()
   argv=['review','--base',str(base),'--component-receipt',str(base/'unused')]
   with contextlib.ExitStack() as stack:
    stack.enter_context(patch.object(runner.os,'getuid',return_value=1001));stack.enter_context(patch.object(runner.os,'getgid',return_value=1001))
    stack.enter_context(patch.object(runner.foundation,'guard'));stack.enter_context(patch.object(runner,'bound_component',return_value={}))
    stack.enter_context(patch.object(runner.signal,'signal'));stack.enter_context(patch('sys.argv',argv))
    stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
    evaluate=stack.enter_context(patch.object(runner,'evaluate',return_value={'passed':False,'metrics':{}}))
    with self.assertRaises(SystemExit):runner.main()
    marker=base/'coder-tools/coder-66-once/attempt.json';saved=marker.read_bytes()
    with self.assertRaisesRegex(ValueError,'already has an attempt'):runner.main()
    self.assertEqual(marker.read_bytes(),saved);self.assertEqual(evaluate.call_count,1)

 def test_source_pin_chain_keeps_every_historical_task_runtime_and_editor_frozen(self):
  self.assertEqual(set(runner.verify_pins(Path(runner.__file__).parent)),runner.PINNED)
