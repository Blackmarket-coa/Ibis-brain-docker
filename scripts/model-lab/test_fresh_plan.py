import copy
import itertools
import json
from pathlib import Path
import shutil
import subprocess as sp
import tempfile
import unittest
from unittest.mock import patch
import qualify_fresh_plan as lab
from reservation_verifier import Protocol
import test_coding_episode as fixture


class FreshPlanTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        outer=self
        class Controller(fixture.Controller):
            def __init__(self,base,work):
                super().__init__(work);self.runner=work/'plan-worker.mjs';self.executions=0;self.counts={'public':0,'independent':0}
            def verify_plan(self,label,gate,private=False):
                gate.current();gate.verify_copy();self.executions+=1;self.counts['independent' if private else 'public']+=1
                return outer.verify_node((gate.cache/lab.task.NAME).read_text(),private)
        self.Controller=Controller
    def verify_node(self,source,private=False):
        if not shutil.which('node'):self.fail('Node required for planner controls')
        folder=Path(tempfile.mkdtemp(dir=self.root));(folder/lab.task.NAME).write_text(source)
        process=sp.Popen(['node','--max-old-space-size=64','--experimental-vm-modules',str(lab.ROOT/'plan-worker.mjs'),str(folder)],stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.DEVNULL,bufsize=0)
        try:
            result=lab.task.Verifier(Protocol(process),private).run();process.stdin.close();self.assertEqual(process.wait(timeout=10),0);result['runtime_exit']=0;return result
        finally:
            if process.poll() is None:process.kill();process.wait(timeout=5)
            process.stdout.close()
            if not process.stdin.closed:process.stdin.close()
    def test_actual_node_reference_passes_public_and_independent_groups(self):
        for private in (False,True):
            r=self.verify_node(lab.task.REFERENCE,private);self.assertTrue(lab.task.complete(r,private));self.assertGreater(r['assertions'],100)
    def test_fresh_frozen_arrays_are_valid_without_requiring_mutability(self):
        source=lab.task.REFERENCE.replace('return out;', 'return Object.freeze(out);')
        self.assertTrue(lab.task.complete(self.verify_node(source)))
        self.assertTrue(lab.task.complete(self.verify_node(source,True),True))
    def test_baseline_fails_both_oracles(self):
        for private in (False,True):self.assertFalse(lab.task.complete(self.verify_node(lab.task.BASELINE,private),private))
    def test_each_mutation_fails_its_intended_public_group_and_independent_oracle(self):
        groups={'lexical-ties':'stable_ready_order','duplicate-deps':'duplicate_dependencies','partial-cycle':'cycles','case-fold':'identity','mutate-input':'nonmutation'}
        for label,group in groups.items():
            with self.subTest(label=label):
                r=self.verify_node(lab.task.MUTATIONS[label]);self.assertFalse(lab.task.complete(r));self.assertFalse(next(g['passed'] for g in r['groups'] if g['name']==group))
                self.assertFalse(lab.task.complete(self.verify_node(lab.task.MUTATIONS[label],True),True))
    def test_heap_oracle_matches_exhaustive_spec_for_every_three_node_graph(self):
        names=['c','a','b'];edges=[(a,b) for a in names for b in names if a!=b]
        for mask in range(64):
            deps={name:[] for name in names}
            for i,(a,b) in enumerate(edges):
                if mask&(1<<i):deps[a].append(b)
            tasks=lab.task.graph(names,deps)
            try:expected=lab.task.exhaustive(tasks)
            except ValueError:
                with self.assertRaises(ValueError):lab.task.oracle(tasks)
            else:self.assertEqual(lab.task.oracle(tasks),expected)
    def test_newly_ready_earlier_node_preempts_existing_ready_queue(self):
        tasks=lab.task.graph(['a','b','c'],{'a':['b']});self.assertEqual(lab.task.oracle(tasks),['b','a','c'])
        fifo=lab.task.REFERENCE.replace('const next = tasks.find', 'const next = [...tasks].reverse().find')
        self.assertFalse(lab.task.complete(self.verify_node(fifo)))
    def test_async_function_is_not_accepted_as_synchronous_plan(self):
        with self.assertRaises(ValueError):self.verify_node(lab.task.REFERENCE.replace('export function','export async function'))
    def test_initialization_loop_is_bounded(self):
        with self.assertRaises(ValueError):self.verify_node('while(true){}; export function planTasks(tasks){return [];}')
    def test_call_loop_is_bounded_and_cannot_masquerade_as_valid_rejection(self):
        r=self.verify_node('export function planTasks(tasks){while(true){}}')
        self.assertFalse(r['passed']);self.assertTrue(all(not g['passed'] for g in r['groups']))
        with self.assertRaises(ValueError):lab.task.complete(r)
    def test_primitive_throw_does_not_satisfy_error_contract(self):
        source=lab.task.REFERENCE.replace("throw new Error('invalid tasks')", "throw 'invalid tasks'")
        r=self.verify_node(source);self.assertFalse(next(g['passed'] for g in r['groups'] if g['name']=='validation'))
    def test_rejection_after_mutating_input_fails_validation_observation(self):
        source="export function planTasks(tasks){if(Array.isArray(tasks))tasks.push({id:'bad',requires:[]});throw new Error('no');}"
        self.assertFalse(lab.task.complete(self.verify_node(source)))
    def test_stale_returned_array_is_detected(self):
        source=lab.task.REFERENCE.replace('export function planTasks(tasks) {','let saved;\nexport function planTasks(tasks) {\n  if (saved) return saved;').replace('return out;','saved=out; return out;')
        r=self.verify_node(source);self.assertFalse(next(g['passed'] for g in r['groups'] if g['name']=='fresh_results'))
    def test_strict_report_rejects_incomplete_duplicate_groups_and_wrong_truth(self):
        r=self.verify_node(lab.task.REFERENCE)
        for change in (lambda x:x['groups'].pop(),lambda x:x['groups'].__setitem__(0,copy.deepcopy(x['groups'][1])),lambda x:x.__setitem__('passed',False),lambda x:x.__setitem__('runtime_exit',True)):
            broken=copy.deepcopy(r);change(broken)
            with self.assertRaises(ValueError):lab.task.complete(broken)
    def test_all_fourteen_actual_node_controls_run_through_source_gates(self):
        controller=self.Controller(self.root,self.root);r=lab.controls(controller);self.assertTrue(r['intended_mutations_rejected']);self.assertEqual(controller.executions,14)
        self.assertEqual(set(r['public']),{'reference','baseline',*lab.task.MUTATIONS})
    def job(self,kind='pass'):
        work=self.root/'job';work.mkdir();outer=self
        class Controller(self.Controller):
            def close(self):
                super().close()
                if kind=='cleanup':raise ValueError('PRIVATE_SENTINEL')
            def verify_plan(self,label,gate,private=False):
                r=super().verify_plan(label,gate,private)
                if kind=='private' and label=='private-reference':r['passed']=False;r['groups'][0]['passed']=False
                return r
        guard=ValueError('changed') if kind=='guard' else None
        with patch.object(lab,'Benchmark',Controller),patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_previous',side_effect=guard,return_value={}):r=lab.evaluate(self.root,work,{})
        self.assertFalse(r['models_evaluated']);self.assertEqual(r['model_generations'],0);self.assertEqual(r['model_requests_started'],0)
        for key in ('model_qualified','candidate_qualified','worker_connected','automatic_coding_enabled','production_services_changed','source_edited','historical_attempt_changed'):self.assertFalse(r[key])
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(r));return r
    def test_offline_root_requires_all_controls_and_never_claims_model_quality(self):
        r=self.job();self.assertTrue(r['passed']);self.assertTrue(r['component_qualified']);self.assertEqual(r['status'],'offline_task_controls_only');self.assertEqual(r['actual_execution_counts'],{'public':7,'independent':7})
    def test_private_control_failure_blocks_root(self):self.assertFalse(self.job('private')['passed'])
    def test_cleanup_failure_blocks_root(self):self.assertFalse(self.job('cleanup')['passed'])
    def test_final_lineage_failure_blocks_root(self):self.assertFalse(self.job('guard')['passed'])
    def test_binding_bad_root_hash_stops_before_historical_reads(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.previous,'bind_audit') as earlier:
            with self.assertRaises(ValueError):lab.bind_previous(self.root)
            earlier.assert_not_called()
    def binding_fixture(self):
        files=lab.previous.snapshot();binding={};profile=lab.old.sha(json.dumps({'files':files,'audit_binding':binding},sort_keys=True).encode());source='reviewed fixture';source_sha=lab.old.sha(source.encode());sid='b'*64
        terminal={'origin':'host-derived-terminal-v1','snapshot_id':sid,'source_sha256':source_sha,'profile_sha256':profile,'acceptance_finalized':True,'development_passed':True,'independent_passed':True,'model_final_requested':False,'failed_groups':[]}
        r={'stage':'host-terminal-episode-93-94','passed':True,'integration_controls_passed':True,'actual_trial_enabled':True,
            'episode_completed':True,'development_passed':True,'independent_acceptance_passed':True,'models_evaluated':True,
            'model_requests_started':4,'model_responses_with_usage':4,'submissions_started':1,'repairs_used':0,
            'model_final_requested':False,'model_final_reporting_qualified':False,'model_qualified':False,'candidate_qualified':False,
            'automatic_coding_enabled':False,'worker_connected':False,'production_services_changed':False,'owned_containers_cleaned':True,
            'status':'awaiting_review','source_sha256':files,'audit_binding':binding,'profile_sha256':profile,'final_source_sha256':source_sha,
            'actual_model_execution_counts':{'snapshots':2,'parses':2,'behavioral':1},'terminal_receipt':terminal,'final_snapshot_id':sid}
        import test_fresh_cache as cache
        blobs={'actual-agent-revision-1/source/fresh-cache.mjs':source.encode(),'host-terminal.json':json.dumps(terminal).encode(),
            'test-run-7/host-verification.json':json.dumps(cache.report()).encode(),'final-independent/host-verification.json':json.dumps(fixture.final_report()).encode()}
        r['files']={n:lab.old.sha(v) for n,v in blobs.items()};blobs[lab.PATH]=json.dumps(r).encode();return blobs,source_sha
    def test_exact_previous_host_terminal_and_actual_reports_are_bound(self):
        blobs,source_sha=self.binding_fixture();reader=lab.old.reuse.read_artifact
        with patch.object(lab,'SHA',lab.old.sha(blobs[lab.PATH])),patch.object(lab,'SOURCE_SHA',source_sha),patch.object(lab.previous,'bind_audit',return_value=('',{})),patch.object(lab.old.reuse,'read_artifact',side_effect=lambda root,name:blobs[name] if name in blobs else reader(root,name)):
            binding=lab.bind_previous(self.root);self.assertTrue(binding['historical_failures_preserved'])
            blobs['host-terminal.json']+=b' '
            with self.assertRaises(ValueError):lab.bind_previous(self.root)
    def test_fresh_marker_preserves_old_success_and_never_loads_model(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        old=self.root/'coder-tools/coder-94-once';old.write_text('preserved')
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_previous',return_value={}),patch.object(lab.old.compatibility,'verify_images'),patch.object(lab,'evaluate',return_value={'passed':True}) as run,patch.object(lab.previous,'ready_engine',side_effect=AssertionError('No model')):
            with patch('sys.argv',['plan','--base',str(self.root)]):
                lab.main()
                with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(old.read_text(),'preserved')
    def test_no_actual_model_mode_or_context_contains_test_answers(self):
        source=(lab.ROOT/'qualify_fresh_plan.py').read_text();self.assertNotIn("add_argument('--with-model'",source)
        self.assertNotIn(lab.task.REFERENCE,lab.task.CONTRACT);self.assertNotIn('exhaustive_small_graphs',lab.task.CONTRACT)
        self.assertNotIn('fresh_plan_task', (lab.ROOT/'plan-worker.mjs').read_text())

if __name__=='__main__':unittest.main()
