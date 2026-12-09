import copy
import inspect
import json
from pathlib import Path
import shutil
import subprocess as sp
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import compare_fresh_cache as lab
from reservation_verifier import Protocol
from test_released_next import GateController


def report(passed=True):
    return {'passed':passed,'runtime_exit':0,'assertions':1,
        'groups':[{'name':n,'passed':passed} for n in sorted(lab.task.GROUPS)]}


class FreshCacheTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name).resolve()

    def verify_node(self,text):
        if not shutil.which('node'):self.skipTest('Node required for executable cache oracle controls')
        folder=Path(tempfile.mkdtemp(dir=self.root));(folder/lab.task.NAME).write_text(text)
        process=sp.Popen(['node','--max-old-space-size=64','--experimental-vm-modules',str(lab.ROOT/'cache-worker.mjs'),str(folder)],
            stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.DEVNULL,bufsize=0)
        try:
            result=lab.task.Verifier(Protocol(process)).run()
            process.stdin.close();self.assertEqual(process.wait(timeout=10),0);result['runtime_exit']=0
            return result
        finally:
            if process.poll() is None:process.kill();process.wait(timeout=5)
            process.stdout.close()
            if not process.stdin.closed:process.stdin.close()

    def test_actual_runtime_reference_passes_all_eight_groups(self):
        result=self.verify_node(lab.task.REFERENCE)
        self.assertTrue(lab.task.complete(result));self.assertGreater(result['assertions'],100)

    def test_actual_runtime_baseline_fails_and_mutations_are_killed_by_intended_groups(self):
        baseline=self.verify_node(lab.task.BASELINE);self.assertFalse(lab.task.complete(baseline))
        for label,group in [('nul-key','identity'),('stale-publish','invalidate_pending'),('old-cleanup','late_cleanup'),('no-coalesce','coalescing')]:
            result=self.verify_node(lab.task.MUTATIONS[label]);self.assertFalse(lab.task.complete(result))
            self.assertFalse(next(g['passed'] for g in result['groups'] if g['name']==group),label)

    def test_fixed_packets_differ_only_in_explicit_guidance_and_are_feedback_free(self):
        baseline,guided=lab.packet('baseline'),lab.packet('guided')
        self.assertEqual({k:v for k,v in baseline.items() if k!='messages'},{k:v for k,v in guided.items() if k!='messages'})
        self.assertEqual(baseline['messages'][1],guided['messages'][1])
        self.assertNotIn(lab.guidance(),baseline['messages'][0]['content'])
        self.assertIn(lab.guidance(),guided['messages'][0]['content'])
        for p in (baseline,guided):
            text=json.dumps(p)
            self.assertNotIn(lab.task.REFERENCE,text);self.assertNotIn('host-verification.json',text)
            self.assertLess(len(text.encode()),48000)
            self.assertEqual(p['max_tokens'],3072)

    def test_actual_source_gate_releases_complete_messages_and_source_for_both_arms(self):
        for arm in ('baseline','guided'):
            folder=self.root/arm;folder.mkdir();controller=GateController(folder)
            wire,binding=lab.release(controller,arm)
            self.assertEqual(wire,json.dumps(lab.packet(arm)).encode());self.assertTrue(binding)
            scanned=controller.scanned[0]
            self.assertEqual(scanned['original-'+lab.task.NAME],lab.task.BASELINE.encode())
            self.assertEqual('guidance.txt' in scanned,arm=='guided')
            controller.guard()

    def test_secret_withdrawal_and_long_lines_stop_before_any_model_load(self):
        controller=GateController(self.root,lambda _:{'exit_code':1,'findings':[{}]})
        with self.assertRaises(ValueError):lab.release(controller,'guided')
        p=lab.packet('baseline');p['messages'][0]['content']='x'*2001
        with patch.object(lab,'packet',return_value=p),self.assertRaises(ValueError):
            lab.release(GateController(self.root),'baseline')

    def test_both_authors_finish_before_either_candidate_is_graded(self):
        events=[];r={}
        def author(arm):events.append('author-'+arm);return {lab.task.NAME:lab.task.BASELINE},{'arm':arm}
        def verify(label,files):events.append(label);return report(label.endswith('guided'))
        lab.compare(author,verify,r)
        self.assertEqual(events,['author-baseline','author-guided','candidate-baseline','candidate-guided'])
        self.assertEqual(r['author_generations_started'],2);self.assertEqual(r['max_repairs'],0)
        self.assertTrue(r['guided_task_passed']);self.assertFalse(r['baseline_task_passed'])
        self.assertEqual(r['status'],'awaiting_review');self.assertFalse(r['unseen_family_qualified'])

    def test_failed_or_invalid_candidates_do_not_get_repairs_or_feedback(self):
        calls=[];r={}
        def author(arm):calls.append(arm);return None,{'invalid':True}
        lab.compare(author,lambda *a:self.fail('invalid candidate executed'),r)
        self.assertEqual(calls,['baseline','guided']);self.assertTrue(r['comparison_completed'])
        self.assertFalse(r['guided_task_passed']);self.assertEqual(r['status'],'blocked')

    def test_infrastructure_exception_stops_without_reset_or_additional_call(self):
        calls=[]
        def author(arm):calls.append(arm);raise TimeoutError()
        with self.assertRaises(TimeoutError):lab.compare(author,None,{})
        self.assertEqual(calls,['baseline'])

    def test_controls_fail_before_author_if_reference_fails_or_mutation_survives(self):
        for bad in ('reference','nul-key'):
            def verify(label,files):return report(label=='reference' and bad!='reference' or label==bad and bad!='reference')
            with self.assertRaises(ValueError):lab.controls(verify,{})

    def test_one_file_schema_rejects_extra_path_truncated_output_imports_and_long_source(self):
        def response(files,finish='stop'):
            return {'choices':[{'finish_reason':finish,'message':{'role':'assistant','content':json.dumps({'files':files})}}]}
        self.assertEqual(lab.task.candidate(response({lab.task.NAME:lab.task.REFERENCE})),{lab.task.NAME:lab.task.REFERENCE})
        for files,finish in [({'other.mjs':'x'},'stop'),({lab.task.NAME:lab.task.REFERENCE},'length'),
            ({lab.task.NAME:'import x from "node:fs";'},'stop'),({lab.task.NAME:'x'*2001},'stop')]:
            with self.assertRaises(ValueError):lab.task.candidate(response(files,finish))

    def test_runtime_protocol_failure_is_not_complete_behavioral_report(self):
        for r in ({'passed':False,'runtime_error':'timeout'}, {**report(),'groups':[None]*8},
                  {**report(),'passed':False}):
            with self.assertRaises(ValueError):lab.task.complete(r)

    def test_engine_transaction_matches_qualified_load_except_logs(self):
        expected=inspect.getsource(lab.prior.ready_engine).replace('CODER-72','CODER-74').replace(
            'at most two test-informed repair completions','two fresh-context cache comparison completions')
        self.assertEqual(inspect.getsource(lab.ready_engine),expected)

    def test_cleanup_guard_or_no_guided_pass_blocks_receipt(self):
        for mode in ('success','cleanup','guard','failed'):
            work=self.root/mode;work.mkdir()
            controller=SimpleNamespace(session=SimpleNamespace(source_guard=lambda:None),close=lambda:None,verify_cache=lambda *a:report())
            if mode=='cleanup':controller.close=lambda:(_ for _ in ()).throw(RuntimeError())
            def compare(author,verify,r):
                r.update(comparison_completed=True,guided_task_passed=mode!='failed',status='awaiting_review')
                p=work/'author-baseline';p.mkdir();(p/'response.json').write_text(json.dumps({'usage':{'completion_tokens':1}}))
            with patch.object(lab,'CacheBenchmark',return_value=controller),patch.object(lab,'controls'), \
                 patch.object(lab,'release',return_value=(b'wire','binding')),patch.object(lab,'compare',compare), \
                 patch.object(lab.acquisition,'guard'),patch.object(lab.compatibility,'read_acquisition'), \
                 patch.object(lab,'bind_audit',return_value={},side_effect=ValueError() if mode=='guard' else None):
                r=lab.evaluate(self.root,work,{})
            self.assertEqual(r['passed'],mode=='success');self.assertFalse(r['model_qualified']);self.assertFalse(r['automatic_coding_enabled'])

    def test_durable_trial_marker_does_not_reset_spent_earlier_trials(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        old=self.root/'coder-tools/coder-72-once';old.write_text('spent')
        with patch('sys.argv',['compare','--base',str(self.root)]),patch.object(lab.acquisition,'guard'), \
             patch.object(lab,'bind_audit',return_value={}),patch.object(lab.compatibility,'read_acquisition'), \
             patch.object(lab.compatibility,'verify_images'),patch.object(lab.reuse,'verify_oracle'),patch.object(lab,'evaluate',return_value={'passed':True}) as run:
            lab.main()
            with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(old.read_text(),'spent')


    def test_exact_closed_audit_receipt_and_bound_reports_required_before_model_access(self):
        r={'stage':'coder-next-saved-audit-73','passed':True,'completed':True,'diagnostic_verified':True,
            'models_evaluated':False,'model_generations':0,'candidate_qualified':False,'model_qualified':False,
            'owned_containers_cleaned':True,'automatic_coding_enabled':False,'production_services_changed':False,
            'saved_binding':{},'files':{},'reference':{'passed':True},'reference_nul':{'collision':False},'repairs':[]}
        root=self.root/Path(lab.AUDIT_PATH).parent;root.mkdir(parents=True)
        def save(name,value):
            p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(value))
            r['files'][name]=lab.sha(p.read_bytes())
        save('reference/host-verification.json',r['reference']);save('reference-nul/nul-probe.json',r['reference_nul'])
        for n,failed in enumerate(lab.audit.EXPECTED,1):
            dev={'failed':sorted(failed)};probe={'collision':True}
            r['repairs'].append({'number':n,'development':dev,'nul_probe':probe})
            save(f'replay-{n}/host-verification.json',dev);save(f'nul-{n}/nul-probe.json',probe)
        p=root/'manifest.json';p.write_text(json.dumps(r))
        def failures(result):return set(result.get('failed',[]))
        with patch.object(lab,'AUDIT_SHA',lab.sha(p.read_bytes())),patch.object(lab.audit,'bind_saved',return_value=([],1,{})), \
             patch.object(lab.audit,'failures',side_effect=failures):
            binding=lab.bind_audit(self.root);self.assertEqual(binding['sha256'],lab.sha(p.read_bytes()))
            (root/'nul-2/nul-probe.json').write_text('{}')
            with self.assertRaises(ValueError):lab.bind_audit(self.root)
        with self.assertRaises(ValueError):lab.bind_audit(self.root)

    def test_candidate_unknown_import_cannot_link_in_actual_runtime(self):
        with self.assertRaises(ValueError):self.verify_node('import fs from "node:fs"; export class FreshCache {}')

    def test_synchronous_candidate_loop_hits_runtime_invocation_deadline(self):
        # Controlled local fixture; process is killed on any protocol failure.
        result=self.verify_node('export class FreshCache { read(){while(true){}} invalidate(){while(true){}} refresh(){while(true){}} }')
        self.assertFalse(lab.task.complete(result))



    def test_generation_uses_exact_released_request_and_records_invalid_source_without_retry(self):
        for arm in ('baseline','guided'):
            directory=self.root/arm;wire=json.dumps(lab.packet(arm)).encode();calls=[]
            response={'choices':[{'finish_reason':'stop','message':{'role':'assistant','content':'{"files":{"outside.mjs":"bad"}}'}}],
                'usage':{'completion_tokens':10,'prompt_tokens':20,'total_tokens':30}}
            def popen(args,**kwargs):
                calls.append(args);kwargs['stdout'].write(json.dumps(response).encode());kwargs['stdout'].flush()
                return SimpleNamespace(poll=lambda:0)
            session=SimpleNamespace(guard=lambda:None,wait=lambda *a:None)
            with patch.object(lab.sp,'Popen',side_effect=popen),patch.object(
                lab.prior.previous.previous.sampler,'effective_sampling',return_value={'verified':True}):
                files,metadata=lab.generate(session,'owned-client',directory,arm,wire)
            self.assertIsNone(files);self.assertEqual(len(calls),1)
            self.assertEqual((directory/'request.json').read_bytes(),wire)
            self.assertEqual(metadata['usage'],response['usage'])
            self.assertIn('candidate_validation_error_type',metadata)

    def test_changed_wire_packet_never_reaches_transport(self):
        with patch.object(lab.sp,'Popen') as start,self.assertRaises(ValueError):
            lab.generate(None,None,self.root/'author','baseline',b'changed')
        start.assert_not_called()


if __name__=='__main__':unittest.main()
