"""Future-only explicit profile and untrusted enum-only exception observations."""
import json
import subprocess as sp

import csv_runtime as legacy
import form_verifier
import qualify_fresh_csv as historical
import qualify_model_tools as isolation

PROFILE = 'bmc-record-ecmascript-v1'
PERMITTED = {
    **{n:'function' for n in ('String','Array','Object','Map','Set','RegExp','Number','Boolean','Uint8Array',
        'ArrayBuffer','parseInt','parseFloat','decodeURIComponent','encodeURIComponent','Error','TypeError',
        'RangeError','ReferenceError','URIError','SyntaxError','EvalError')},'JSON':'object','Math':'object'}
UNAVAILABLE = {n:'undefined' for n in ('TextDecoder','TextEncoder','Buffer','URL','URLSearchParams','fetch','setTimeout','setInterval')}
DENIED = {'process':'undefined','require':'undefined','global':'undefined','globalThis':'object','Function':'function',
          'eval':'function','WebAssembly':'object','console':'object'}
TYPES = {**PERMITTED,**UNAVAILABLE,**DENIED}
CATEGORIES = {'Error','TypeError','RangeError','ReferenceError','URIError','SyntaxError','EvalError','NonError'}


def validate_capabilities(frame):
    if (not isinstance(frame,dict) or set(frame)!={'event','profile','types','self_check'}
            or frame.get('event')!='capabilities' or frame.get('profile')!=PROFILE
            or frame.get('types')!=TYPES or frame.get('self_check') is not True):
        raise ValueError('Runtime capability manifest differs from the declared profile')
    return frame


def public_contract(frame):
    validate_capabilities(frame)
    return ('Runtime profile: '+PROFILE+'. Pure synchronous ECMAScript record functions only.\n'
        'Supported built-ins include: '+', '.join(PERMITTED)+'. URI decoding is available.\n'
        'Unavailable APIs: '+', '.join(UNAVAILABLE)+'. TextDecoder and TextEncoder are NOT provided. Do not assume Node/Web globals exist.\n'
        'Prohibited APIs even if observed: '+', '.join(DENIED)+'. String/wasm code generation is disabled; imports are limited to the three declared relative modules.\n'
        'A 250 ms synchronous operation deadline covers invocation, output checks and serialization. Docker is the security boundary.\n'
        'Exception categories are bounded candidate observations, not verified root causes. Messages, stacks, thrown values and hidden test inputs are not released.\n')


class RecordProtocol(legacy.CsvProtocol):
    def __init__(self,process,guard=lambda:None,*,initialize=True):
        self.process,self.buffer,self.ready=process,b'',False
        self.capabilities=None;self.expect_valid_input=False
        self.exception_categories=set();self.unexpected_exception_categories=set()
        def checked_guard():
            try:guard()
            except Exception as error:raise legacy.GuardFailure('Runtime authority/guard check failed') from error
        self.guard=checked_guard
        if initialize:self.initialize()

    def initialize(self):
        frame=self.read(5)
        try:self.capabilities=validate_capabilities(frame)
        except ValueError as error:raise legacy.RuntimeFailure('profile_mismatch') from error
        if self.read(5)!={'ready':True}:raise legacy.RuntimeFailure('initialization_failed')
        self.ready=True

    def call(self,op,**params):
        value=super().call(op,**params)
        if not isinstance(value,dict) or type(value.get('threw')) is not bool:
            raise legacy.RuntimeFailure('protocol_error')
        if value['threw']:
            category=value.get('exception_category')
            if set(value)!={'threw','exception_category'} or not isinstance(category,str) or category not in CATEGORIES:
                raise legacy.RuntimeFailure('protocol_error')
            self.exception_categories.add(category)
            if self.expect_valid_input:self.unexpected_exception_categories.add(category)
        elif 'exception_category' in value:raise legacy.RuntimeFailure('protocol_error')
        return value

    def diagnostics(self):
        return {'runtime_profile':PROFILE,'capabilities_validated':self.capabilities is not None,
                'exception_categories':sorted(self.exception_categories),
                'unexpected_exception_categories':sorted(self.unexpected_exception_categories),
                'scope':'Candidate exception observations; no messages, stacks, counts or root-cause claims.'}


class Verifier(form_verifier.Verifier):
    def valid(self,*args,**kwargs):
        before=self.p.expect_valid_input;self.p.expect_valid_input=True
        try:return super().valid(*args,**kwargs)
        finally:self.p.expect_valid_input=before


def public_feedback(report,frame):
    """Only complete failed behavioral evidence can produce future author feedback."""
    import form_task
    feedback=form_task.feedback(report)
    diagnostics=report.get('diagnostics',{})
    categories=diagnostics.get('unexpected_exception_categories')
    if (diagnostics.get('runtime_profile')!=PROFILE or diagnostics.get('capabilities_validated') is not True
            or not isinstance(categories,list) or len(categories)>len(CATEGORIES)
            or any(not isinstance(v,str) or v not in CATEGORIES for v in categories) or len(set(categories))!=len(categories)):
        raise ValueError('Invalid bounded exception diagnostics')
    return {**feedback,'runtime_contract':public_contract(frame),'unexpected_exception_categories':sorted(categories),
            'exception_scope':'Observed on valid-input operations; categories are not proof of a root cause.'}


def feedback_text(report,frame):
    feedback=public_feedback(report,frame)
    contract=feedback.pop('runtime_contract')
    return contract+'\nDevelopment feedback:\n'+json.dumps(feedback,indent=2)+'\n'


class RecordRuntime(legacy.CsvRuntime):
    def __init__(self,base,work,datasets):
        super().__init__(base,work,datasets)
        self.runner=work/'harness/record-runtime/worker.mjs'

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
