import copy,json
from pathlib import Path
import pytest
from eneerre.core import ROOT,read,save,rebuild,frame,verify_xml,export_xml
from eneerre.semantic import SemanticError,digest
from eneerre.micro import validate_micro,plan_micro,audit_micro,density_audit,covered
from eneerre.v3 import compare,review_micro,generate
from eneerre.v3_review import prepare_catalog,save_correction,split_unit,export_packet,import_packet,adopt_candidates
from test_editor import source,make_plan

def unit(i,a,b,role='action',decision='keep',requires=()):
    return dict(id=i,event_id='scene',start=a,end=b,role=role,decision=decision,status='candidate' if decision=='review' else 'reviewed',confidence=.9,evidence_ids=[i+'_ref'],requires=list(requires),reason='Ejemplo editorial sintético',information=i,location='room',value=4)

def fixture(source,units,required=(),groups=(),bridges=(),scope=None):
    cat=dict(schema_version=3,source_id=source['id'],scope=scope or [[0,source['duration']]],events=[dict(id='scene',title='Escena sintética',essential=bool(required),required_units=list(required))],units=units,groups=list(groups),bridges=list(bridges))
    e=dict(source_id=source['id'],items=[dict(id=u['id']+'_ref',modality='transcript',start=u['start'],end=u['end'],text='Evidencia sintética') for u in units])
    return cat,e

def project(tmp_path,source,cat,e):
    save(tmp_path/'plan.json',make_plan(source));save(tmp_path/'audio.json',dict(result=dict(tracks=[])));save(tmp_path/'visual.json',dict(result=dict(samples=[],changes=[])));save(tmp_path/'v3/micro.json',cat);save(tmp_path/'v3/evidence.json',e);return tmp_path

def test_important_scene_can_drop_internal_filler(source):
    cat,e=fixture(source,[unit('premise',0,1),unit('walk',1,4,'filler','drop'),unit('discovery',4,5,requires=['premise'])],['premise','discovery'],scope=[[0,5]])
    plan=plan_micro(source,cat,e)
    assert not covered(plan,[1,4]);assert covered(plan,[0,1]) and covered(plan,[4,5]);assert audit_micro(plan,cat)['ok']
    assert plan['duration_seconds']<2.1

def test_minimum_information_dependency_not_entire_scene(source):
    cat,e=fixture(source,[unit('clue',0,.7),unit('task_repeated',.7,4,'filler','drop'),unit('end',4,5,requires=['clue'])],['end'],scope=[[0,5]])
    plan=plan_micro(source,cat,e,.001);assert plan['duration_seconds']<1.8 and plan['duration_seconds']>.06

def test_unknown_interval_is_never_silently_deleted(source):
    cat,e=fixture(source,[unit('known',0,1),unit('unknown',1,5,'unknown','review')],['known'],scope=[[0,5]])
    plan=plan_micro(source,cat,e);assert covered(plan,[1,5]);assert plan['unknown_preserved']

def test_spoken_material_can_be_repetition(source):
    cat,e=fixture(source,[unit('first',0,1),unit('repeat',1,4,'filler','drop'),unit('new',4,5)],scope=[[0,5]])
    plan=plan_micro(source,cat,e);assert not covered(plan,[1,4])

def test_humor_group_preserves_setup_and_payoff(source):
    us=[unit('setup',0,1,'setup','optional'),unit('walk',1,4,'filler','drop'),unit('payoff',4,5,'punchline',requires=['setup'])]
    cat,e=fixture(source,us,groups=[dict(id='joke',kind='humor',members=['setup','payoff'],continuous=[])],scope=[[0,5]])
    plan=plan_micro(source,cat,e);assert covered(plan,[0,1]) and covered(plan,[4,5]);plan['clips']=plan['clips'][1:];rebuild(plan)
    assert any(v['code']=='broken_humor' for v in audit_micro(plan,cat)['violations'])

def test_cut_inside_phrase_detected(source):
    cat,e=fixture(source,[unit('phrase',1,4)],['phrase'],scope=[[1,4]])
    plan=plan_micro(source,cat,e);plan['clips'][0]['out']=frame(2,source['fps']);rebuild(plan)
    assert any(v['code']=='broken_unit' for v in audit_micro(plan,cat)['violations'])

def test_silent_tension_keeps_continuity(source):
    us=[unit('setup',0,1,'scare_setup'),unit('tension',1,3,'tension'),unit('impact',3,4,'appearance'),unit('reaction',4,5,'reaction')]
    cat,e=fixture(source,us,groups=[dict(id='fear',kind='terror',members=[u['id'] for u in us],continuous=[[0,5]],trigger='unknown')],scope=[[0,5]])
    for item in e['items']:item['modality']='image';item.pop('text')
    plan=plan_micro(source,cat,e);assert covered(plan,[0,5])
    plan['clips'][0]['out']=frame(1,source['fps']);rebuild(plan);assert any(v['code']=='broken_anticipation' for v in audit_micro(plan,cat)['violations'])

def test_bridge_is_inserted_and_audited(source):
    us=[unit('room',0,1),unit('door',2,3,'transition','optional'),unit('newroom',4,5)]
    us[1]['value']=0
    cat,e=fixture(source,us,bridges=[dict(after='room',before='newroom',units=['door'])],scope=[[0,5]])
    # Review/drop only the actual interstitial walking, not the bridge.
    for i,a,b in [('walk1',1,2),('walk2',3,4)]:
        us.append(unit(i,a,b,'filler','drop'));e['items'].append(dict(id=i+'_ref',modality='image',start=a,end=b))
    plan=plan_micro(source,cat,e);assert 'door' in plan['selected_unit_ids'];plan['clips'].pop(1);rebuild(plan)
    assert any(v['code']=='missing_bridge' for v in audit_micro(plan,cat)['violations'])

def test_tts_not_promoted_to_gameplay_scare(source):
    u=unit('tts',0,1,'reaction');u.update(trigger='game',attribution={'speaker':'tts'})
    cat,e=fixture(source,[u])
    with pytest.raises(SemanticError,match='TTS'):validate_micro(cat,e,source)

def test_contradiction_requires_resolution(source):
    u=unit('literal_soup',0,1,'filler','drop');u['counterevidence_ids']=['counter'];cat,e=fixture(source,[u]);e['items'].append(dict(id='counter',modality='image',start=0,end=1))
    with pytest.raises(SemanticError,match='contradictoria'):validate_micro(cat,e,source)
    u['contradiction_resolution']='Las latas reales contradicen la interpretación humorística.';assert validate_micro(cat,e,source)

def test_acoustic_peak_is_not_semantic_proof(source):
    cat,e=fixture(source,[unit('peak',0,1,'appearance')]);e['items'][0]['modality']='acoustic'
    with pytest.raises(SemanticError,match='acústica'):validate_micro(cat,e,source)

@pytest.mark.parametrize('mutation',['foreign','future','cycle','duplicate','nan','missing_ref','unreviewed_drop'])
def test_invalid_micro_records(source,mutation):
    cat,e=fixture(source,[unit('a',0,1),unit('b',3,4)])
    if mutation=='foreign':cat['source_id']='other'
    elif mutation=='future':cat['units'][0]['requires']=['b']
    elif mutation=='cycle':cat['units'][0]['requires']=['a']
    elif mutation=='duplicate':cat['units'].append(copy.deepcopy(cat['units'][0]))
    elif mutation=='nan':cat['units'][0]['start']=float('nan')
    elif mutation=='missing_ref':cat['units'][0]['evidence_ids']=['absent']
    else:cat['units'][0].update(status='candidate',decision='drop')
    with pytest.raises(SemanticError):validate_micro(cat,e,source)

def test_density_threshold_flags_not_deletes(source):
    fake=copy.deepcopy(source);fake['duration']=30;fake['frames']=frame(30,fake['fps'])
    cat,e=fixture(fake,[unit('start',0,2),unit('wait',2,20,'unknown','review'),unit('discovery',20,25)],scope=[[0,25]])
    plan=plan_micro(fake,cat,e);audit=density_audit(plan,cat)
    assert len(audit['rows'])==1 and audit['rows'][0]['duration']==18
    assert audit['rows'][0]['before']=='start' and audit['rows'][0]['after']=='discovery'
    assert audit['rows'][0]['auto_delete'] is False and covered(plan,[2,20])

def test_generic_preparation_does_not_invent_humor(source,tmp_path):
    save(tmp_path/'plan.json',make_plan(source));save(tmp_path/'audio.json',dict(result=dict(tracks=[dict(segments=[dict(start=1,end=4,text='Jaja, soy muy valiente')])])));save(tmp_path/'visual.json',dict(result={}))
    cat=read(prepare_catalog(tmp_path));assert len(cat['units'])==1
    assert all(u['role']=='unknown' and u['status']=='candidate' for u in cat['units']);assert cat['groups']==[]

def test_split_protected_unit_preserves_required_information(source,tmp_path):
    cat,e=fixture(source,[unit('story',0,4)],['story']);project(tmp_path,source,cat,e);split_unit(tmp_path,'story',2);split=read(tmp_path/'v3/micro.json')
    assert split['events'][0]['required_units']==['story','story_b'];assert all(u['decision']=='review' for u in split['units'])
    with pytest.raises(SemanticError,match='pendiente'):plan_micro(source,split,e)

def test_review_exchange_roundtrip_cannot_autoapprove(source,tmp_path):
    cat,e=fixture(source,[unit('scene',1,4)],scope=[[1,4]]);project(tmp_path,source,cat,e);before=digest(tmp_path/'plan.json');packet=export_packet(tmp_path,1,4);request=read(packet.parent/'request.json')
    response=dict(packet_id=request['packet_id'],source_id=source['id'],catalog=cat);save(tmp_path/'response.json',response);dest=import_packet(tmp_path,tmp_path/'response.json');result=read(dest)
    assert all(u['decision']=='review' and u['status']=='candidate' for u in result['units'])
    assert digest(tmp_path/'plan.json')==before;assert read(tmp_path/'v3/micro.json')==cat
    adopt_candidates(tmp_path,dest);assert read(tmp_path/'v3/micro.json')['units'][0]['status']=='candidate'

def test_import_rejects_fabricated_evidence(source,tmp_path):
    cat,e=fixture(source,[unit('scene',1,4)],scope=[[1,4]]);project(tmp_path,source,cat,e)
    pid='0'*16;save(tmp_path/'v3/exchange'/pid/'request.json',dict(packet_id=pid,source_id=source['id'],window=[1,4],base_catalog_sha256=digest(tmp_path/'v3/micro.json'),evidence=e['items']))
    cat['units'][0]['evidence_ids']=['invented'];save(tmp_path/'response.json',dict(packet_id=pid,source_id=source['id'],catalog=cat))
    with pytest.raises(SemanticError,match='suministrada'):import_packet(tmp_path,tmp_path/'response.json')

def test_gui_v3_protects_v2_and_mandatory_units(source,tmp_path):
    import tkinter as tk
    from eneerre.gui import App
    cat,e=fixture(source,[unit('a',0,1),unit('b',4,5,requires=['a'])],['a','b'],scope=[[0,5]]);project(tmp_path,source,cat,e);base=make_plan(source);save(tmp_path/'plan_v2.json',base);before=digest(tmp_path/'plan_v2.json');plan=plan_micro(source,cat,e);save(tmp_path/'plan_v3.json',plan)
    import subprocess,sys
    script="""import tkinter as tk
from pathlib import Path
from eneerre.gui import App
from eneerre.core import read,frame
from eneerre.semantic import digest
p=Path(__import__('sys').argv[1]);before=digest(p/'plan_v2.json');root=tk.Tk();root.withdraw()
try:
 app=App(root);app.load(p/'plan_v3.json');assert len(app.mtree.get_children())==2;app.persist();assert digest(p/'plan_v2.json')==before
 plan=app.plan;plan['clips'][0]['in']=frame(.5,plan['source']['fps'])
 try:app.validate_semantic_edit(plan)
 except ValueError:pass
 else:raise AssertionError('Lost context was allowed')
finally:root.destroy()
"""
    result=subprocess.run([sys.executable,'-c',script,str(tmp_path)],capture_output=True,text=True)
    assert result.returncode==0,result.stderr


def test_real_v3_integrity_and_internal_compaction():
    p=ROOT/'projects/d875128ec2c6549c99ba'
    if not (p/'plan_v3.json').exists():pytest.skip('Proyecto real no instalado')
    cat=read(p/'v3/micro.json');plan=read(p/'plan_v3.json');v2=read(p/'plan_v2.json');hashes=read(p/'v3/baseline_hashes.json')
    assert all(digest(p/name)==h for name,h in hashes.items());assert audit_micro(plan,cat)['ok'];assert 600<=plan['duration_seconds']<=840
    cmp=compare(v2,plan,cat);assert cmp['reviewed_filler_removed_seconds']>200 and cmp['lost_context']==[]
    assert covered(plan,[1068.4,1075]);assert covered(plan,[1378.8,1383]);assert not covered(plan,[1083,1092.4]);assert 'fifteen_payoff' in plan['selected_unit_ids']
    assert verify_xml(p/'ELEVATED_DREAD_ROUGH_V3.xml',plan)

def test_generate_keeps_all_audio_tracks_and_previous_plan(source,tmp_path):
    cat,e=fixture(source,[unit('a',0,1),unit('drop',1,4,'filler','drop'),unit('b',4,5)],['a','b'],scope=[[0,5]]);project(tmp_path,source,cat,e);before=digest(tmp_path/'plan.json');path=generate(tmp_path,12,False);plan=read(path)
    assert len(plan['source']['audio'])==2 and digest(tmp_path/'plan.json')==before
    assert verify_xml(tmp_path/(plan['name']+'.xml'),plan)


def test_feedback_protects_only_same_source(source):
    cat,e=fixture(source,[unit('a',0,1),unit('walk',1,4,'filler','drop'),unit('b',4,5)],scope=[[0,5]])
    rows=[dict(source_id='another-source',start=1,end=4,action='protect')]
    assert not covered(plan_micro(source,cat,e,feedback=rows),[1,4])
    rows[0]['source_id']=source['id']
    plan=plan_micro(source,cat,e,feedback=rows)
    assert covered(plan,[1,4])
    plan['clips'][0]['out']=frame(1,source['fps']);rebuild(plan)
    assert any(v['code']=='missing_feedback_protection' for v in audit_micro(plan,cat)['violations'])


def test_reviewed_split_can_release_filler_without_losing_story(source,tmp_path,monkeypatch):
    import eneerre.v3_review as review
    monkeypatch.setattr(review,'ROOT',tmp_path)
    cat,e=fixture(source,[unit('story',0,4)],['story'],scope=[[0,4]]);project(tmp_path,source,cat,e);split_unit(tmp_path,'story',2)
    save_correction(tmp_path,'story',dict(role='clue',decision='keep',required_information=True,information='La pista necesaria',reason='Contiene la pista'))
    save_correction(tmp_path,'story_b',dict(role='filler',decision='drop',required_information=False,information='Repetición sin novedades',reason='La pista ya fue mostrada',requires=[]))
    cat=read(tmp_path/'v3/micro.json');plan=plan_micro(source,cat,e)
    assert covered(plan,[0,2]) and not covered(plan,[2,4]);assert audit_micro(plan,cat)['ok']
    assert read(tmp_path/'config/editorial_corrections.json')[-1]['required_information'] is False


def test_import_cannot_silently_separate_joke(source,tmp_path):
    cat,e=fixture(source,[unit('a',0,1,'setup'),unit('b',4,5,'punchline')],groups=[dict(id='joke',kind='humor',members=['a','b'])],scope=[[0,5]])
    project(tmp_path,source,cat,e)
    candidate=copy.deepcopy(cat);candidate.update(scope=[[0,1]],units=[dict(cat['units'][0],decision='review',status='candidate')],groups=[])
    candidate['events'][0]['required_units']=[];save(tmp_path/'candidate.json',candidate)
    with pytest.raises(SemanticError,match='grupo protegido'):adopt_candidates(tmp_path,tmp_path/'candidate.json')


def test_real_second_recording_has_own_story_and_no_terror_catalog():
    p=ROOT/'projects/e313cbf2770652c3e7b7_trial_1440_1860'
    if not (p/'plan_v3.json').exists():pytest.skip('Ensayo no instalado')
    plan=read(p/'plan_v3.json');cat=read(p/'v3/micro.json');trial=read(p/'v3/generalization.json')
    assert trial['elevated_catalog_reused'] is False and trial['initial_confirmed_events']==0
    assert cat['source_id']==plan['source']['id'];assert all(g['kind']!='terror' for g in cat['groups'])
    assert audit_micro(plan,cat)['ok'] and 'no_debut' in plan['selected_unit_ids']
    assert verify_xml(p/(plan['name']+'.xml'),plan)
