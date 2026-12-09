import inspect
import io
import json
from pathlib import Path
import shutil
import subprocess as sp
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import audit_feedback_next as lab
from reservation_verifier import Protocol, Verifier
from test_repair_next import host


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()
        self.files=dict(lab.prior.previous.previous.REFERENCE)

    def fixture(self):
        root=self.root/Path(lab.PATH).parent;root.mkdir(parents=True)
        r={'stage':'coder-next-feedback-repair-72','passed':False,'models_evaluated':True,
            'owned_containers_cleaned':True,'task_checks_passed':False,'assisted_development':True,
            'repair_generations_started':2,'max_repair_generations':2,'max_review_generations':0,
            'status':'blocked','original_first_attempt_passed':False,'unseen_task_qualified':False,
            'stop_reason':'Two-repair development budget ended','repairs':[],'checkpoint':{},
            'opening':host(lab.prior.FAILURES),'files':{}}
        def save(name,data):
            p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
            r['files'][name]=lab.sha(data)
        save('opening/host-verification.json',json.dumps(r['opening']).encode())
        for number,failed in enumerate(lab.EXPECTED,1):
            result=host(failed);metadata={}
            r['repairs'].append({'number':number,'development':result,'author':metadata})
            save(f'repair-{number}/host-verification.json',json.dumps(result).encode())
            for n,s in self.files.items():save(f'candidate-{number}/'+n,s.encode())
            request=lab.prior.repair_packet(self.files,host(lab.prior.FAILURES))
            data=json.dumps(request).encode();save(f'author-{number}/request.json',data)
            metadata['request_sha256']=lab.sha(data)
            usage={'completion_tokens':10,'prompt_tokens':20,'total_tokens':30}
            response={'choices':[{'finish_reason':'stop','message':{'role':'assistant',
                'content':json.dumps({'files':self.files})}}],'usage':usage}
            data=json.dumps(response).encode();save(f'author-{number}/response.json',data)
            metadata.update(response_sha256=lab.sha(data),usage=usage)
            params={**lab.prior.previous.sampling(),'n_predict':3072,'samplers':
                ['penalties','dry','top_n_sigma','top_k','typ_p','top_p','min_p','xtc','temperature']}
            save(f'author-{number}/sampling-slots.json',json.dumps([
                {'id':0,'is_processing':False,'params':params}]).encode())
        path=root/'manifest.json';path.write_text(json.dumps(r));return path,r

    def binding(self,path):
        return patch.object(lab,'SHA',lab.sha(path.read_bytes()))

    def test_exact_saved_receipt_artifacts_reports_response_and_sampler_are_bound(self):
        p,r=self.fixture()
        with self.binding(p),patch.object(lab.prior,'bind_checkpoint',return_value=(self.files,(1,2),{})):
            candidates,seed,binding=lab.bind_saved(self.root)
            self.assertEqual(candidates,[self.files,self.files]);self.assertEqual(seed,1)
            self.assertEqual(binding['sha256'],lab.sha(p.read_bytes()))
            (p.parent/'candidate-2/keys.mjs').write_text('tampered')
            with self.assertRaises(ValueError):lab.bind_saved(self.root)
        with self.assertRaises(ValueError):lab.bind_saved(self.root)

    def test_rebound_fixture_with_different_source_response_or_sampling_is_rejected(self):
        for kind in ('source','sampler','usage','held'):
            folder=self.root/kind;folder.mkdir();old=self.root;self.root=folder
            p,r=self.fixture()
            if kind=='held':r['held_sequence']=host()
            elif kind=='usage':r['repairs'][1]['author']['usage']={'completion_tokens':9}
            else:
                name='candidate-2/keys.mjs' if kind=='source' else 'author-2/sampling-slots.json'
                q=p.parent/name
                if kind=='source':q.write_text(self.files['keys.mjs']+'\n// unrelated\n')
                else:
                    slots=json.loads(q.read_text());slots[0]['params']['temperature']=0
                    q.write_text(json.dumps(slots))
                r['files'][name]=lab.sha(q.read_bytes())
            p.write_text(json.dumps(r))
            with self.binding(p),patch.object(lab.prior,'bind_checkpoint',return_value=(self.files,(1,2),{})):
                with self.assertRaises(ValueError):lab.bind_saved(self.root)
            self.root=old

    def test_replay_requires_clean_reference_and_exact_failure_patterns(self):
        events=[]
        def verify(label,*args):
            events.append(label)
            return host() if label=='reference' else host(lab.EXPECTED[int(label[-1])-1])
        def probe(label,*args):
            events.append(label)
            return {'collision':label!='reference-nul'}
        controller=SimpleNamespace(gate=lambda l,f:f,verify=verify,probe=probe)
        report={};lab.replay(controller,[self.files,self.files],1,report)
        self.assertEqual(events,['reference','reference-nul','replay-1','nul-1','replay-2','nul-2'])
        self.assertTrue(report['diagnostic_verified'])
        controller.verify=lambda *a:host({'keys'})
        with self.assertRaises(ValueError):lab.replay(controller,[self.files,self.files],1,{})

    def test_unconfirmed_collision_and_incomplete_runtime_do_not_pass_diagnostic(self):
        for mode in ('no-collision','runtime'):
            controller=SimpleNamespace(gate=lambda l,f:f,
                verify=lambda l,*a:host() if l=='reference' else (
                    {'passed':False,'runtime_error':'timeout'} if mode=='runtime' else host(lab.EXPECTED[0])),
                probe=lambda l,*a:{'collision':False})
            with self.assertRaises(ValueError):lab.replay(controller,[self.files,self.files],1,{})

    def local_worker(self,files,callback):
        if not shutil.which('node'):self.skipTest('Node required for actual frozen-runtime controls')
        candidate=self.root/'candidate';candidate.mkdir()
        for n,s in files.items():(candidate/n).write_text(s)
        worker=Path(lab.benchmark.__file__).parent/'reservation-benchmark/worker.mjs'
        process=sp.Popen(['node','--max-old-space-size=64','--experimental-vm-modules',str(worker),str(candidate)],
            stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.DEVNULL,bufsize=0)
        try:
            result=callback(Protocol(process))
            process.stdin.close();self.assertEqual(process.wait(timeout=10),0)
            return result
        finally:
            if process.poll() is None:process.kill();process.wait(timeout=5)
            process.stdout.close()
            if not process.stdin.closed:process.stdin.close()

    def test_actual_frozen_runtime_reference_distinguishes_nul_pairs(self):
        result=self.local_worker(self.files,lab.nul_probe)
        self.assertFalse(result['collision']);self.assertNotEqual(result['pairs'][0],result['pairs'][1])

    def test_actual_frozen_runtime_saved_key_strategy_collides(self):
        files={**self.files,'keys.mjs':self.files['keys.mjs'].replace(
            'return JSON.stringify([owner, requestId]);',
            "return '\\x00' + owner + '\\x00' + requestId + '\\x00';")}
        self.assertNotEqual(files,self.files)
        result=self.local_worker(files,lab.nul_probe)
        self.assertTrue(result['collision']);self.assertEqual(result['keys'][0],result['keys'][1])

    def test_actual_frozen_runtime_reference_passes_interleaved_rollback(self):
        self.local_worker(self.files,lambda p:Verifier(p,0).rollback_interleaving())

    def test_actual_frozen_runtime_snapshot_rollback_reproduces_stock_failure(self):
        source=self.files['inventory.mjs']
        # A controlled mutation reproduces the saved catch branch; never edits the frozen oracle.
        self.assertIn('this.levels.set(sku, this.stock(sku) + quantity);',source)
        files={**self.files,'inventory.mjs':source.replace(
            'this.levels.set(sku, this.stock(sku) + quantity);','this.levels.set(sku, available);')}
        with self.assertRaisesRegex(AssertionError,'Rollback lost stock'):
            self.local_worker(files,lambda p:Verifier(p,0).rollback_interleaving())

    def test_probe_has_private_readonly_bounded_runtime_profile(self):
        gate=SimpleNamespace(cache=self.root)
        audit=lab.SavedAudit.__new__(lab.SavedAudit);audit.work=self.root;audit.runner=self.root/'worker.mjs'
        (self.root/'probe').mkdir();created=[]
        audit.session=SimpleNamespace(create=lambda *a,**k:created.append((a,k)) or 'owned',
            guard=lambda:None,wait=lambda *a:None)
        process=SimpleNamespace(stdin=io.BytesIO(),stdout=io.BytesIO(),poll=lambda:0)
        def docker(*args):
            return json.dumps([{'State':{'Running':False,'OOMKilled':False,'ExitCode':0}}]) if args[0]=='inspect' else ''
        with patch.object(lab.sp,'Popen',return_value=process),patch.object(lab,'Protocol'), \
             patch.object(lab,'nul_probe',return_value={'collision':True}),patch.object(lab.isolation,'docker',docker):
            audit.probe('probe',gate)
        args,kwargs=created[0]
        self.assertEqual(args[1],lab.isolation.NODE)
        self.assertEqual(kwargs['memory'],512*1024**2);self.assertEqual(kwargs['cpus'],2)
        self.assertEqual(kwargs['mounts'],{'/candidate':(str(self.root),False),'/runner.mjs':(str(audit.runner),False)})
        self.assertNotIn('network',kwargs)

    def test_audit_does_not_load_model_or_generate_and_cleanup_guard_failures_block_pass(self):
        for mode in ('success','cleanup','guard'):
            work=self.root/mode;work.mkdir()
            controller=SimpleNamespace(session=SimpleNamespace(source_guard=lambda:None),close=lambda:None)
            if mode=='cleanup':controller.close=lambda:(_ for _ in ()).throw(RuntimeError())
            with patch.object(lab,'SavedAudit',return_value=controller), \
                 patch.object(lab,'replay',side_effect=lambda c,f,s,r:r.update(diagnostic_verified=True,completed=True)), \
                 patch.object(lab.acquisition,'guard'),patch.object(lab.reuse,'verify_oracle'), \
                 patch.object(lab,'bind_saved',return_value=([self.files,self.files],1,{}),
                    side_effect=ValueError() if mode=='guard' else None), \
                 patch.object(lab.prior,'ready_engine') as engine,patch.object(lab.prior,'generate') as generate:
                report=lab.evaluate(self.root,work,[self.files,self.files],1,{})
            engine.assert_not_called();generate.assert_not_called()
            self.assertEqual(report['passed'],mode=='success')
            self.assertFalse(report['models_evaluated']);self.assertEqual(report['model_generations'],0)
            self.assertFalse(report['candidate_qualified']);self.assertFalse(report['automatic_coding_enabled'])

    def test_new_marker_keeps_original_repair_budget_spent(self):
        for name in ('models','coder-tools','fbm-coder-19'):(self.root/name).mkdir()
        old=self.root/'coder-tools/coder-72-once';old.write_text('preserved')
        with patch('sys.argv',['audit','--base',str(self.root)]),patch.object(lab.acquisition,'guard'), \
             patch.object(lab.reuse,'verify_oracle'),patch.object(lab,'bind_saved',return_value=([],1,{})), \
             patch.object(lab,'evaluate',return_value={'passed':True}) as evaluate:
            lab.main()
            with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(evaluate.call_count,1)
        self.assertEqual(old.read_text(),'preserved')


if __name__=='__main__':unittest.main()
