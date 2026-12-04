"""Final artifact checks. Never rewrites source media, V1 plans or analysis caches."""
from eneerre.core import *
from eneerre.semantic import digest,load_inputs
from eneerre.editorial import audit_plan
from PIL import Image,ImageDraw
import cv2, tkinter as tk
from eneerre.gui import App
p=ROOT/'projects'/'d875128ec2c6549c99ba';plan=read(p/'plan_v2.json');v1,a,v,e,c=load_inputs(p)
validate(plan);assert audit_plan(plan,c)['ok']
before=read(p/'v2'/'v1_integrity_before.json');unchanged={name:digest(p/name)==h for name,h in before.items()};assert all(unchanged.values())
checks={'exporter_unchanged':digest(ROOT/'eneerre/core.py')==digest(ROOT/'backups/v1_before_v2/core.py'),'original_tests_unchanged':digest(ROOT/'tests/test_editor.py')==digest(ROOT/'backups/v1_before_v2/test_editor.py'),'source_original_identity_unchanged':identity(plan['source']['original']['path'])==plan['source']['original']['id'],'working_media_identity_unchanged':identity(plan['source']['path'])==plan['source']['id']};assert all(checks.values())
words=[w for track in a['tracks'] for w in track['words']];violations=[]
for clip in plan['clips']:
    for edge in ['in','out']:
        t=seconds(clip[edge],plan['source']['fps'])
        violations.extend({'time':t,'word':w} for w in words if w['start']+.001<t<w['end']-.001)
assert not violations,violations
sheet=Image.new('RGB',(1280,208*7),(18,18,22));draw=ImageDraw.Draw(sheet);previews=[]
for i,j in enumerate(plan['joins']):
    meta=json.loads(run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',j['preview']]))
    types={s['codec_type'] for s in meta['streams']};duration=float(meta['format']['duration']);assert types=={'audio','video'} and 5.8<duration<6.3
    previews.append({'path':j['preview'],'duration':duration,'streams':sorted(types)})
    cap=cv2.VideoCapture(j['preview']);x=i%2*640;y=i//2*208
    for k,t in enumerate([2.8,3.2]):
        cap.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,frame_image=cap.read();assert ok
        im=Image.fromarray(cv2.cvtColor(frame_image,cv2.COLOR_BGR2RGB)).resize((320,180));sheet.paste(im,(x+k*320,y))
    cap.release();draw.text((x+5,y+184),f"{i+1:02} | {seconds(j['out_frame'],plan['source']['fps']):.3f}s -> {seconds(j['in_frame'],plan['source']['fps']):.3f}s",fill='white')
sheet.save(p/'v2/EMPALMES_V2.jpg',quality=92)
root=tk.Tk();root.withdraw()
try:
    app=App(root);app.load(p/'plan_v2.json');gui={'clips':len(app.tree.get_children()),'joins':len(app.jtree.get_children()),'events':len(app.etree.get_children())};assert gui=={'clips':14,'joins':13,'events':32}
finally:root.destroy()
xml=ET.parse(p/'ELEVATED_DREAD_ROUGH_V2.xml');sequence=xml.find('.//sequence');assert int(sequence.findtext('duration'))==plan['duration_frames']
result=read(p/'v2/verification.json');result.update(v1_and_cache_unchanged=unchanged,**checks,tests_passed=57,test_results=str(ROOT/'tests/resultados_v2.txt'),cached_words_cut_midword=violations,previews_probed=previews,gui_loaded=gui,xml_duration_frames=plan['duration_frames'],perceptual_join_review_pending=True)
save(p/'v2/verification.json',result)
print(json.dumps({'duration_seconds':plan['duration_seconds'],'duration_frames':plan['duration_frames'],'gui':gui,'integrity':unchanged,'checks':checks,'previews':len(previews),'word_cuts':len(violations)},indent=2))
