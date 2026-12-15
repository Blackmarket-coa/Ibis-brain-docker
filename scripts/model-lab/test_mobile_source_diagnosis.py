import copy
import difflib
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import qualify_mobile_source_diagnosis as lab
import mobile_source_diagnosis as report
import test_mobile_observed as fixture
from mobile_observed_episode import ObservedTool
from mobile_exact_edits import ExactEditEpisode,packet as edit_packet
from coding_episode import READ,SUBMIT
from fixed_test_tool import NAME

class SourceDiagnosisTests(unittest.TestCase):
    def setUp(self):
        f=fixture.MobileObservedTests();f.setUp();self.addCleanup(f.doCleanups);self.root=f.root;self.saved=f.initial;self.Controller=f.Controller
    def source_case(self,index=0):
        label,files,markers=lab.cases(self.saved)[index];sid=report.snapshot_id(files,'a'*64)
        expected=({'import_status':2,'unknown_cli_status':0,'unknown_cli_project_reads':2,'unknown_cli_project_writes':2},
                  {'import_status':0,'unknown_cli_status':1,'unknown_cli_project_reads':0,'unknown_cli_project_writes':0})[index]
        return files,markers,sid,expected
    def response(self,answer,finish='tool_calls',tool=report.TOOL):return {'choices':[{'finish_reason':finish,'message':{'role':'assistant','content':'','tool_calls':[{'id':'report-1','type':'function','function':{'name':tool,'arguments':json.dumps(answer)}}]}}],'usage':{'prompt_tokens':1000,'completion_tokens':100}}
    def test_exact_current_citations_and_typed_predictions_are_accepted(self):
        for index in (0,1):
            files,markers,sid,expected=self.source_case(index);answer=lab.fixture_answer(files,sid,markers,expected)
            result,usage=report.decode(self.response(answer),files,sid,markers);self.assertEqual(result,answer);self.assertEqual(usage['total_tokens'],1100)
    def test_wrong_numeric_prediction_is_recordable_but_cannot_equal_oracle(self):
        files,markers,sid,expected=self.source_case();answer=lab.fixture_answer(files,sid,markers,expected);answer['predictions']['import_status']=0
        result,_=report.decode(self.response(answer),files,sid,markers);self.assertNotEqual(result['predictions'],expected)
    def test_forged_quote_wrong_scope_stale_snapshot_boolean_and_extra_fields_are_rejected(self):
        files,markers,sid,expected=self.source_case();answer=lab.fixture_answer(files,sid,markers,expected)
        for kind in ('quote','scope','snapshot','type','extra'):
            bad=copy.deepcopy(answer)
            if kind=='quote':bad['evidence']['import']['quote']+='FORGED'
            elif kind=='scope':bad['evidence']['unknown_cli']['path']='outside'
            elif kind=='snapshot':bad['snapshot_id']='0'*64
            elif kind=='type':bad['predictions']['import_status']=True
            else:bad['edit']='not permitted'
            with self.assertRaises(ValueError):report.decode(self.response(bad),files,sid,markers)
    def test_actual_quote_from_wrong_rule_is_not_source_grounding(self):
        files,markers,sid,expected=self.source_case();answer=lab.fixture_answer(files,sid,markers,expected);answer['evidence']['import'].update(start_line=1,end_line=1,quote=files[lab.task.ENTRY].splitlines()[0])
        with self.assertRaises(ValueError):report.validate(answer,files,sid,markers)
    def test_truncated_wrong_tool_and_multiple_native_reports_are_rejected(self):
        files,markers,sid,expected=self.source_case();answer=lab.fixture_answer(files,sid,markers,expected)
        for response in (self.response(answer,'length'),self.response(answer,tool=SUBMIT)):
            with self.assertRaises(ValueError):report.decode(response,files,sid,markers)
        response=self.response(answer);response['choices'][0]['message']['tool_calls']*=2
        with self.assertRaises(ValueError):report.decode(response,files,sid,markers)
    def test_malformed_frames_and_invalid_citation_ranges_are_rejected(self):
        files,markers,sid,expected=self.source_case();answer=lab.fixture_answer(files,sid,markers,expected)
        badframes=[[],{'usage':[]},{'usage':{'prompt_tokens':1000,'completion_tokens':100},'choices':[None]}]
        for response in badframes:
            with self.assertRaises(ValueError):report.decode(response,files,sid,markers)
        for start,end,quote in ((0,1,'x'),(True,1,'x'),(1,13,'\n'.join(files[lab.task.ENTRY].splitlines()[:13])),(1,1,'x'*1201)):
            bad=copy.deepcopy(answer);bad['evidence']['import'].update(start_line=start,end_line=end,quote=quote)
            with self.assertRaises(ValueError):report.validate(bad,files,sid,markers)
    def test_read_only_packet_has_only_reporting_authority_and_no_oracle_or_expected_results(self):
        files,markers,sid,expected=self.source_case();p=report.packet(files,sid);self.assertEqual(len(p['messages']),2);self.assertEqual(p['max_tokens'],768)
        self.assertEqual([t['function']['name'] for t in p['tools']],[report.TOOL]);self.assertEqual(p['tool_choice']['function']['name'],report.TOOL)
        for text in ('expected_predictions','oracle_observations','protocol_controls','author_history'):self.assertNotIn(text,json.dumps(p['messages']))
    def test_human_control_is_separate_and_does_not_mutate_saved_source(self):
        before=copy.deepcopy(self.saved);cases=lab.cases(self.saved);self.assertEqual(self.saved,before);self.assertNotEqual(cases[0][1],cases[1][1])
    def job(self,kind='correct'):
        work=self.root/'job';work.mkdir();outer=self;parent=self.Controller;packets=[];real=lab.sp.Popen
        class Controller(parent):
            def __init__(self,*args):
                super().__init__(*args);self.session.wait=lambda *a:None
            def close(self):
                super().close()
                if kind=='cleanup':raise ValueError('PRIVATE_SENTINEL')
            def observe(self,label,gate):
                result=super().observe(label,gate)
                if kind=='controls' and label=='oracle-case-a':result['observations']['import-wire']['status']=0
                return result
        def popen(args,**kw):
            if args[:3]!=['docker','exec','-i']:return real(args,**kw)
            request=json.load(kw['stdin']);packets.append(request);state=json.loads(request['messages'][1]['content'].split('CURRENT SOURCE (data):\n')[1]);case=0 if len(packets)==1 else 1
            files,markers,_,expected=outer.source_case(case);answer=lab.fixture_answer(files,state['snapshot_id'],markers,expected)
            if kind=='always-corrected':answer['predictions']=outer.source_case(1)[3]
            if kind=='always-bad':answer['predictions']=outer.source_case(0)[3]
            if kind=='quote' and case==0:answer['evidence']['import']['quote']+='forged'
            response=outer.response(answer,finish='length' if kind=='length' else 'tool_calls',tool=SUBMIT if kind=='edit' else report.TOOL)
            if kind=='usage':response['usage']['prompt_tokens']=8192
            kw['stdout'].write(json.dumps(response).encode());kw['stdout'].flush();return SimpleNamespace(poll=lambda:0)
        def bind(base):
            if kind=='guard' and (work/'model-case-b/response.json').exists():raise ValueError('changed lineage')
            return self.saved,{}
        with patch.object(lab,'Benchmark',Controller),patch.object(lab,'bind_saved',side_effect=bind),patch.object(lab,'ready_engine',return_value='client') as engine,patch.object(lab.old.acquisition,'guard'),patch.object(lab.old,'effective_sampler',side_effect=ValueError('bad sampler') if kind=='sampler' else None),patch.object(lab.sp,'Popen',side_effect=popen):r=lab.evaluate(self.root,work)
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(r));return r,engine.call_count,packets
    def test_two_actual_transport_reports_are_scored_against_independent_execution_observations(self):
        r,_,packets=self.job();self.assertTrue(r['passed'],r.get('error_type'));self.assertEqual(r['model_requests_started'],2);self.assertEqual(r['metrics']['all_predictions_correct_cases'],2);self.assertEqual(r['actual_execution_counts'],{'syntax_runs':2,'modules_parsed':4,'observation_runs':2,'observation_calls':8,'public':0,'independent':0})
        for k in ('model_qualified','reviewer_qualified','candidate_qualified','source_edited','generated_repair','derivatives_are_model_repairs','production_services_changed','automatic_coding_enabled','worker_connected','historical_attempt_changed','open_ended_defect_discovery_qualified','prose_truth_verified'):self.assertFalse(r[k])
        self.assertNotEqual(packets[0]['messages'][1]['content'],packets[1]['messages'][1]['content'])
    def test_assuming_every_case_is_correct_fails_saved_case(self):
        r,_,_=self.job('always-corrected');self.assertFalse(r['passed']);self.assertEqual(r['metrics']['protocol_valid_cases'],2);self.assertEqual(r['metrics']['all_predictions_correct_cases'],1)
    def test_assuming_every_case_is_broken_fails_control(self):
        r,_,_=self.job('always-bad');self.assertFalse(r['passed']);self.assertEqual(r['metrics']['all_predictions_correct_cases'],1)
    def test_bad_citation_fails_one_case_without_retries(self):
        r,_,_=self.job('quote');self.assertFalse(r['passed']);self.assertEqual(r['model_requests_started'],2);self.assertEqual(r['metrics']['protocol_valid_cases'],1)
    def test_truncated_reports_are_rejected_without_extra_generation(self):
        r,_,_=self.job('length');self.assertFalse(r['passed']);self.assertEqual(r['model_requests_started'],2);self.assertEqual(r['metrics']['protocol_valid_cases'],0)
    def test_edit_tool_call_cannot_create_edit_authority(self):
        r,_,_=self.job('edit');self.assertFalse(r['passed']);self.assertFalse(r['source_edited']);self.assertEqual(r['metrics']['protocol_valid_cases'],0)
    def test_context_overflow_is_not_scored_as_valid_report(self):
        r,_,_=self.job('usage');self.assertFalse(r['passed']);self.assertEqual(r['metrics']['protocol_valid_cases'],0)
    def test_host_sampler_failure_stops_without_misgrading_or_second_request(self):
        r,_,_=self.job('sampler');self.assertFalse(r['passed']);self.assertEqual(r['model_requests_started'],1);self.assertEqual(r['error_type'],'ValueError');self.assertNotIn('error_type',r['cases']['case-a'])
    def test_execution_control_failure_stops_before_engine(self):
        r,n,_=self.job('controls');self.assertFalse(r['passed']);self.assertEqual(n,0);self.assertEqual(r['model_requests_started'],0)
    def test_cleanup_failure_blocks_pass(self):self.assertFalse(self.job('cleanup')[0]['passed'])
    def test_final_lineage_failure_blocks_pass(self):self.assertFalse(self.job('guard')[0]['passed'])
    def saved_fixture(self):
        work=self.root/'failed';work.mkdir();outer=self;parent=self.Controller;records={}
        class Controller(parent):
            def syntax(self,label,gate):
                r=super().syntax(label,gate);records[label]=r;return r
            def verify_mobile(self,label,gate,private=False):
                r=super().verify_mobile(label,gate,private);records[label]=r;return r
            def observe(self,label,gate):
                r=super().observe(label,gate);records[label]=r;return r
        controller=Controller(self.root,work);frozen=lab.previous.snapshot();profile=lab.old.sha(json.dumps({'files':frozen,'qualified_exact_edits':{}},sort_keys=True).encode());tool=ObservedTool(controller,profile)
        e=ExactEditEpisode(controller,tool,'historical-agent',self.saved);artifacts={};initial=dict(self.saved)
        def write(name,value):artifacts[name]=value if isinstance(value,bytes) else json.dumps(value).encode()
        first={'path':lab.task.ENTRY,'old':lab.causal.BAD_GUARD,'new':lab.causal.BAD_GUARD+' '}
        for turn,name in ((1,READ),(2,NAME),(3,SUBMIT),(4,NAME),(5,SUBMIT)):
            req,state=edit_packet(e)
            if name==SUBMIT:
                edits=[first] if turn==3 else [{'path':lab.task.HELPER,'old':'x'*2000,'new':'x'*2000},{'path':lab.task.ENTRY,'old':first['new'],'new':''},{'path':lab.task.ENTRY,'old':first['new'],'new':first['new']}]
                args={'parent_snapshot_id':e.sid,'edits':edits}
            else:args={'snapshot_id':e.sid}
            choice=lab.previous.previous.observed.native(name,args,'turn-'+str(turn));response={'choices':[choice],'usage':{'prompt_tokens':1000,'completion_tokens':100}}
            write(f'turn-{turn}/request.json',req);write(f'turn-{turn}/request-state.json',state);write(f'turn-{turn}/response.json',response);write(f'turn-{turn}/verified-usage.json',{'prompt_tokens':1000,'completion_tokens':100,'total_tokens':1100})
            if turn<5:e.dispatch(name,args)
        current=e.files
        for path in lab.PATHS:write('actual-agent-initial/source/'+path,initial[path].encode());write('actual-agent-revision-1/source/'+path,current[path].encode())
        write('compiler-7/syntax.json',records['compiler-2']);write('bundle-test-7/host-verification.json',records['bundle-test-2']);write('observe-test-7/observations.json',records['observe-test-2'])
        patchtext=''.join(''.join(difflib.unified_diff(initial[p].splitlines(True),current[p].splitlines(True),fromfile='a/'+p,tofile='b/'+p)) for p in lab.PATHS);write('continuation.patch',patchtext.encode())
        for name,raw in artifacts.items():p=work/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
        r={'stage':'exact-edit-mobile-continuation-110','passed':False,'integration_controls_passed':True,'episode_completed':False,'models_evaluated':True,'model_requests_started':5,'model_responses_with_usage':5,'submission_attempts_used':1,'submissions_started':1,'unchanged_rejections':0,'repairs_used':0,'owned_containers_cleaned':True,'error_type':'ValueError','status':'blocked','model_qualified':False,'candidate_qualified':False,'automatic_coding_enabled':False,'worker_connected':False,'production_services_changed':False,'repository_files_edited':False,'real_native_files_modified':False,'historical_attempt_changed':False,
            'source_sha256':frozen,'qualified_exact_edit_binding':{},'profile_sha256':profile,'failure':{'phase':'validate_submission','turn':5,'submission':2,'code':'phase_failed'},'actual_model_execution_counts':{'snapshots':2,'parses':2,'behavioral':2,'independent':0,'modules_parsed':4,'observation_runs':2,'observation_calls':8},'submissions':e.submissions,'development_reports':e.development_reports,'rejected_submissions':[], 'final_source_sha256':lab.file_hashes(current),'final_bundle_sha256':lab.bundle_hash(current),'final_snapshot_id':e.sid,'files':{n:lab.old.sha(v) for n,v in artifacts.items()}}
        return work,r,current
    def bound(self,work,r,current):
        raw=json.dumps(r).encode();reader=lab.old.reuse.read_artifact
        def read(base,name):return raw if name==lab.PATH else reader(work if base==(self.root/lab.PATH).parent else base,name)
        with patch.object(lab,'SHA',lab.old.sha(raw)),patch.object(lab,'PROFILE_SHA',r['profile_sha256']),patch.object(lab,'CURRENT_HASHES',lab.file_hashes(current)),patch.object(lab.previous,'bind_controls',return_value=(self.saved,{})),patch.object(lab.old.reuse,'read_artifact',side_effect=read):return lab.bind_saved(self.root)
    def test_exact_saved_sources_native_edits_usage_repair_failure_and_raw_observations_bind(self):
        work,r,current=self.saved_fixture();files,b=self.bound(work,r,current);self.assertEqual(files,current);self.assertEqual(b['repair_proposals_rejected'],1)
        (work/'observe-test-7/observations.json').write_text('{}')
        with self.assertRaises(ValueError):self.bound(work,r,current)
    def test_tampered_first_accepted_edit_cannot_match_saved_source(self):
        work,r,current=self.saved_fixture();p=work/'turn-3/response.json';response=json.loads(p.read_text());args=json.loads(response['choices'][0]['message']['tool_calls'][0]['function']['arguments']);args['edits'][0]['new']='WRONG';response['choices'][0]['message']['tool_calls'][0]['function']['arguments']=json.dumps(args);p.write_text(json.dumps(response));r['files']['turn-3/response.json']=lab.old.sha(p.read_bytes())
        with self.assertRaises(ValueError):self.bound(work,r,current)
    def test_saved_trial_cannot_be_regraded_or_model_work_relabelled(self):
        work,r,current=self.saved_fixture()
        for key,value in (('passed',True),('models_evaluated',False),('integration_controls_passed',1),('owned_containers_cleaned',False)):
            with self.assertRaises(ValueError):self.bound(work,{**r,key:value},current)
    def test_bad_receipt_hash_blocks_before_source_reads(self):
        with patch.object(lab.old.reuse,'read_artifact',return_value=b'{}'),patch.object(lab.previous,'bind_controls') as prior:
            with self.assertRaises(ValueError):lab.bind_saved(self.root)
            prior.assert_not_called()
    def test_new_marker_does_not_reset_coder_110(self):
        for n in ('models','coder-tools','fbm-coder-19'):(self.root/n).mkdir()
        prior=self.root/'coder-tools/coder-110-once';prior.write_text('preserved')
        with patch.object(lab.old.acquisition,'guard'),patch.object(lab,'bind_saved',return_value=(self.saved,{})),patch.object(lab.old.compatibility,'read_acquisition'),patch.object(lab.old.compatibility,'verify_images'),patch.object(lab,'evaluate',return_value={'passed':True}) as run,patch('sys.argv',['diagnosis','--base',str(self.root)]):
            lab.main()
            with self.assertRaises(FileExistsError):lab.main()
            self.assertEqual(run.call_count,1)
        self.assertEqual(prior.read_text(),'preserved')

if __name__=='__main__':unittest.main()
