"""Selective evidence for V3; isolated from immutable V2 evidence/caches."""
from .core import *
from .semantic import digest,SemanticError,make_text_evidence
import shutil

def prepare(project):
    project=Path(project).resolve();folder=project/'v3';folder.mkdir(exist_ok=True)
    if not (folder/'evidence.json').exists():
        old=project/'v2/evidence.json'
        if old.exists():shutil.copy2(old,folder/'evidence.json')
        else:save(folder/'evidence.json',make_text_evidence(project))
    return folder

def capture(project,start,end,step=2):
    import cv2
    from PIL import Image,ImageDraw
    folder=prepare(project);plan=read(Path(project)/'plan.json');source=plan['source']
    if not 0<=start<end<=source['duration']+.001 or not math.isfinite(step) or step<=0 or math.ceil((end-start)/step)>48:raise SemanticError('Ventana inválida; máximo 48 fotogramas por revisión.')
    if identity(source['path'])!=source['id']:raise SemanticError('Fuente modificada.')
    index=read(folder/'evidence.json');byid={x['id']:x for x in index['items']};frames=folder/'frames';frames.mkdir(exist_ok=True);chosen=[];cap=cv2.VideoCapture(source['path']);fps=float(Fraction(source['fps']))
    try:
        for i in range(math.ceil((end-start)/step)):
            t=start+i*step;fid=f'f_{round(t*1000)}'
            if fid not in byid:
                cap.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,img=cap.read()
                if not ok:raise SemanticError('No se pudo leer fotograma.')
                actual=(round(cap.get(cv2.CAP_PROP_POS_FRAMES))-1)/fps
                if abs(actual-t)>2/fps:raise SemanticError('Seek fuera de tolerancia.')
                path=frames/(fid+'.jpg');cv2.imwrite(str(path),cv2.resize(img,(960,540)))
                byid[fid]=dict(id=fid,modality='image',start=actual,end=actual+1/fps,path=str(path),sha256=digest(path),origin='v3_focused_frame',audio_heard=False)
            chosen.append(byid[fid])
    finally:cap.release()
    index['items']=list(byid.values());save(folder/'evidence.json',index)
    sheet=Image.new('RGB',(1440,222*math.ceil(len(chosen)/4)),(18,18,22));draw=ImageDraw.Draw(sheet)
    for i,item in enumerate(chosen):
        x=i%4*360;y=i//4*222;sheet.paste(Image.open(item['path']).resize((360,202)),(x,y));draw.text((x+4,y+204),item['id']+' '+str(round(item['start'],2))+'s',fill='white')
    path=folder/f'window_{start:g}_{end:g}.jpg';sheet.save(path,quality=91);return path

def prepare_trial(path,start,end):
    """Bounded second-recording trial. Original offset is explicit; not a full edit."""
    from .pipeline import cached,analyze_audio,analyze_visual
    if not 0<=start<end or end-start>900:raise SemanticError('Ensayo selectivo: 1 a 900 segundos.')
    original=Path(path).resolve();original_id=identity(original);project=ROOT/'projects'/f'{original_id}_trial_{start:g}_{end:g}';project.mkdir(exist_ok=True)
    work=project/'working.mov'
    if not work.exists():
        tmp=project/'working.partial.mov'
        run(['ffmpeg','-v','error','-y','-ss',str(start),'-i',original,'-t',str(end-start),'-map','0:v:0','-map','0:a?','-vf','setpts=PTS-STARTPTS','-af','asetpts=PTS-STARTPTS','-c:v','libx264','-preset','ultrafast','-crf','18','-threads','4','-c:a','pcm_s16le',tmp]);tmp.replace(work)
    info=cached(project,'inspection',dict(id=identity(work),version=1),lambda:inspect(work))
    if not info['validated']:raise SemanticError('Ensayo requiere normalización: '+str(info['warnings']))
    info['original']=dict(path=str(original),id=original_id);info['sample_scope']=dict(original_start=start,original_end=end,full_recording=False,notice='Ensayo parcial; timecodes del plan relativos al extracto, sumar original_start.')
    audio=cached(project,'audio',dict(id=info['id'],model='base',trial=1),lambda:analyze_audio(info,project))
    visual=cached(project,'visual',dict(id=info['id'],trial=1),lambda:analyze_visual(info,project))
    if not (project/'plan.json').exists():
        clip=dict(**{'in':0,'out':info['frames']},scene_type='ENSAYO',reason='Muestra original íntegra antes de microselección',confidence=.3,warnings=['Ensayo parcial'],reviewed=False)
        save(project/'plan.json',rebuild(dict(schema_version=1,name=original.stem.replace(' ','_')+'_MUESTRA',source=info,profile='FUTBOL',target_minutes=5,clips=[clip],origin='trial_source',cold_open=False)))
    save(project/'trial_scope.json',dict(source=str(original),source_identity=original_id,start=start,end=end,full_recording=False))
    prepare(project);print(str(project),flush=True);return project
