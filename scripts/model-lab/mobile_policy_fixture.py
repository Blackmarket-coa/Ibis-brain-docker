"""Unit-fixture launcher: never expose host Docker sockets to the module worker.

Only trusted unit-test control sources use the host fallback when Docker and sockets are absent.
Actual qualification remains container-only; unit fixtures never get host sockets.
"""
from contextlib import contextmanager
from pathlib import Path
import re
import shutil
import subprocess as sp
import tempfile
import uuid

from qualify_repo_native import old
IMAGE=old.isolation.NODE
LABEL='bmc.owner=mobile-policy-unit-fixture'


def mode(docker,visible_socket):
    if docker:return 'docker'
    if visible_socket:raise ValueError('Docker socket visible but isolated fixture runtime is unavailable')
    return 'host-trusted-fixture'


def selected():
    docker=shutil.which('docker');visible=any(Path(p).exists() for p in ('/var/run/docker.sock','/run/docker.sock'))
    return mode(docker,visible),docker


def command(docker,name,source,runner):
    return [docker,'run','-i','--rm','--pull=never','--name',name,'--label',LABEL,'--network=none','--read-only',
        '--cap-drop=ALL','--security-opt','no-new-privileges','--security-opt','label=disable','--user','65534:65534',
        '--cpus=1','--memory=256m','--memory-swap=256m','--pids-limit=64','--tmpfs','/tmp:rw,nosuid,nodev,size=64m',
        '--mount',f'type=bind,src={source},dst=/candidate,readonly',
        '--mount',f'type=bind,src={runner},dst=/runner.mjs,readonly','--entrypoint=node',IMAGE,
        '--max-old-space-size=128','--experimental-vm-modules','/runner.mjs','/candidate']


def cleanup(docker,name):
    result=sp.run([docker,'ps','-aq','--filter','name=^/'+name+'$','--filter','label='+LABEL],capture_output=True,check=True,timeout=15)
    ids=result.stdout.decode().split()
    if len(ids)>1 or any(not re.fullmatch('[a-f0-9]{12,64}',value) for value in ids):raise ValueError('Unexpected owned unit fixture containers')
    for identifier in ids:sp.run([docker,'rm','-f',identifier],capture_output=True,check=True,timeout=15)


@contextmanager
def launch(source,worker):
    selection,docker=selected();source=Path(source);worker=Path(worker)
    name='bmc-mobile-policy-unit-'+uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix='mobile-policy-unit-harness.') as folder,tempfile.TemporaryFile() as err:
        if selection=='docker':
            # Change permissions only on this test's disposable approved source copy.
            source.chmod(0o755)
            for p in source.rglob('*'):p.chmod(0o755 if p.is_dir() else 0o644)
            runner=Path(folder)/'runner.mjs';runner.write_bytes(worker.read_bytes());runner.chmod(0o644)
            args=command(docker,name,source,runner)
        else:
            node=shutil.which('node')
            if not node:raise ValueError('Node required for trusted local unit fixtures')
            args=[node,'--max-old-space-size=128','--experimental-vm-modules',str(worker),str(source)]
        process=sp.Popen(args,stdin=sp.PIPE,stdout=sp.PIPE,stderr=err,bufsize=0)
        try:yield process
        except BaseException as error:
            err.seek(0);detail=err.read(2048).decode(errors='replace')
            error.add_note('Mobile policy fixture runtime='+selection+'; exit='+str(process.poll())+'; bounded startup stderr='+detail)
            raise
        finally:
            try:
                if selection=='docker':cleanup(docker,name)
            finally:
                if process.poll() is None:process.kill();process.wait(timeout=5)
                process.stdout.close()
                if not process.stdin.closed:process.stdin.close()


if __name__=='__main__':
    print('Mobile policy unit-test runtime:',selected()[0])
