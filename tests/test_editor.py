from pathlib import Path
from fractions import Fraction
import copy, json, xml.etree.ElementTree as ET
import pytest
from eneerre.core import *
from eneerre.pipeline import cached,review,propose

@pytest.fixture(scope='session')
def source(tmp_path_factory):
    folder=tmp_path_factory.mktemp('media');path=folder/'prueba con espacios ñ.mov'
    run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=160x90:rate=30000/1001:duration=6','-f','lavfi','-i','sine=frequency=440:sample_rate=48000:duration=6','-f','lavfi','-i','sine=frequency=880:sample_rate=48000:duration=6','-map','0:v','-map','1:a','-map','2:a','-c:v','libx264','-pix_fmt','yuv420p','-c:a','pcm_s16le',path])
    return inspect(path)

def make_plan(source):
    clips=[dict(**{'in':0,'out':45},scene_type='TERROR',confidence=.4,reason='prueba',warnings=[]),dict(**{'in':120,'out':source['frames']},scene_type='TERROR',confidence=.4,reason='prueba',warnings=[])]
    return rebuild(dict(name='prueba',source=source,clips=clips))

def test_rational_roundtrip():
    for fps in ('30000/1001','60000/1001','24','60'):
        for n in (0,1,300,100000): assert frame(seconds(n,fps),fps)==n
    assert frame('100.1','30000/1001')==3000

def test_multitrack_xml(source,tmp_path):
    assert source['validated'];assert len(source['audio'])==2
    plan=make_plan(source);out=tmp_path/'cut.xml';export_xml(plan,out)
    r=ET.parse(out).getroot();assert r.findtext('sequence/rate/ntsc')=='TRUE'
    assert len(r.findall('sequence/media/audio/track'))==2
    assert r.findtext('.//file/pathurl').endswith('prueba%20con%20espacios%20%C3%B1.mov')
    assert verify_xml(out,plan)
    for track in r.findall('sequence/media/audio/track'):
        assert track.findtext('clipitem/in')=='0';assert track.findall('clipitem')[-1].findtext('out')==str(source['frames'])

@pytest.mark.parametrize('mutation',['negative','zero','outofrange','gap','overlap','order','missing','unsafe'])
def test_reject_invalid(source,mutation):
    p=make_plan(copy.deepcopy(source))
    if mutation=='negative':p['clips'][0]['in']=-1
    if mutation=='zero':p['clips'][0]['out']=0
    if mutation=='outofrange':p['clips'][1]['out']=source['frames']+1
    if mutation=='gap':p['clips'][1]['start']+=1
    if mutation=='overlap':p['clips'][1]['start']-=1
    if mutation=='order':p['clips'][1]['in']=20;rebuild(p)
    if mutation=='missing':p['source']['path']='Z:/does-not-exist.mov'
    if mutation=='unsafe':p['source']['validated']=False
    with pytest.raises(ValueError):validate(p)

def test_cache_and_resume(tmp_path):
    calls=[]
    def fail():calls.append(1);raise RuntimeError('interrumpido')
    with pytest.raises(RuntimeError): cached(tmp_path,'stage',{'a':1},fail)
    assert not (tmp_path/'stage.json').exists()
    assert cached(tmp_path,'stage',{'a':1},lambda:42)==42
    assert cached(tmp_path,'stage',{'a':1},fail)==42
    assert cached(tmp_path,'stage',{'a':2},lambda:43)==43

def test_word_handles(source,tmp_path):
    p=make_plan(source)
    # Boundaries inside words on both sides of a proposed omission.
    audio={'tracks':[{'words':[{'start':1.4,'end':1.7},{'start':3.8,'end':4.2}], 'windows':[]}]}
    reviewed=review(p,audio,{},tmp_path,False)
    assert seconds(reviewed['clips'][0]['out'],source['fps'])>=1.85
    assert seconds(reviewed['clips'][1]['in'],source['fps'])<=3.65
    assert reviewed['joins'][0]['verified'] is False
    validate(reviewed)

def test_vfr_detect_normalize(tmp_path):
    path=tmp_path/'vfr.mp4'
    run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=160x90:rate=30:duration=3','-vf',"select='not(mod(n,2))+not(mod(n,5))'",'-fps_mode','vfr','-c:v','libx264',path])
    info=inspect(path);assert info['vfr'];assert not info['validated']
    converted=normalize(info,tmp_path/'cfr.mov');assert converted['validated'];assert not converted['vfr']

def test_audio_offset_alignment(tmp_path):
    path=tmp_path/'offset.mov'
    run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=160x90:rate=30:duration=3','-itsoffset','0.2','-f','lavfi','-i','sine=frequency=700:duration=2.8:sample_rate=48000','-map','0:v','-map','1:a','-c:v','libx264','-c:a','pcm_s16le',path])
    info=inspect(path);assert not info['validated']
    converted=normalize(info,tmp_path/'aligned.mov');assert converted['validated']
    assert abs(converted['audio'][0]['start']-converted['video_start'])<.005
    import numpy as np
    samples=np.frombuffer(run(['ffmpeg','-v','error','-i',converted['path'],'-map','0:a:0','-f','s16le','-ac','1','-ar','48000','-']),dtype=np.int16)
    assert np.max(abs(samples[:9000]))==0 # silence preserves delayed acoustic event
    assert np.max(abs(samples[11000:15000]))>100

def test_no_transcript_preserves_continuity(source):
    plan=propose(source,{'transcribed':False,'tracks':[]},{'changes':[]},'TERROR',.02,[])
    assert len(plan['clips'])==1;assert plan['duration_frames']==source['frames'];validate(plan)

def test_reference_structure():
    path=ROOT/'tests'/'reference_known.xml'
    r=ET.parse(path).getroot();assert r.tag=='xmeml'
    assert r.find('.//sequence/media/video/track/clipitem') is not None

def test_separate_audio_files(source,tmp_path):
    info=prepare_audio_sources(copy.deepcopy(source),tmp_path)
    assert all(Path(a['path']).is_file() for a in info['audio'])
    p=make_plan(info);export_xml(p,tmp_path/'separate.xml')
    r=ET.parse(tmp_path/'separate.xml').getroot();tracks=r.findall('sequence/media/audio/track')
    assert [t.findtext('clipitem/sourcetrack/trackindex') for t in tracks]==['1','1']
    assert len({t.find('clipitem/file').attrib['id'] for t in tracks})==2
    assert all(t.findtext('clipitem/file/pathurl').endswith('.wav') for t in tracks)

def test_end_to_end_without_transcription(source,tmp_path,monkeypatch):
    import eneerre.pipeline as pipeline
    monkeypatch.setattr(pipeline,'ROOT',tmp_path/'app')
    project=pipeline.process(source['path'],transcribe=False,previews=False)
    p=read(project/'plan.json');validate(p);assert p['duration_frames']==source['frames']
    assert (project/'ENEERRE_ROUGH_WIP.xml').exists()
    first=(project/'audio.json').stat().st_mtime_ns
    pipeline.process(source['path'],transcribe=False,previews=False)
    assert (project/'audio.json').stat().st_mtime_ns==first
    assert list(project.glob('plan_before_*.json'))

def test_join_preview(source,tmp_path):
    p=make_plan(source);reviewed=review(p,{'tracks':[]},{},tmp_path,True)
    preview=Path(reviewed['joins'][0]['preview']);assert preview.is_file()
    import json
    metadata=json.loads(run(['ffprobe','-v','error','-show_format','-of','json',preview]))
    assert 3<float(metadata['format']['duration'])<5

def test_combined_evidence_and_reaction_protection(source):
    # Longer virtual source for selection logic only, without inventing transcript for real media.
    s=copy.deepcopy(source);s['duration']=120;s['frames']=frame(120,s['fps'])
    windows=[{'t':i*.25,'db':-40} for i in range(480)]
    visual={'samples':[{'t':i,'motion':.01} for i in range(120)],'changes':[]}
    track={'segments':[{'start':0,'end':3,'text':'prueba'}],'words':[{'start':0,'end':3,'word':'prueba'}],'vad':[{'start':0,'end':3}],'reactions':[],'windows':windows}
    a={'transcribed':True,'tracks':[track]};p=propose(s,a,visual,'TERROR',1,[]);assert len(p['clips'])>1
    track['reactions']=[{'start':60,'end':62}];p=propose(s,a,visual,'TERROR',1,[])
    assert any(seconds(c['in'],s['fps'])<=46 and seconds(c['out'],s['fps'])>=70 for c in p['clips'])
    # Visual action must stop an omission despite lack of voice.
    visual['samples']=[{'t':i,'motion':.3} for i in range(120)]
    p=propose(s,a,visual,'TERROR',1,[]);assert len(p['clips'])==1

def test_pyav_compatibility(source,tmp_path):
    from faster_whisper.audio import decode_audio
    wav=tmp_path/'decode.wav';run(['ffmpeg','-v','error','-y','-i',source['path'],'-map','0:a:0',wav])
    audio=decode_audio(str(wav));assert len(audio)>80000

def test_long_phrase_guards(source,tmp_path):
    p=make_plan(source);words=[{'start':1+i*.02,'end':1.03+i*.02} for i in range(100)]
    result=review(p,{'tracks':[{'words':words,'windows':[]}]},{},tmp_path,False)
    # All overlapping word handles extend the end past the entire phrase.
    assert seconds(result['clips'][0]['out'],source['fps'])>=3.16

def test_manual_plan_survives_reanalysis(source,tmp_path,monkeypatch):
    import eneerre.pipeline as pipeline
    monkeypatch.setattr(pipeline,'ROOT',tmp_path/'app')
    project=pipeline.process(source['path'],transcribe=False,previews=False)
    p=read(project/'plan.json');p['origin']='human_adjusted';save(project/'plan.json',p)
    before=(project/'plan.json').read_bytes()
    pipeline.process(source['path'],transcribe=False,previews=False)
    assert (project/'plan.json').read_bytes()==before
    assert (project/'proposal_latest.json').exists()

def test_gui_load_split_and_persist(source,tmp_path):
    import tkinter as tk
    from eneerre.gui import App
    plan=make_plan(source);plan['duration_seconds']=seconds(plan['duration_frames'],source['fps']);save(tmp_path/'plan.json',plan)
    root=tk.Tk();root.withdraw()
    try:
        app=App(root);app.load(tmp_path/'plan.json');assert len(app.tree.get_children())==2
        app.tree.selection_set('0');app.splitframe.set('20');app.split_clip()
        assert len(app.plan['clips'])==3
        assert app.plan['duration_frames']==plan['duration_frames'];validate(app.plan)
        assert read(tmp_path/'plan.json')['origin']=='human_adjusted'
    finally:root.destroy()

def test_audio_output_routing_matches_reference(source,tmp_path):
    p=make_plan(source);out=tmp_path/'routing.xml';export_xml(p,out)
    r=ET.parse(out).getroot();audio=r.find('sequence/media/audio')
    assert audio.findtext('channelcount')=='2'
    assert [x.text for x in audio.findall('track/outputchannelindex')]==['1','2']
    assert [x.text for x in audio.findall('outputs/group/channel/index')]==['1','2']
    reference=ET.parse(ROOT/'tests'/'reference_known.xml').getroot()
    assert [x.text for x in reference.findall('.//sequence/media/audio/track/outputchannelindex')]==['1','2']
    assert not r.findall('.//filter')

def test_merged_clip_preserves_reasons(source,tmp_path):
    p=make_plan(source);p['clips'][0]['out']=119;p['clips'][0]['reason']='preparacion';p['clips'][1]['reason']='reaccion';rebuild(p);validate(p)
    result=review(p,{'tracks':[]},{},tmp_path,False)
    assert len(result['clips'])==1
    assert 'preparacion' in result['clips'][0]['reason'] and 'reaccion' in result['clips'][0]['reason']
    validate(result)
