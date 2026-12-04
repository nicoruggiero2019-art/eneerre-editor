import copy,json
from pathlib import Path
import pytest
from eneerre.core import read,save,ROOT,rebuild,validate
from eneerre.semantic import SemanticError,validate_catalog,ollama_candidates,prepare_review
from eneerre.editorial import plan_events,audit_plan
from eneerre.v2 import compare,review_semantic,generate
from test_editor import source,make_plan


def event(eid,a,b,*,deps=(),essential=False,kind='story',confidence=.9,status='supported'):
    phases=[dict(role='setup',start=a,end=(a+b)/2),dict(role='punchline',start=(a+b)/2,end=b)] if kind=='humor' else [dict(role='context',start=a,end=b)]
    return dict(id=eid,kind=kind,title=eid,description='Ejemplo sintético etiquetado, no material real',start=a,end=b,importance=5,confidence=confidence,essential=essential,dependencies=list(deps),context='Contexto de prueba',evidence_ids=[eid+'_ref'],protected=[[a,b]],phases=phases,review_status=status,attribution=dict(speaker='unknown',confidence=0,basis='No hay diarización'),scores=dict(entertainment=5,personality=5,story=5,tension=5,novelty=5,repetition=0),uncertainties=[],location='test')


def fixture_catalog(source,events):
    c=dict(schema_version=2,source_id=source['id'],analysis_origin='synthetic_test',events=events)
    e=dict(schema_version=2,source_id=source['id'],items=[dict(id=x['id']+'_ref',modality='transcript',start=x['start'],end=x['end'],text='Texto sintético') for x in events])
    return c,e


def build(source,events,target=.001):
    c,e=fixture_catalog(source,events);return plan_events(source,c,e,target,dict(short_gap_seconds=0)),c,e


def test_essential_events_override_duration(source):
    plan,c,e=build(source,[event('objective',0,1,essential=True),event('ending',4,5.5,essential=True,deps=['objective'])])
    assert plan['duration_seconds']>plan['target_minutes']*60
    assert audit_plan(plan,c)['ok']
    assert set(plan['selected_event_ids'])=={'objective','ending'}


def test_recursive_dependencies_preserve_context(source):
    plan,c,e=build(source,[event('setup',0,1),event('cause',2,3,deps=['setup']),event('reaction',4,5.5,deps=['cause'],essential=True)])
    assert set(plan['selected_event_ids'])=={'setup','cause','reaction'}
    assert audit_plan(plan,c)['ok']


def test_missing_mandatory_detected_after_edit(source):
    plan,c,e=build(source,[event('goal',0,1,essential=True),event('end',4,5.5,essential=True)])
    plan['clips']=plan['clips'][:1];rebuild(plan)
    assert any(v['code']=='missing_required_event' and v['event_id']=='end' for v in audit_plan(plan,c)['violations'])


def test_missing_dependency_detected(source):
    plan,c,e=build(source,[event('setup',0,1),event('punchline',4,5.5,kind='humor',deps=['setup'],essential=True)])
    plan['clips']=plan['clips'][1:];rebuild(plan)
    assert any(v['code']=='missing_dependency' for v in audit_plan(plan,c)['violations'])


def test_joke_setup_and_payoff_are_atomic(source):
    plan,c,e=build(source,[event('absurd_job',1,4,kind='humor',essential=True)])
    plan['clips'][0]['in']=int(2.7*float(__import__('fractions').Fraction(source['fps'])));rebuild(plan)
    audit=audit_plan(plan,c)
    assert not audit['ok']
    assert audit['events'][0]['phases'][0]['covered'] is False


def test_terror_silence_does_not_remove_preparation(source):
    scare=event('scare',.3,5.6,essential=True,kind='terror');scare['phases']=[dict(role=r,start=a,end=b) for r,a,b in [('setup',.3,1.2),('tension',1.2,3.5),('impact',3.5,4),('reaction',4,5.6)]];scare['sequence_complete']=True
    plan,c,e=build(source,[scare]);assert len(plan['clips'])==1
    assert audit_plan(plan,c)['events'][0]['complete']


@pytest.mark.parametrize('error',['unknown_ref','cycle','unknown_dep','future','visual_without_image','acoustic_only','bad_phase','bad_source','nan','duplicate'])
def test_invalid_or_unsupported_story_is_rejected(source,error):
    events=[event('a',0,2),event('b',3,5,deps=['a'])];c,e=fixture_catalog(source,events)
    if error=='unknown_ref':events[0]['evidence_ids']=['invented']
    if error=='cycle':events[0]['dependencies']=['a']
    if error=='unknown_dep':events[1]['dependencies']=['missing']
    if error=='future':events[0]['dependencies']=['b']
    if error=='visual_without_image':events[0]['visual_claim']=True
    if error=='acoustic_only':e['items'][0]['modality']='acoustic'
    if error=='bad_phase':events[0]['phases'][0]['end']=3
    if error=='bad_source':c['source_id']='different'
    if error=='nan':events[0]['start']=float('nan')
    if error=='duplicate':c['events'].append(copy.deepcopy(events[0]))
    with pytest.raises(SemanticError):validate_catalog(c,e,source)


def test_ambiguous_joke_not_selected(source):
    plan,c,e=build(source,[event('story',0,1,essential=True),event('maybe_funny',3,5,kind='humor',confidence=.4,status='candidate')])
    assert 'maybe_funny' not in plan['selected_event_ids']


def test_unreviewed_essential_requests_review_instead_of_inventing(source):
    c,e=fixture_catalog(source,[event('ending',4,5,essential=True,status='candidate')])
    with pytest.raises(SemanticError,match='necesitan revisión'):plan_events(source,c,e)


@pytest.mark.parametrize('config',[{},dict(enabled=True,endpoint='https://example.com',model='test'),dict(enabled=True,model='remote-cloud'),dict(enabled=True,endpoint='http://localhost.evil.test:11434',model='test')])
def test_no_implicit_remote_or_paid_model(source,config):
    c,e=fixture_catalog(source,[event('a',0,1)])
    def no_network(*args,**kwargs):raise AssertionError('No network expected')
    with pytest.raises(SemanticError):ollama_candidates(e,source,config,0,2,no_network)


def test_model_results_remain_candidates(source):
    events=[event('a',0,1,essential=True)];c,e=fixture_catalog(source,events);requests=[]
    class Response:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def read(self):return json.dumps({'message':{'content':json.dumps({'events':events})}}).encode()
    def fake(req,**kwargs):requests.append(json.loads(req.data));return Response()
    result=ollama_candidates(e,source,dict(enabled=True,model='installed-test-model'),0,2,fake)
    assert result['events'][0]['review_status']=='candidate'
    assert requests[0]['stream'] is False
    assert 'images' not in requests[0]['messages'][1]


def test_comparison_detects_missing_impact(source):
    scare=event('baby',1,5,essential=True,kind='terror');scare['phases']=[dict(role='setup',start=1,end=2),dict(role='impact',start=2,end=3),dict(role='reaction',start=3,end=5)]
    v2,c,e=build(source,[scare]);v2['joins']=[]
    v1=copy.deepcopy(v2);v1['clips']=[dict(v2['clips'][0],out=59),dict(v2['clips'][0],**{'in':100})];rebuild(v1)
    comparison=compare(v1,v2,c);row=comparison['events'][0]
    assert not row['v1']['complete'] and row['v2']['complete']
    assert row['v1_missing']


def test_identical_preview_is_reused(source,tmp_path,monkeypatch):
    import eneerre.v2 as v2
    plan,c,e=build(source,[event('intro',0,1,essential=True),event('ending',4,5.5,essential=True)])
    old=tmp_path/'old.mp4';old.write_bytes(b'reference-only')
    base=copy.deepcopy(plan);base['joins']=[dict(out_frame=plan['clips'][0]['out'],in_frame=plan['clips'][1]['in'],preview=str(old))]
    def unexpected(*args,**kwargs):raise AssertionError('Identical join must not encode again')
    monkeypatch.setattr(v2,'preview_join',unexpected)
    result=review_semantic(plan,c,dict(tracks=[]),{},tmp_path/'previews',base,True)
    assert result['joins'][0]['preview_origin']=='V1_reused'
    assert old.read_bytes()==b'reference-only'


def test_gui_v2_save_does_not_overwrite_v1(source,tmp_path):
    import tkinter as tk
    from eneerre.gui import App
    baseline=make_plan(source);save(tmp_path/'plan.json',baseline);before=(tmp_path/'plan.json').read_bytes()
    v2,c,e=build(source,[event('goal',0,1,essential=True)]);save(tmp_path/'plan_v2.json',v2);save(tmp_path/'v2'/'events.json',c)
    root=tk.Tk();root.withdraw()
    try:
        app=App(root);app.load(tmp_path/'plan_v2.json');app.plan['status']='reviewed test';app.persist()
        assert read(tmp_path/'plan_v2.json')['status']=='reviewed test'
        assert (tmp_path/'plan.json').read_bytes()==before
        assert len(app.etree.get_children())==1
    finally:root.destroy()


def test_empty_catalog_does_not_fake_analysis(source,tmp_path):
    save(tmp_path/'plan.json',make_plan(source));save(tmp_path/'audio.json',dict(result=dict(tracks=[])));save(tmp_path/'visual.json',dict(result={}))
    path=prepare_review(tmp_path);c=read(path);e=read(path.parent/'evidence.json')
    assert c['events']==[]
    with pytest.raises(SemanticError,match='No hay acontecimientos'):plan_events(source,c,e)


def test_real_elevated_catalog_and_v1_integrity():
    from eneerre.semantic import load_inputs,digest
    project=ROOT/'projects'/'d875128ec2c6549c99ba'
    if not (project/'plan_v2.json').exists():pytest.skip('Real project not installed')
    v1,a,v,e,c=load_inputs(project);plan=read(project/'plan_v2.json');assert audit_plan(plan,c)['ok']
    before=read(project/'v2'/'v1_integrity_before.json')
    assert all(digest(project/name)==h for name,h in before.items())
    comparison=compare(v1,plan,c);baby=next(x for x in comparison['events'] if x['id']=='baby_sequence')
    assert not baby['v1']['complete'] and baby['v2']['complete']
    assert any(start<=1068 and end>=1075 for start,end in baby['v1_missing'])
    for eventid in ['entry_clues','light_joke','ending']:
        assert next(x for x in comparison['events'] if x['id']==eventid)['v2']['complete']

def test_targeted_frames_reuse_audio_cache(source,tmp_path):
    from eneerre.semantic import capture_window,digest
    save(tmp_path/'plan.json',make_plan(source));save(tmp_path/'audio.json',dict(result=dict(tracks=[])));save(tmp_path/'visual.json',dict(result={}))
    before=digest(tmp_path/'audio.json');sheet=capture_window(tmp_path,1,2,.5)
    assert sheet.exists() and digest(tmp_path/'audio.json')==before
    e=read(tmp_path/'v2'/'evidence.json');images=[x for x in e['items'] if x['modality']=='image'];assert len(images)==2
    assert all(Path(x['path']).exists() and x['audio_heard'] is False for x in images)
    with pytest.raises(SemanticError):capture_window(tmp_path,0,5,.001)


def test_new_join_preview_has_video_and_audio(source,tmp_path):
    from eneerre.v2 import preview_join
    from eneerre.core import run,frame
    dest=tmp_path/'new_join.mp4';preview_join(source,frame(2,source['fps']),frame(4,source['fps']),dest,1)
    metadata=json.loads(run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',dest]))
    assert {s['codec_type'] for s in metadata['streams']}=={'audio','video'}
    assert abs(float(metadata['format']['duration'])-2)<.15

def test_visual_counterexample_is_not_invented_as_humor():
    project=ROOT/'projects'/'d875128ec2c6549c99ba'
    if not (project/'plan_v2.json').exists():pytest.skip('Real project not installed')
    catalog=read(project/'v2'/'events.json');plan=read(project/'plan_v2.json')
    literal=next(e for e in catalog['events'] if e['id']=='tomato_joke')
    assert literal['review_status']=='rejected' and literal['counterevidence_ids']
    assert 'tomato_joke' not in plan['selected_event_ids']
