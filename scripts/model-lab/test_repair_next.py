import inspect
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import repair_next as lab
from test_released_next import GateController


def host(fail=()):
    return {'passed': not fail, 'runtime_exit': 0, 'assertions': 100,
        'groups': [{'name': n, 'passed': n not in fail, 'error': 'Violation ' + n}
                   for n in sorted(lab.checks.GROUPS)]}


def changed(files, number=1):
    return {**files, 'keys.mjs': files['keys.mjs'] + '\n// repair ' + str(number) + '\n'}


class RepairTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.files = dict(lab.previous.previous.BASELINE)

    def run_workflow(self, results, audit=True, no_op=False):
        calls, feedback, evidence = [], [], {}
        def verify(label, files, seed):
            calls.append((label, seed))
            return host(lab.FAILURES) if label == 'opening' else results.pop(0)
        def author(number, files, result):
            feedback.append((number, result))
            return (files if no_op else changed(files, number)), {}
        with patch.object(lab.previous.previous, 'audit_passed', side_effect=lambda r: r['passed']):
            lab.workflow(self.files, (123, 456), verify, lambda *a: {'passed': audit}, author, evidence)
        return calls, feedback, evidence

    def test_one_repair_pass_runs_held_then_audit_without_second_call(self):
        calls, feedback, result = self.run_workflow([host(), host()])
        self.assertEqual(calls, [('opening',123),('repair-1',123),('repaired-held',456)])
        self.assertEqual(len(feedback), 1)
        self.assertTrue(result['task_checks_passed'])
        self.assertEqual(result['status'], 'awaiting_review')
        self.assertFalse(result['original_first_attempt_passed'])
        self.assertFalse(result['unseen_task_qualified'])

    def test_two_failures_end_budget_without_holdout(self):
        calls, feedback, result = self.run_workflow([host({'keys'}), host({'conservation'})])
        self.assertEqual(len(feedback), 2)
        self.assertEqual(feedback[1][1], host({'keys'}))
        self.assertEqual(len(calls), 3)
        self.assertFalse(result['task_checks_passed'])
        self.assertIn('Two-repair', result['stop_reason'])

    def test_second_repair_pass_can_advance(self):
        _, feedback, result = self.run_workflow([host({'keys'}), host(), host()])
        self.assertEqual(len(feedback), 2)
        self.assertTrue(result['task_checks_passed'])

    def test_held_failure_is_never_returned_for_repair(self):
        _, feedback, result = self.run_workflow([host(), host({'keys'})])
        self.assertEqual(len(feedback), 1)
        self.assertNotIn('expanded_identity', result)
        self.assertFalse(result['task_checks_passed'])

    def test_expanded_failure_cannot_request_another_completion(self):
        _, feedback, result = self.run_workflow([host(), host()], audit=False)
        self.assertEqual(len(feedback), 1)
        self.assertFalse(result['task_checks_passed'])

    def test_opening_mismatch_or_runtime_error_stops_before_generation(self):
        for opening in (host(), host({'keys'}), {'passed':False,'runtime_error':'timeout'},
                        {**host(lab.FAILURES), 'groups':[None] * 10}):
            with self.subTest(opening=opening), self.assertRaises(ValueError):
                lab.workflow(self.files, (1,2), lambda *a: opening, None,
                    lambda *a: self.fail('model called'), {})

    def test_unchanged_or_invalid_repair_is_not_retried(self):
        with self.assertRaisesRegex(ValueError, 'Unchanged'):
            self.run_workflow([], no_op=True)
        count = []
        def author(*a):
            count.append(1)
            return {'outside.mjs':'bad'}, {}
        with self.assertRaises(ValueError):
            lab.workflow(self.files,(1,2),lambda *a:host(lab.FAILURES),None,author,{})
        self.assertEqual(count,[1])

    def test_incomplete_second_result_is_not_feedback(self):
        with self.assertRaises(ValueError):
            self.run_workflow([{'runtime_error':'timeout','passed':False}])

    def test_packet_contains_only_public_contract_current_sources_and_failed_groups(self):
        report = host(lab.FAILURES)
        report['private_seed'] = 'PRIVATE-SEED-SENTINEL'
        report['reference_source'] = 'REFERENCE-SENTINEL'
        packet = lab.repair_packet(self.files, report)
        text = packet['messages'][1]['content']
        self.assertNotIn('PRIVATE-SEED-SENTINEL',text)
        self.assertNotIn('REFERENCE-SENTINEL',text)
        self.assertNotIn('invalid_quantities',text)
        for name, source in self.files.items():
            self.assertIn(name + '\n' + source, text)
        self.assertIn('Violation conservation',text)
        lab.validate_packet(packet)
        fixed = lab.previous.packet()
        self.assertEqual({k:v for k,v in packet.items() if k!='messages'},
                         {k:v for k,v in fixed.items() if k!='messages'})

    def test_actual_gate_scans_complete_messages_and_raw_sources_before_identical_wire(self):
        controller = GateController(self.root)
        packet = lab.repair_packet(self.files, host(lab.FAILURES))
        wire, binding = lab.release(controller,packet,self.files,'prompt')
        self.assertEqual(wire,json.dumps(packet).encode())
        self.assertEqual(binding,controller.gates[0].receipt['binding_sha256'])
        scanned = controller.scanned[0]
        for i,m in enumerate(packet['messages']):
            self.assertEqual(scanned[f'message-{i}.txt'],m['content'].encode())
        for n,s in self.files.items():
            self.assertEqual(scanned['candidate-'+n],s.encode())
        controller.guard()

    def test_secret_cache_tamper_and_oversized_line_stop_release(self):
        packet = lab.repair_packet(self.files,host(lab.FAILURES))
        def tamper(root):
            (root/'message-0.txt').write_text('changed')
            return {'exit_code':0,'findings':[]}
        for number,scan in enumerate((lambda _: {'exit_code':1,'findings':[{}]},tamper)):
            folder=self.root/str(number);folder.mkdir()
            with self.assertRaises(ValueError):
                lab.release(GateController(folder,scan),packet,self.files,'prompt')
        packet['messages'][0]['content']='x'*2001
        with self.assertRaises(ValueError):
            lab.release(GateController(self.root),packet,self.files,'long')

    def test_sampler_schema_budget_and_tool_expansion_rejected(self):
        for key,value in [('max_tokens',4096),('temperature',0),('tools',[]),('model','other')]:
            packet=lab.repair_packet(self.files,host(lab.FAILURES));packet[key]=value
            with self.assertRaises(ValueError):lab.validate_packet(packet)

    def test_engine_load_transaction_unchanged_apart_from_log(self):
        expected=inspect.getsource(lab.previous.ready_engine).replace('CODER-71','CODER-72').replace(
            'one publisher-sampled whole-file JSON completion','at most two test-informed repair completions')
        self.assertEqual(inspect.getsource(lab.ready_engine),expected)

    def checkpoint(self):
        root=self.root/Path(lab.PATH).parent;root.mkdir(parents=True)
        value={'stage':'coder-next-released-71','passed':False,'models_evaluated':True,
            'owned_containers_cleaned':True,'task_checks_passed':False,'max_candidate_generations':1,
            'author_generations_started':1,'max_feedback_repairs':0,'max_review_generations':0,
            'status':'blocked','development':host(lab.FAILURES),'controls':{},'files':{},
            'historical_comparison':{'sequences':[123,456]}}
        def save(name,data):
            p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
            value['files'][name]=lab.sha(data)
        for label in ('baseline','reference','reference-held'):
            result=host(lab.FAILURES if label=='baseline' else ())
            value['controls'][label]=result;save(label+'/host-verification.json',json.dumps(result).encode())
        for label,passed in [('reference-expanded',True),('alias-mutation',False)]:
            result={'passed':passed};value['controls'][label]=result
            save(label+'/identity-audit.json',json.dumps(result).encode())
        for n,s in self.files.items():save('edits/'+n,s.encode())
        response={'choices':[{'finish_reason':'stop','message':{'role':'assistant',
            'content':json.dumps({'files':self.files})}}]}
        save('author/response.json',json.dumps(response).encode())
        params={**lab.previous.sampling(),'n_predict':3072,'samplers':
            ['penalties','dry','top_n_sigma','top_k','typ_p','top_p','min_p','xtc','temperature']}
        save('author/sampling-slots.json',json.dumps([{'id':0,'is_processing':False,'params':params}]).encode())
        p=root/'manifest.json';p.write_text(json.dumps(value));return p

    def test_checkpoint_requires_exact_receipt_artifacts_and_response_source_agreement(self):
        receipt=self.checkpoint()
        with patch.object(lab,'SHA',lab.sha(receipt.read_bytes())),patch.object(
            lab.previous.previous,'audit_passed',side_effect=lambda r:r['passed']):
            files,seeds,binding=lab.bind_checkpoint(self.root)
            self.assertEqual(files,self.files);self.assertEqual(seeds,(123,456))
            self.assertTrue(binding['controls_reused'])
            (receipt.parent/'edits/keys.mjs').write_text('changed')
            with self.assertRaises(ValueError):lab.bind_checkpoint(self.root)
        with self.assertRaises(ValueError):lab.bind_checkpoint(self.root)

    def test_checkpoint_rejects_changed_effective_sampler_even_with_rebound_fixture_hash(self):
        receipt=self.checkpoint();value=json.loads(receipt.read_text())
        p=receipt.parent/'author/sampling-slots.json';slots=json.loads(p.read_text())
        slots[0]['params']['temperature']=0;p.write_text(json.dumps(slots))
        value['files']['author/sampling-slots.json']=lab.sha(p.read_bytes());receipt.write_text(json.dumps(value))
        with patch.object(lab,'SHA',lab.sha(receipt.read_bytes())),patch.object(
            lab.previous.previous,'audit_passed',side_effect=lambda r:r['passed']):
            with self.assertRaises(ValueError):lab.bind_checkpoint(self.root)

    def test_durable_new_marker_prevents_duplicate_and_keeps_old_attempt(self):
        for name in ('models','fbm-coder-19','coder-tools'):(self.root/name).mkdir()
        old=self.root/'coder-tools/coder-71-once';old.write_text('preserved')
        with patch('sys.argv',['repair','--base',str(self.root)]),patch.object(lab.acquisition,'guard'), \
             patch.object(lab,'bind_checkpoint',return_value=(self.files,(1,2),{})), \
             patch.object(lab.compatibility,'read_acquisition'),patch.object(lab.compatibility,'verify_images'), \
             patch.object(lab.reuse,'verify_oracle'),patch.object(lab,'evaluate',return_value={'passed':True}) as run:
            lab.main()
            with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(old.read_text(),'preserved')

    def test_cleanup_and_final_guard_failures_invalidate_otherwise_successful_task(self):
        for label in ('success','cleanup','guard'):
            work=self.root/label;work.mkdir()
            controller=SimpleNamespace(session=SimpleNamespace(source_guard=lambda:None),close=lambda:None)
            if label=='cleanup':controller.close=lambda:(_ for _ in ()).throw(RuntimeError())
            def workflow(*args):
                report=args[-1];report.update(task_checks_passed=True,status='awaiting_review')
                p=work/'author-1';p.mkdir();(p/'response.json').write_text(json.dumps({'usage':{'completion_tokens':1}}))
            with patch.object(lab,'RepairBenchmark',return_value=controller),patch.object(lab,'workflow',workflow), \
                 patch.object(lab.acquisition,'guard'),patch.object(lab.reuse,'verify_oracle'), \
                 patch.object(lab,'bind_checkpoint',return_value=(self.files,(1,2),{}),
                    side_effect=ValueError() if label=='guard' else None):
                result=lab.evaluate(self.root,work,self.files,(1,2),{})
            self.assertEqual(result['passed'],label=='success')
            self.assertFalse(result['model_qualified'])
            self.assertFalse(result['automatic_coding_enabled'])
            self.assertFalse(result['production_services_changed'])


if __name__=='__main__':unittest.main()
