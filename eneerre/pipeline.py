import argparse, json, math, wave, time, hashlib
from pathlib import Path
from .core import *

PROFILES={
 'TERROR':dict(pre=14,post=8,quiet=18,keywords=['miedo','ruido','puerta','qué fue','no puede','mierda','pará']),
 'HUMOR':dict(pre=7,post=6,quiet=14,keywords=['jaj','boludo','qué es','no puede','jod','ridículo']),
 'FUTBOL':dict(pre=12,post=8,quiet=18,keywords=['gol','penal','ganar','desafío','partido','vamos']),
 'NARRATIVO':dict(pre=12,post=8,quiet=25,keywords=['misión','historia','objetivo','dice','tenemos','buscar'])}

profile_path=ROOT/'config'/'profiles.json'
if profile_path.exists(): PROFILES.update(read(profile_path))

def cached(project,name,key,fn):
    p=project/(name+'.json'); digest=hashlib.sha256(json.dumps(key,sort_keys=True).encode()).hexdigest()
    if p.exists():
        data=read(p)
        if data.get('key')==digest:
            print('Caché: '+name,flush=True); return data['result']
    print('Etapa: '+name,flush=True); result=fn(); save(p,dict(key=digest,result=result,completed=time.time())); return result

def analyze_audio(info,project,model_name='base',transcribe=True):
    import numpy as np
    tracks=[]
    for n,a in enumerate(info['audio']):
        wav=project/f'analysis_audio_{n}.wav'
        if not wav.exists():
            tmp=wav.with_suffix('.partial.wav')
            run(['ffmpeg','-v','error','-y','-i',info['path'],'-map',f"0:{a['index']}",'-ac','1','-ar','16000','-c:a','pcm_s16le',tmp]); os.replace(tmp,wav)
        with wave.open(str(wav)) as w: samples=np.frombuffer(w.readframes(w.getnframes()),dtype=np.int16).astype(np.float32)/32768
        # 250ms envelopes, retained separately for each original stream.
        hop=4000; windows=[]
        for i in range(0,len(samples),hop):
            x=samples[i:i+hop]; rms=float(np.sqrt(np.mean(x*x)))
            windows.append(dict(t=i/16000,db=20*math.log10(max(rms,1e-7)),peak=float(np.max(np.abs(x)))))
        db=np.array([w['db'] for w in windows]); threshold=max(-30,float(np.percentile(db,80))+5)
        reactions=[dict(start=max(0,w['t']-1),end=min(info['duration'],w['t']+2),reason='Cambio de intensidad; NO prueba de susto') for i,w in enumerate(windows) if w['db']>threshold and (i==0 or w['db']-windows[max(0,i-4)]['db']>6)]
        from faster_whisper.vad import get_speech_timestamps,VadOptions
        vad=[dict(start=x['start']/16000,end=x['end']/16000) for x in get_speech_timestamps(samples,VadOptions(min_silence_duration_ms=500,speech_pad_ms=250))]
        segments=[]; words=[]
        if transcribe:
            from faster_whisper import WhisperModel
            snapshots=list((ROOT/'models'/f'models--Systran--faster-whisper-{model_name}'/'snapshots').glob('*/model.bin'))
            model_source=str(max(snapshots,key=lambda p:p.stat().st_mtime_ns).parent) if snapshots else model_name
            model=WhisperModel(model_source,device='cpu',compute_type='int8',cpu_threads=4,num_workers=1,download_root=str(ROOT/'models'))
            result,_=model.transcribe(str(wav),language='es',word_timestamps=True,vad_filter=True,beam_size=3,condition_on_previous_text=False)
            for seg in result:
                segments.append(dict(start=seg.start,end=seg.end,text=seg.text))
                words.extend(dict(start=w.start,end=w.end,word=w.word,probability=w.probability) for w in (seg.words or []))
                if len(segments)%30==0: print(f'Pista {n+1}: transcritos {seg.end:.0f}s',flush=True)
            del model
        tracks.append(dict(stream=a['index'],wav=str(wav),windows=windows,reactions=reactions,vad=vad,segments=segments,words=words))
    return dict(tracks=tracks,transcribed=transcribe,model=model_name)

def analyze_visual(info,project):
    import cv2, numpy as np
    from scenedetect import open_video,SceneManager,ContentDetector
    proxy=project/'visual_proxy.mp4'
    if not proxy.exists():
        tmp=proxy.with_name('proxy.partial.mp4')
        run(['ffmpeg','-v','error','-y','-i',info['path'],'-an','-vf','fps=1,scale=320:-2','-c:v','libx264','-preset','veryfast','-crf','28',tmp]); os.replace(tmp,proxy)
    video=open_video(str(proxy)); manager=SceneManager(); manager.add_detector(ContentDetector(threshold=32,min_scene_len=3)); manager.detect_scenes(video,show_progress=False)
    changes=[s[0].get_seconds() for s in manager.get_scene_list()[1:]]
    cap=cv2.VideoCapture(str(proxy)); prior=None; samples=[]; i=0; thumbs=[]
    while True:
        ok,img=cap.read()
        if not ok: break
        gray=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY); diff=float(np.mean(cv2.absdiff(gray,prior)))/255 if prior is not None else 0
        samples.append(dict(t=i,motion=diff,brightness=float(np.mean(gray))/255))
        if i%30==0: thumbs.append((i,img.copy()))
        prior=gray;i+=1
    cap.release()
    from PIL import Image,ImageDraw
    for batch in range(0,len(thumbs),24):
        group=thumbs[batch:batch+24]; sheet=Image.new('RGB',(960,204*math.ceil(len(group)/3)),(20,20,20)); draw=ImageDraw.Draw(sheet)
        for j,(t,img) in enumerate(group):
            pic=Image.fromarray(cv2.cvtColor(img,cv2.COLOR_BGR2RGB)); pic.thumbnail((320,180)); x=j%3*320;y=j//3*204
            sheet.paste(pic,(x,y));draw.text((x+5,y+181),f'{t//60:02}:{t%60:02}',fill='white')
        sheet.save(project/f'contact_{batch//24+1:02}.jpg',quality=85)
    return dict(samples=samples,changes=changes,note='Cambios visuales candidatos; no equivalen a escenas narrativas. Muestreo 1 FPS.')

def merge(spans):
    result=[]
    for a,b in sorted(spans):
        if b<=a: continue
        if result and a<=result[-1][1]: result[-1][1]=max(b,result[-1][1])
        else: result.append([a,b])
    return result

def propose(info,audio,visual,profile,target,feedback):
    import re
    style=ROOT/'ESTILO_ENEERRE.md';phrases=[]
    if style.exists():
        match=re.search(r'```json\s*(.*?)\s*```',style.read_text(encoding='utf-8-sig'),re.S)
        if match: phrases=json.loads(match.group(1)).get('protected_phrases',[])
    if not isinstance(phrases,list) or not all(isinstance(x,str) for x in phrases): raise ValueError('protected_phrases debe ser una lista de textos')
    p=PROFILES[profile]; length=info['duration']; protected=[(0,min(12,length)),(max(0,length-12),length)]; evidence=[]
    if not audio['transcribed'] or not any(t['words'] for t in audio['tracks']):
        spans=[[0,length]]; evidence=['Sin transcripción fiable: conservar fuente completa para revisión.']
    else:
        for track in audio['tracks']:
            for seg in track['segments']:
                keyword=any(k in seg['text'].lower() for k in p['keywords']+phrases)
                protected.append((max(0,seg['start']-(p['pre'] if keyword else 2)),min(length,seg['end']+3)))
            for v in track['vad']: protected.append((max(0,v['start']-2),min(length,v['end']+2)))
            for r in track['reactions']: protected.append((max(0,r['start']-p['pre']),min(length,r['end']+p['post'])))
        for t in visual['changes']: protected.append((max(0,t-5),min(length,t+5)))
        for f in feedback:
            if f.get('action') in ('keep','protect') and (f.get('source_id')==info['id'] or f.get('original_id')==info.get('original',info)['id']): protected.append((f['start'],f['end']))
        blocks=merge(protected); removals=[]
        # Only consider long, non-speech gaps with little visual change and stable ambience.
        for left,right in zip(blocks,blocks[1:]):
            a=left[1];b=right[0]
            motion=[s['motion'] for s in visual['samples'] if a<=s['t']<=b]
            stable=[]
            for track in audio['tracks']:
                db=[w['db'] for w in track['windows'] if a<=w['t']<=b]; stable.append(bool(db) and max(db)-min(db)<10)
            if b-a>=p['quiet'] and motion and sum(motion)/len(motion)<.035 and all(stable):
                removals.append((a+3,b-3));evidence.append(f'Omisión candidata {a+3:.2f}–{b-3:.2f}s: sin voz detectada, imagen poco cambiante y ambiente estable; revisar tensión.')
        spans=[];cursor=0
        for a,b in removals: spans.append([cursor,a]);cursor=b
        spans.append([cursor,length])
    clips=[]
    for a,b in spans:
        clips.append(dict(**{'in':max(0,frame(a,info['fps'])),'out':min(info['frames'],frame(b,info['fps']))},scene_type=profile,reason='Continuidad, voz y contexto protegidos; omisiones solo con evidencia combinada.',confidence=.45,warnings=['Evaluación narrativa humana pendiente'],reviewed=False))
    retrieved=[f for f in feedback if f.get('source_id')==info['id'] or f.get('original_id')==info.get('original',info)['id']]
    for c in clips:
        c['warnings'] += ["Feedback previo: "+f.get('text','') for f in retrieved if f.get('start',0)<seconds(c['out'],info['fps']) and f.get('end',0)>seconds(c['in'],info['fps'])]
    plan=dict(origin='automatic',feedback_examples=retrieved,schema_version=1,engine_version=VERSION,name='ELEVATED_DREAD_ROUGH_WIP' if 'DREAD' in info.get('original',info)['path'].upper() else 'ENEERRE_ROUGH_WIP',source=info,profile=profile,target_minutes=target,clips=clips,decisions=evidence,status='WIP: revisión humana pendiente',cold_open=False)
    return rebuild(plan)

def review(plan,audio,visual,project,previews=True):
    import cv2, numpy as np
    fps=plan['source']['fps']; words=[w for t in audio['tracks'] for w in t['words']]; warnings=[]
    # Merge padded word intervals once, so an arbitrarily long phrase cannot
    # outlast an iteration cap and leave a boundary inside speech.
    guarded=merge([(max(0,w['start']-.15),min(plan['source']['duration'],w['end']+.15)) for w in words])
    for c in plan['clips']:
        for start,end in guarded:
            a=seconds(c['in'],fps);b=seconds(c['out'],fps)
            if start<a<end: c['in']=max(0,math.floor(start*float(Fraction(fps))))
            if start<b<end: c['out']=min(plan['source']['frames'],math.ceil(end*float(Fraction(fps))))
    # Expanded handles may bridge an omission: merge instead of overlapping.
    merged=[]
    for c in plan['clips']:
        if merged and c['in']<=merged[-1]['out']+frame(.5,fps):
            previous=merged[-1];previous['out']=max(previous['out'],c['out'])
            if c.get('reason') and c.get('reason')!=previous.get('reason'): previous['reason']=previous.get('reason','')+' / '+c['reason']
            previous['warnings']=list(dict.fromkeys(previous.get('warnings',[])+c.get('warnings',[])))
            previous['confidence']=min(previous.get('confidence',0),c.get('confidence',0));previous['reviewed']=previous.get('reviewed',False) and c.get('reviewed',False)
            if 'evidence' in c: previous.setdefault('evidence_components',[previous.get('evidence',{})]).append(c['evidence'])
        else: merged.append(c)
    plan['clips']=merged;rebuild(plan)
    cap=cv2.VideoCapture(plan['source']['path'])
    for j,(left,right) in enumerate(zip(merged,merged[1:]),1):
        out=seconds(left['out'],fps);inn=seconds(right['in'],fps); flags=['Causa/reacción y continuidad narrativa requieren revisión humana']
        images=[]
        for t in (max(0,out-.12),inn+.12):
            cap.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,img=cap.read()
            if ok: images.append(cv2.resize(img,(320,180)))
        visual_jump=None
        if len(images)==2:
            visual_jump=float(np.mean(cv2.absdiff(images[0],images[1])))/255
            cv2.imwrite(str(project/f'join_{j:03}.jpg'),np.hstack(images))
            if visual_jump>.2: flags.append('Diferencia visual alta en bordes')
        audio_jumps=[]
        for tr in audio['tracks']:
            w=tr['windows']; l=[x['db'] for x in w if out-1<=x['t']<out];r=[x['db'] for x in w if inn<=x['t']<inn+1]
            jump=abs(sum(l)/len(l)-sum(r)/len(r)) if l and r else None; audio_jumps.append(jump)
            if jump is not None and jump>8: flags.append('Salto de ambiente mayor a 8 dB')
        item=dict(join=j,out_frame=left['out'],in_frame=right['in'],warnings=flags,visual_difference=visual_jump,audio_jump_db=audio_jumps,verified=False)
        if previews:
            preview=project/f'join_{j:03}.mp4'; pieces=[]
            for k,(a,b) in enumerate(((max(0,out-2),out),(inn,min(plan['source']['duration'],inn+2)))):
                piece=project/f'join_{j:03}_{k}.mp4'; args=['ffmpeg','-v','error','-y','-ss',str(a),'-i',plan['source']['path'],'-t',str(b-a),'-map','0:v:0','-map','0:a:0?','-vf','scale=640:-2','-c:v','libx264','-preset','veryfast','-c:a','aac',piece];run(args);pieces.append(piece)
            listing=project/f'join_{j:03}.concat'; listing.write_text(''.join("file '"+p.as_posix()+"'\n" for p in pieces),encoding='utf-8')
            run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',listing,'-c','copy',preview]);item['preview']=str(preview)
            for p in pieces: p.unlink()
            listing.unlink()
        warnings.append(item)
    cap.release(); plan['joins']=warnings
    save(project/'review.json',warnings);return plan

def _process(source,profile='TERROR',target=12,normalize_media=False,model='base',transcribe=True,previews=True):
    source=Path(source).resolve(); project=ROOT/'projects'/identity(source);project.mkdir(parents=True,exist_ok=True)
    info=cached(project,'inspection',dict(source=identity(source),version=VERSION),lambda:inspect(source))
    save(project/'status.json',dict(stage='inspection',source=str(source)))
    if not info['validated']:
        if not normalize_media: raise ValueError(str(info['warnings'])+' Activá generar medio de trabajo (--normalize).')
        def working():
            output=project/'working.mov'
            for existing in (output,project/'working.partial.mov'):
                if existing.exists():
                    candidate=inspect(existing)
                    if candidate['validated'] and abs(candidate['duration']-info['duration'])<1/float(fps_of(info)) and len(candidate['audio'])==len(info['audio']):
                        if existing!=output: os.replace(existing,output);candidate['path']=str(output);candidate['id']=identity(output)
                        return candidate
            return normalize(info,output)
        working_info=cached(project,'working',dict(id=info['id'],version=VERSION),working);working_info['original']=info;info=working_info
    info=prepare_audio_sources(info,project)
    audio=cached(project,'audio',dict(id=info['id'],model=model,transcribe=transcribe,version=VERSION),lambda:analyze_audio(info,project,model,transcribe))
    visual=cached(project,'visual',dict(id=info['id'],version=VERSION),lambda:analyze_visual(info,project))
    fp=ROOT/'config'/'feedback.json'; feedback=read(fp) if fp.exists() else []
    destination=project/'plan.json'
    preserve=destination.exists() and read(destination).get('origin','automatic')!='automatic'
    review_folder=project/'automatic_latest' if preserve else project
    review_folder.mkdir(exist_ok=True)
    if preserve: destination=project/'proposal_latest.json';print('Se conserva el plan ajustado; nueva propuesta en proposal_latest.json',flush=True)
    plan=propose(info,audio,visual,profile,target,feedback);plan=review(plan,audio,visual,review_folder,previews)
    validate(plan)
    # Preserve manual plans on every subsequent analysis run.
    if destination.exists():
        backup=project/('plan_before_'+str(time.time_ns())+'.json');backup.write_bytes(destination.read_bytes())
    save(destination,plan);export_xml(plan,project/(('AUTO_' if preserve else '')+plan['name']+'.xml'))
    notes=['# Decisiones de montaje',f"Duración: {plan['duration_seconds']/60:.2f} min. Objetivo orientativo: {target} min.",'Motor conservador: no identifica semánticamente sustos ni chistes. Puede conservar más material que el objetivo.','No validado mediante importación real en Premiere.']+plan['decisions']+[f"Empalme {j['join']}: "+'; '.join(j['warnings']) for j in plan['joins']]
    (project/('AUTO_DECISIONES.md' if preserve else 'DECISIONES.md')).write_text('\n\n'.join(notes),encoding='utf-8');save(project/'status.json',dict(stage='complete',plan=str(destination)))
    print('Resultado: '+str(project),flush=True);return project

def process(source,profile='TERROR',target=12,normalize_media=False,model='base',transcribe=True,previews=True):
    project=ROOT/'projects'/identity(source);project.mkdir(parents=True,exist_ok=True)
    import msvcrt
    with (project/'.processing.lock').open('a+b') as lock:
        lock.seek(0);lock.write(b'0');lock.flush();lock.seek(0)
        try: msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError: raise RuntimeError('Este proyecto ya se está procesando en otra ventana.')
        try: return _process(source,profile,target,normalize_media,model,transcribe,previews)
        finally:
            lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)

def main():
    parser=argparse.ArgumentParser(description='EDITOR ENEERRE — rough cuts locales')
    sub=parser.add_subparsers(dest='command',required=True)
    a=sub.add_parser('analyze');a.add_argument('source');a.add_argument('--profile',choices=PROFILES,default='TERROR');a.add_argument('--target',type=float,default=12);a.add_argument('--normalize',action='store_true');a.add_argument('--model',default='base');a.add_argument('--no-transcript',action='store_true');a.add_argument('--no-previews',action='store_true')
    e=sub.add_parser('export');e.add_argument('plan');e.add_argument('--output')
    args=parser.parse_args()
    if args.command=='analyze': process(args.source,args.profile,args.target,args.normalize,args.model,not args.no_transcript,not args.no_previews)
    else:
        p=Path(args.plan);plan=read(p);rebuild(plan);validate(plan);save(p,plan);export_xml(plan,args.output or p.with_suffix('.xml'))

if __name__=='__main__':main()
