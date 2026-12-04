"""Focused frame evidence only; reuses all V1 transcript/audio/visual caches."""
from eneerre.core import *
import cv2
from PIL import Image,ImageDraw
p=ROOT/'projects'/'d875128ec2c6549c99ba';folder=p/'v2';images=folder/'frames';images.mkdir(exist_ok=True)
plan=read(p/'plan.json');a=read(p/'audio.json')['result'];items=[]
for ti,tr in enumerate(a['tracks']):
    for si,s in enumerate(tr['segments']):items.append(dict(id=f't{ti}s{si:04d}',modality='transcript',start=s['start'],end=s['end'],text=s['text'],speaker='unknown',speaker_confidence=0,origin='cached_faster_whisper_base'))
    for ri,r in enumerate(tr['reactions']):items.append(dict(id=f'a{ti}r{ri:04d}',modality='acoustic',start=r['start'],end=r['end'],description='Cambio de intensidad sin clasificación semántica'))
groups={
'intro':[26,36,44,58,71,94,107,126,137,160,177,205],
'early_threats':[214,218,220,248,258,262,266,286,299,316,380,406],
'light_and_wait':[423,447,459,478,494,500,506,511,532,559,574,590],
'floors':[610,626,642,655,681,696,725,750,768,809,886,906],
'floor7_8':[918,933,948,958,974,990,1008,1037,1052,1064,1076,1084],
'baby':[1087,1088,1089,1090,1091,1092,1094,1100,1119,1138,1162,1185],
'final_floor':[1194,1203,1215,1227,1245,1258,1271,1283,1290,1302,1306,1312],
'ending':[1322,1330,1338,1344,1352,1362,1371,1377,1380,1384,1388,1395]}
groups.update(baby_reveal=[1063,1065,1066,1067,1068,1069,1070,1071,1072,1073,1074,1075],late_reveal=[1376,1377,1377.25,1377.5,1377.75,1378,1378.25,1378.5,1378.75,1379,1380,1381],earlier_scare=[216,219,219.5,220,221,222,260,261,262,263,264,265],elevator_reveal=[494,496,497,498,499,500,501,502,503,504,505,506])
groups['literal_soup']=[1049.5,1050,1050.5,1051,1051.5,1052,1052.5]
cap=cv2.VideoCapture(plan['source']['path'])
for name,times in groups.items():
    sheet=Image.new('RGB',(1920,298*3),(18,18,22));draw=ImageDraw.Draw(sheet)
    for i,t in enumerate(times):
        file=images/f'f_{int(t*1000)}.jpg'
        if not file.exists():
            cap.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,img=cap.read()
            if not ok:raise RuntimeError(f'Frame no disponible: {t}')
            cv2.imwrite(str(file),cv2.resize(img,(960,540)),[cv2.IMWRITE_JPEG_QUALITY,91])
        image=Image.open(file);image.thumbnail((480,270));x=i%4*480;y=i//4*298;sheet.paste(image,(x,y));draw.text((x+6,y+273),f'{int(t//60):02}:{t%60:05.2f} | f_{int(t*1000)}',fill='white')
        items.append(dict(id=f'f_{int(t*1000)}',modality='image',start=t,end=t+1/60,path=str(file),sha256=hashlib.sha256(file.read_bytes()).hexdigest(),origin='focused_source_frame',audio_heard=False))
    sheet.save(folder/f'evidence_{name}.jpg',quality=92)
cap.release()
index=dict(schema_version=2,source_id=plan['source']['id'],duration=plan['source']['duration'],fps=plan['source']['fps'],cache_fingerprints={n:hashlib.sha256((p/n).read_bytes()).hexdigest() for n in ('audio.json','visual.json')},items=list({x['id']:x for x in items}.values()))
save(folder/'evidence.json',index);print(len(index['items']),'evidence records;',sum(x['modality']=='image' for x in index['items']),'focused frames; no retranscription')
