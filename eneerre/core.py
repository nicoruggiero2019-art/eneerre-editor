from pathlib import Path
import json, subprocess, hashlib, os, math
from fractions import Fraction
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
VERSION = '1.0.0'

def run(args):
    p = subprocess.run([str(x) for x in args], capture_output=True)
    if p.returncode:
        raise RuntimeError(p.stderr.decode('utf-8', errors='replace')[-6000:])
    return p.stdout

def save(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(tmp, path)

def read(path): return json.loads(Path(path).read_text(encoding='utf-8'))
def fps_of(info): return Fraction(info['fps'])
def frame(t, fps): return math.floor(Fraction(str(t)) * Fraction(fps) + Fraction(1,2))
def seconds(n, fps): return float(Fraction(n) / Fraction(fps))

def identity(path):
    path = Path(path).resolve(); st = path.stat()
    h = hashlib.sha256(str(path).encode() + str(st.st_size).encode() + str(st.st_mtime_ns).encode())
    with path.open('rb') as f:
        h.update(f.read(1024*1024)); f.seek(max(0, st.st_size-1024*1024)); h.update(f.read())
    return h.hexdigest()[:20]

def inspect(path):
    path = Path(path).resolve()
    raw = json.loads(run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',path]))
    v = next(s for s in raw['streams'] if s['codec_type']=='video')
    fps = Fraction(v['avg_frame_rate'])
    nominal = Fraction(v['r_frame_rate'])
    # MP4/MOV duration rounding can perturb avg_frame_rate by a few ppm.
    if nominal > 0 and abs(float(fps / nominal)-1) < 0.00001: fps = nominal
    if fps <= 0: raise ValueError('FPS no disponible')
    # Full packet audit, not just nominal frame rate. Sorting handles B-frame presentation order.
    packets = json.loads(run(['ffprobe','-v','error','-select_streams','v:0','-show_packets','-show_entries','packet=pts_time,duration_time','-of','json',path]))['packets']
    pts = sorted(float(p['pts_time']) for p in packets if 'pts_time' in p)
    step = 1/float(fps)
    bad = sum(abs((b-a)-step)>max(.001,step*.025) for a,b in zip(pts,pts[1:]))
    missing = len(packets)-len(pts)
    audios = [dict(index=s['index'], channels=s['channels'], sample_rate=int(s['sample_rate']), codec=s['codec_name'], start=float(s.get('start_time',0)),duration=float(s.get('duration',raw['format']['duration']))) for s in raw['streams'] if s['codec_type']=='audio']
    start = pts[0] if pts else float(v.get('start_time',0))
    duration = (pts[-1]-start+step) if pts else float(v.get('duration',raw['format']['duration']))
    warnings=[]
    if bad or missing: warnings.append(f'Timestamps irregulares: {bad}; sin PTS: {missing}. Requiere CFR.')
    if any(abs(a['start']-start)>.005 for a in audios): warnings.append('Inicio de audio/video diferente: alinear medio de trabajo.')
    if any(abs(a['duration']-duration)>max(.1,2*step) for a in audios): warnings.append('Duración de pistas de audio diferente del video.')
    if abs(start)>.005: warnings.append('Origen temporal distinto de cero.')
    if raw['format']['format_name'] not in ('mov,mp4,m4a,3gp,3g2,mj2',): warnings.append('Contenedor requiere medio MOV/MP4 para intercambio.')
    supported = fps.denominator == 1 or fps in (Fraction(24000,1001),Fraction(30000,1001),Fraction(60000,1001))
    if not supported: warnings.append('FPS fuera del conjunto XMEML soportado: convertir CFR.')
    return dict(path=str(path), id=identity(path), fps=str(fps), width=v['width'],height=v['height'],video_codec=v['codec_name'],video_start=start,duration=duration,frames=frame(duration,fps),audio=audios,container=raw['format']['format_name'],vfr=bool(bad or missing),timestamp_audit=dict(packets=len(packets),irregular=bad,missing=missing),warnings=warnings,validated=not warnings)

def normalize(info, output):
    fps=fps_of(info)
    if not (fps.denominator==1 or fps in (Fraction(24000,1001),Fraction(30000,1001),Fraction(60000,1001))): fps=Fraction(round(float(fps)))
    args=['ffmpeg','-v','error','-y','-copyts','-i',info['path'],'-map','0:v:0']
    for a in info['audio']: args += ['-map',f"0:{a['index']}"]
    if info['vfr'] or abs(info['video_start'])>.005 or str(fps)!=info['fps']:
        args += ['-vf',f"setpts=PTS-({info['video_start']})/TB,fps={fps}",'-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p']
    else: args += ['-c:v','copy']
    if info['audio']: args += ['-af',f"asetpts=PTS-({info['video_start']})/TB,aresample=async=1:first_pts=0,apad=whole_dur={info['duration']}",'-c:a','pcm_s16le']
    tmp=Path(output).with_name('working.partial.mov')
    args += ['-t',str(info['duration']),'-map_metadata','-1',str(tmp)]
    run(args); checked=inspect(tmp)
    if abs(checked['duration']-info['duration'])>1/float(fps) or len(checked['audio'])!=len(info['audio']): raise ValueError('Conversión incompleta: duración o pistas distintas')
    if not checked['validated']: raise ValueError('Medio convertido no validado: '+str(checked['warnings']))
    os.replace(tmp,output); checked['path']=str(Path(output).resolve()); checked['id']=identity(output)
    return checked

def prepare_audio_sources(info,project):
    # Separate sidecars avoid ambiguous Premiere channel numbering across container streams.
    if len(info['audio'])>1:
        for i,a in enumerate(info['audio']):
            path=Path(project)/f'original_track_{i+1}.wav'
            if not path.exists():
                tmp=path.with_suffix('.partial.wav')
                run(['ffmpeg','-v','error','-y','-i',info['path'],'-map',f"0:{a['index']}",'-c:a','pcm_s16le',tmp]);os.replace(tmp,path)
            a['path']=str(path.resolve());a['id']=identity(path)
    return info

def validate(plan):
    s=plan['source']; fps=fps_of(s)
    if not Path(s['path']).is_file(): raise ValueError('Fuente inexistente')
    if identity(s['path']) != s['id']: raise ValueError('Fuente modificada desde la inspección')
    if not s.get('validated'): raise ValueError('Fuente sin validación temporal; generar medio de trabajo')
    for a in s['audio']:
        if 'path' in a and (not Path(a['path']).exists() or identity(a['path'])!=a['id']): raise ValueError('Pista de audio ausente o modificada')
    if not plan['clips']: raise ValueError('Plan vacío')
    end=0; previous=0
    for c in plan['clips']:
        a,b=c['in'],c['out']
        if type(a)!=int or type(b)!=int or not 0<=a<b<=s['frames']: raise ValueError('IN/OUT inválidos')
        if a<previous: raise ValueError('Orden/solapamiento de fuente inválido')
        if c['start']!=end or c['end']!=end+b-a: raise ValueError('Hueco o solapamiento de secuencia')
        previous=b; end=c['end']
    if end!=plan['duration_frames']: raise ValueError('Duración inconsistente')
    return True

def rebuild(plan):
    cursor=0
    for c in plan['clips']:
        c['start']=cursor; cursor+=c['out']-c['in']; c['end']=cursor
    plan['duration_frames']=cursor; plan['duration_seconds']=seconds(cursor,plan['source']['fps'])
    return plan

def export_xml(plan, output):
    validate(plan); s=plan['source']; fps=fps_of(s); ntsc=fps.denominator==1001; base=round(float(fps))
    def add(p,tag,value=None):
        e=ET.SubElement(p,tag)
        if value is not None: e.text=str(value)
        return e
    def rate(p):
        r=add(p,'rate'); add(r,'timebase',base); add(r,'ntsc','TRUE' if ntsc else 'FALSE')
    def video_spec(p):
        rate(p)
        for k,v in dict(width=s['width'],height=s['height'],anamorphic='FALSE',pixelaspectratio='square',fielddominance='none',colordepth=24).items(): add(p,k,v)
    root=ET.Element('xmeml',version='4'); seq=add(root,'sequence'); seq.set('id','sequence-eneerre')
    add(seq,'name',plan['name']); add(seq,'duration',plan['duration_frames']); rate(seq)
    tc=add(seq,'timecode'); rate(tc); add(tc,'string','00:00:00:00'); add(tc,'frame',0); add(tc,'displayformat','NDF')
    media=add(seq,'media'); video=add(media,'video'); video_spec(add(add(video,'format'),'samplecharacteristics')); vt=add(video,'track')
    channels=sum(a['channels'] for a in s['audio'])
    audio=add(media,'audio') if channels else None
    if channels:
        ac=add(add(audio,'format'),'samplecharacteristics'); add(ac,'depth',16); add(ac,'samplerate',48000)
        add(audio,'channelcount',channels);outputs=add(audio,'outputs');flat_channel=0
        for index,a in enumerate(s['audio'],1):
            group=add(outputs,'group');add(group,'index',index);add(group,'numchannels',a['channels']);add(group,'downmix',0)
            for _ in range(a['channels']):
                flat_channel+=1;add(add(group,'channel'),'index',flat_channel)
    tracks=[('video',1,vt,1,None)]
    flat=0
    for ai,a in enumerate(s['audio']):
        for ch in range(1,a['channels']+1):
            flat+=1;tracks.append(('audio',flat,add(audio,'track'),ch if 'path' in a else flat,ai))
    written=set()
    for i,c in enumerate(plan['clips']):
        ids=[f'clip-{i}-{kind}-{tid}' for kind,tid,_,_,_ in tracks]
        for idx,(kind,tid,track,sourcech,ai) in enumerate(tracks):
            clip=add(track,'clipitem'); clip.set('id',ids[idx]); add(clip,'name',f"{i+1:03} {c['scene_type']}")
            add(clip,'duration',s['frames']); rate(clip)
            for k in ('start','end','in','out'): add(clip,k,c[k])
            add(clip,'enabled','TRUE'); f=add(clip,'file')
            side=s['audio'][ai] if ai is not None and 'path' in s['audio'][ai] else None
            fileid=f'audio-file-{ai}' if side else 'source-file';f.set('id',fileid)
            if fileid not in written:
                path=side['path'] if side else s['path']
                add(f,'name',Path(path).name); add(f,'pathurl',Path(path).as_uri().replace('file:///','file://localhost/')); rate(f); add(f,'duration',s['frames'])
                fm=add(f,'media')
                if not side:
                    fv=add(fm,'video'); add(fv,'duration',s['frames']); video_spec(add(fv,'samplecharacteristics'))
                for a in ([side] if side else s['audio']):
                    fa=add(fm,'audio'); sc=add(fa,'samplecharacteristics'); add(sc,'depth',16); add(sc,'samplerate',a['sample_rate']); add(fa,'channelcount',a['channels'])
                written.add(fileid)
            st=add(clip,'sourcetrack'); add(st,'mediatype',kind); add(st,'trackindex',sourcech)
            for linkid,(lk,lt,_,_,_) in zip(ids,tracks):
                link=add(clip,'link'); add(link,'linkclipref',linkid); add(link,'mediatype',lk); add(link,'trackindex',lt); add(link,'clipindex',i+1)
                if lk=='audio': add(link,'groupindex',1)
    for kind,tid,track,_,_ in tracks:
        add(track,'enabled','TRUE');add(track,'locked','FALSE')
        if kind=='audio':add(track,'outputchannelindex',tid)
    ET.indent(root); Path(output).write_bytes(b'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n'+ET.tostring(root,encoding='utf-8'))
    verify_xml(output,plan)

def verify_xml(path,plan):
    root=ET.parse(path).getroot(); ids={c.attrib['id'] for c in root.findall('.//clipitem')}
    assert root.tag=='xmeml' and root.attrib['version']=='4'
    assert int(root.findtext('sequence/duration'))==plan['duration_frames']
    expected=[(c['in'],c['out'],c['start'],c['end']) for c in plan['clips']]
    for track in root.findall('.//sequence/media/video/track')+root.findall('.//sequence/media/audio/track'):
        assert [(int(c.findtext('in')),int(c.findtext('out')),int(c.findtext('start')),int(c.findtext('end'))) for c in track.findall('clipitem')]==expected
    assert all(e.text in ids for e in root.findall('.//linkclipref'))
    return True
