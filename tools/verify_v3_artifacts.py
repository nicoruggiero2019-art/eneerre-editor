from eneerre.core import ROOT,read,save,run,verify_xml,identity
from eneerre.semantic import digest
from PIL import Image,ImageDraw
import cv2,json,math
for name in ['d875128ec2c6549c99ba','e313cbf2770652c3e7b7_trial_1440_1860']:
    p=ROOT/'projects'/name;plan=read(p/'plan_v3.json');folder=p/'v3/qa';folder.mkdir(exist_ok=True);checks=[];tiles=[]
    for j in plan['joins']:
        meta=json.loads(run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',j['preview']]))
        duration=float(meta['format']['duration']);types={s['codec_type'] for s in meta['streams']}
        assert types=={'video','audio'} and 5.8<duration<6.2,(j['join'],duration,types)
        cap=cv2.VideoCapture(j['preview']);tile=Image.new('RGB',(960,294),'#16161a');draw=ImageDraw.Draw(tile)
        for n,t in enumerate([2.95,3.05]):
            cap.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,img=cap.read();assert ok
            tile.paste(Image.fromarray(cv2.cvtColor(img,cv2.COLOR_BGR2RGB)).resize((480,270)),(n*480,0))
        cap.release();draw.text((5,273),f"Join {j['join']:02} | {j['out_frame']/60:.3f}s -> {j['in_frame']/60:.3f}s",fill='white');tiles.append(tile)
        checks.append(dict(join=j['join'],duration=duration,video=True,audio=True,visual_samples_decoded=True,heard=False))
    for start in range(0,len(tiles),7):
        selected=tiles[start:start+7];sheet=Image.new('RGB',(960,294*len(selected)))
        for i,t in enumerate(selected):sheet.paste(t,(0,i*294))
        sheet.save(folder/f'joins_{start+1:02}_{start+len(selected):02}.jpg',quality=90)
    result=verify_xml(p/(plan['name']+'.xml'),plan)
    save(folder/'technical_checks.json',dict(xml=result,previews=checks,source_unchanged=identity(plan['source']['path'])==plan['source']['id'],original_unchanged=identity(plan['source']['original']['path'])==plan['source']['original']['id']))
    print(name,len(checks),'previews correctos; XML',result)
