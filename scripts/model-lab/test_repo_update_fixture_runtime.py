import json
from pathlib import Path
import subprocess as sp
import tempfile
import unittest
from unittest.mock import patch
import repo_update_fixture_runtime as runtime
import qualify_repo_update as lab


class FixtureRuntimeTests(unittest.TestCase):
    def test_socket_visible_requires_docker_and_never_falls_back(self):
        self.assertEqual(runtime.mode('/usr/bin/docker',True),'docker')
        with self.assertRaises(ValueError):runtime.mode(None,True)
    def test_docker_available_uses_isolation_even_without_local_socket(self):
        self.assertEqual(runtime.mode('/usr/bin/docker',False),'docker')
        self.assertEqual(runtime.mode(None,False),'host-trusted-fixture')
    def test_pinned_docker_command_has_only_readonly_source_and_runner_mounts(self):
        args=runtime.command('/usr/bin/docker','owned','/tmp/source','/tmp/runner')
        self.assertEqual(runtime.IMAGE,lab.runtime.IMAGE)
        self.assertNotEqual(runtime.IMAGE,lab.old.isolation.NODE)
        self.assertIn('--entrypoint=node',args)
        self.assertEqual(args[-1],lab.runtime.SCRATCH)
        self.assertIn(lab.runtime.SCRATCH+':'+lab.runtime.SCRATCH_OPTIONS,args)
        self.assertIn('-i',args)  # Keep the request pipe open after the ready frame.
        for option in ('--pull=never','--network=none','--read-only','--cap-drop=ALL','no-new-privileges','65534:65534','--memory=256m','--memory-swap=256m','--pids-limit=64'):self.assertIn(option,args)
        mounts=[args[i+1] for i,x in enumerate(args) if x=='--mount'];self.assertEqual(len(mounts),2);self.assertTrue(all(x.endswith(',readonly') for x in mounts))
        self.assertNotIn('docker.sock',' '.join(args));self.assertIn('/tmp:rw,nosuid,nodev,size=64m',args)
    def test_shell_image_inspection_rejects_wrong_identity_platform_and_cardinality(self):
        row={'Id':runtime.IMAGE,'Architecture':'amd64','Os':'linux'}
        self.assertEqual(lab.runtime.verify_image(lambda *a:json.dumps([row]))['id'],runtime.IMAGE)
        for rows in ([],[row,row],[dict(row,Id=lab.old.isolation.NODE)],[dict(row,Architecture='arm64')],[dict(row,Os='windows')]):
            with self.assertRaises(ValueError):lab.runtime.verify_image(lambda *a:json.dumps(rows))
    def test_actual_scratch_inspection_rejects_missing_noexec_and_unbounded_mount(self):
        expected=lab.runtime.SCRATCH_OPTIONS
        lab.runtime.verify_scratch({'HostConfig':{'Tmpfs':{lab.runtime.SCRATCH:expected}}})
        for value in (None,expected.replace('exec,','noexec,'),expected.replace('size=64m,','')):
            with self.assertRaises(ValueError):lab.runtime.verify_scratch({'HostConfig':{'Tmpfs':{} if value is None else {lab.runtime.SCRATCH:value}}})
    def test_worker_rejects_an_unapproved_scratch_root_before_readiness(self):
        result=sp.run(['node',str(lab.ROOT/'update-worker.mjs'),'/unused','/unapproved'],capture_output=True,timeout=5)
        self.assertEqual(result.returncode,2);self.assertNotIn(b'BMC_BENCH',result.stdout)
    def test_owned_cleanup_uses_exact_name_and_label(self):
        with patch.object(runtime.sp,'run',side_effect=[type('R',(),{'stdout':b'a'*64+b'\n'})(),None]) as call:
            runtime.cleanup('docker','owned')
            self.assertIn('name=^/owned$',call.call_args_list[0].args[0]);self.assertIn('label='+runtime.LABEL,call.call_args_list[0].args[0])
            self.assertEqual(call.call_args_list[1].args[0],['docker','rm','-f','a'*64])
    def test_cleanup_rejects_ambiguous_or_malformed_identity(self):
        for raw in (b'invalid\n',b'a'*64+b'\n'+b'b'*64):
            with patch.object(runtime.sp,'run',return_value=type('R',(),{'stdout':raw})()) as call:
                with self.assertRaises(ValueError):runtime.cleanup('docker','owned')
                self.assertEqual(call.call_count,1)
    def test_unchanged_worker_refuses_visible_socket_before_ready(self):
        worker=lab.ROOT/'update-worker.mjs'
        script="import fs from 'node:fs'; import {syncBuiltinESMExports} from 'node:module'; const exists=fs.existsSync; fs.existsSync=p=>p==='/var/run/docker.sock'||exists(p); syncBuiltinESMExports(); await import("+json.dumps(worker.as_uri())+");"
        result=sp.run(['node','--input-type=module','-e',script],capture_output=True,timeout=5)
        self.assertEqual(result.returncode,2);self.assertNotIn(b'BMC_BENCH',result.stdout)

if __name__=='__main__':unittest.main()
