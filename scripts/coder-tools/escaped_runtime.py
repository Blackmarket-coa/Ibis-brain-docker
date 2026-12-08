"""Same qualified record transaction; only the host oracle is selected for CODER-64."""
import json
import subprocess as sp
import csv_runtime as legacy
import qualify_fresh_csv as historical
import qualify_model_tools as isolation
from record_runtime import RecordRuntime, RecordProtocol
from escaped_verifier import Verifier

class EscapedRuntime(RecordRuntime):
    def verify(self,label,gate,data):
        if historical.sha(historical.serialized(data))!=self.dataset_hashes.get(data['split']):
            raise ValueError('Unexpected record dataset')
        directory=self.work/label
        identifier=self.session.create(label,isolation.NODE,['-i','--mount',
            f'type=bind,src={gate.cache},dst=/candidate,readonly','--mount',
            f'type=bind,src={self.runner},dst=/runner.mjs,readonly'],
            ['node','--max-old-space-size=128','--experimental-vm-modules','/runner.mjs','/candidate'],
            mounts={'/candidate':(str(gate.cache),False),'/runner.mjs':(str(self.runner),False)},memory=512*1024**2,cpus=2)
        process=None;protocol=None;result=None;failed=None
        try:
            with (directory/'runtime.log').open('wb') as err:
                process=sp.Popen(['docker','start','--attach','--interactive',identifier],stdin=sp.PIPE,stdout=sp.PIPE,stderr=err,bufsize=0)
                protocol=RecordProtocol(process,self.session.guard,initialize=False)
                protocol.initialize()
                result=Verifier(protocol,data).run()
                process.stdin.close()
                try:self.session.wait(process,15)
                except (ValueError,TimeoutError):failed='runtime_exit_or_shutdown_deadline'
        except legacy.RuntimeFailure as error:failed=error.kind
        finally:
            before=self.owned_state(identifier)
            (directory/'state-before-stop.json').write_text(json.dumps(before,indent=2)+'\n')
            isolation.docker('stop','-t','2',identifier)
            if process is not None:
                if process.poll() is None:
                    try:process.wait(timeout=10)
                    except sp.TimeoutExpired:process.kill();process.wait(timeout=5)
                for stream in (process.stdin,process.stdout):
                    if stream is not None:stream.close()
            after=self.owned_state(identifier)
            (directory/'state-after-stop.json').write_text(json.dumps(after,indent=2)+'\n')
        self.session.guard()
        if after['Running']:raise ValueError('Owned record runtime did not stop')
        if failed or before['Running'] or before.get('OOMKilled') or before['ExitCode']!=0:
            with (directory/'runtime.log').open('rb') as log:
                log.seek(0,2);log.seek(max(0,log.tell()-8192));tail=log.read(8192)
            result=legacy.failure_report(failed or 'nonzero_runtime_exit',before,tail,bool(protocol and protocol.ready))
        else:result.update(runtime_exit=0,outcome='completed',checks_completed=True,runtime_state=before)
        if protocol is not None:
            result['diagnostics']=protocol.diagnostics()
            if protocol.capabilities is not None:
                (directory/'capabilities.json').write_text(json.dumps(protocol.capabilities,indent=2)+'\n')
        (directory/'host-verification.json').write_text(json.dumps(result,indent=2)+'\n')
        print(label+': '+(result.get('runtime_failure',{}).get('kind') or ('passed' if result['passed'] else 'behavioral_failure')),flush=True)
        return result
