"""V2 review/reporting on top of V1 timing checks and exporter."""
from __future__ import annotations
import argparse,copy,json,math,wave
from pathlib import Path
from fractions import Fraction
from .core import ROOT,read,save,run,seconds,validate,export_xml
from .pipeline import review as review_v1
from .semantic import load_inputs,prepare_review,ollama_candidates,capture_window,digest,SemanticError
from .editorial import plan_events,audit_plan,fraction_covered,union


def tc(t):
    ms=round(t*1000);return f'{ms//60000:02}:{ms//1000%60:02}.{ms%1000:03}'

def missing_intervals(plan,span):
    result=[];cursor=span[0]
    for a,b in union([[seconds(c['in'],plan['source']['fps']),seconds(c['out'],plan['source']['fps'])] for c in plan['clips']]):
        if b<=cursor or a>=span[1]:continue
        if a>cursor:result.append([cursor,min(a,span[1])])
        cursor=max(cursor,b)
        if cursor>=span[1]:break
    if cursor<span[1]:result.append([cursor,span[1]])
    return result

def ambience(wav,t,start_side):
    import numpy as np
    with wave.open(str(wav)) as f:
        rate=f.getframerate();begin=max(0,t-1) if start_side else t;f.setpos(min(f.getnframes(),int(begin*rate)));raw=f.readframes(rate)
    x=np.frombuffer(raw,dtype=np.int16).astype(np.float64)/32768
    if len(x)<100:return None
    rms=float(np.sqrt(np.mean(x*x)));spec=np.abs(np.fft.rfft(x*np.hanning(len(x))))**2;freq=np.fft.rfftfreq(len(x),1/rate)
    bands=[float(spec[(freq>=a)&(freq<b)].sum()) for a,b in ((0,200),(200,800),(800,3000),(3000,8001))];total=sum(bands)
    return dict(db=20*math.log10(max(rms,1e-7)),bands=[v/max(total,1e-12) for v in bands],centroid=float((spec*freq).sum()/max(spec.sum(),1e-12)))

def preview_join(source,out_frame,in_frame,destination,handles=3):
    """One concatenated encode avoids an AAC splice between separately encoded pieces."""
    fps=source['fps'];end=seconds(out_frame,fps);start=seconds(in_frame,fps)
    left=max(0,end-handles);right=min(source['duration'],start+handles);dl=end-left;dr=right-start
    args=['ffmpeg','-v','error','-y','-ss',str(left),'-t',str(dl),'-i',source['path'],'-ss',str(start),'-t',str(dr),'-i',source['path']]
    filters=['[0:v:0]scale=640:-2,setsar=1,setpts=PTS-STARTPTS[v0]','[1:v:0]scale=640:-2,setsar=1,setpts=PTS-STARTPTS[v1]']
    if source['audio']:
        filters+=['[0:a:0]aresample=48000,asetpts=PTS-STARTPTS[a0]','[1:a:0]aresample=48000,asetpts=PTS-STARTPTS[a1]','[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]']
    else:filters+=['[v0][v1]concat=n=2:v=1:a=0[v]']
    args+=['-filter_complex',';'.join(filters),'-map','[v]','-c:v','libx264','-preset','veryfast','-crf','25']
    if source['audio']:args+=['-map','[a]','-c:a','aac']
    destination=Path(destination);destination.parent.mkdir(parents=True,exist_ok=True);tmp=destination.with_suffix('.partial.mp4');args+=[tmp];run(args);tmp.replace(destination)

def review_semantic(plan,catalog,audio,visual,folder,baseline=None,previews=True):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    # V1's word-margin correction and actual boundary-image inspection are retained.
    review_v1(plan,audio,visual,folder,False)
    audit=audit_plan(plan,catalog)
    if not audit['ok']:raise SemanticError('La selección corta contexto protegido: '+str(audit['violations']))
    plan['semantic_audit']=audit
    for clip in plan['clips']:
        a=seconds(clip['in'],plan['source']['fps']);b=seconds(clip['out'],plan['source']['fps'])
        clip['event_ids']=[e['id'] for e in catalog['events'] if e['id'] in plan['selected_event_ids'] and any(x<b and y>a for x,y in e['protected'])]
    previous={(j['out_frame'],j['in_frame']):j for j in (baseline or {}).get('joins',[])}
    for j in plan['joins']:
        pair=(j['out_frame'],j['in_frame']);out=seconds(pair[0],plan['source']['fps']);inn=seconds(pair[1],plan['source']['fps']);old=previous.get(pair);j['modified_from_v1']=old is None
        j['semantic_checks']=[]
        for e in catalog['events']:
            if e['start']<=out<=e['end'] or e['start']<=inn<=e['end']:
                j['semantic_checks'].append(dict(event_id=e['id'],dependencies=e['dependencies'],selected=e['id'] in plan['selected_event_ids']))
        left_events=[e for e in catalog['events'] if e['id'] in plan['clips'][j['join']-1].get('event_ids',[])]
        right_events=[e for e in catalog['events'] if e['id'] in plan['clips'][j['join']].get('event_ids',[])]
        leftloc=max(left_events,key=lambda e:e['end']).get('location') if left_events else None
        rightloc=min(right_events,key=lambda e:e['start']).get('location') if right_events else None
        j['location_change']=dict(before=leftloc,after=rightloc)
        if leftloc and rightloc and leftloc!=rightloc:j['warnings'].append(f'Cambio de espacio: {leftloc} → {rightloc}; comprobar orientación del espectador')
        words=[w for t in audio['tracks'] for w in t['words']]
        for t,label in ((out,'OUT'),(inn,'IN')):
            if any(w['start']<t<w['end'] for w in words):j['warnings'].append(label+' cruza una palabra estimada: corregir')
            for tr in audio['tracks']:
                if any(s['start']+.2<t<s['end']-.2 for s in tr['segments']):
                    j['warnings'].append(label+' cae dentro de un segmento de habla: revisar frase completa');break
        changes=[]
        for tr in audio['tracks']:
            before=ambience(tr['wav'],out,True);after=ambience(tr['wav'],inn,False)
            if before and after:
                distance=sum(abs(a-b) for a,b in zip(before['bands'],after['bands']))/2
                changes.append(dict(stream=tr['stream'],before=before,after=after,band_distance=distance))
                if distance>.45:j['warnings'].append('Cambio de distribución espectral del ambiente: escuchar empalme')
        j['ambience']=changes;j['warnings']=list(dict.fromkeys(j['warnings']));j['verified']=False
        if previews:
            if old and old.get('preview') and Path(old['preview']).exists():
                j['preview']=old['preview'];j['preview_origin']='V1_reused'
            else:
                preview=folder/f'join_{pair[0]}_{pair[1]}.mp4'
                if not preview.exists():preview_join(plan['source'],*pair,preview)
                j['preview']=str(preview);j['preview_origin']='V2_changed_join'
            j['preview_audio']='Primera pista original; todas las pistas se mantienen en XML.'
    save(folder/'review.json',plan['joins']);return plan

def compare(v1,v2,catalog):
    a=audit_plan(v1,catalog,selected=[]);b=audit_plan(v2,catalog);rows=[]
    for e,r1,r2 in zip(catalog['events'],a['events'],b['events']):
        rows.append(dict(id=e['id'],kind=e['kind'],title=e['title'],essential=e['essential'],review_status=e['review_status'],start=e['start'],end=e['end'],v1=r1,v2=r2,v1_missing=[r for interval in e['protected'] for r in missing_intervals(v1,interval)],v2_missing=[r for interval in e['protected'] for r in missing_intervals(v2,interval)],dependencies=e['dependencies'],confidence=e['confidence'],description=e['description'],uncertainties=e['uncertainties']))
    added=[];removed=[]
    for c in v2['clips']:added+=missing_intervals(v1,[seconds(c['in'],v2['source']['fps']),seconds(c['out'],v2['source']['fps'])])
    for c in v1['clips']:removed+=missing_intervals(v2,[seconds(c['in'],v1['source']['fps']),seconds(c['out'],v1['source']['fps'])])
    return dict(v1_seconds=v1['duration_seconds'],v2_seconds=v2['duration_seconds'],duration_is_not_quality=True,events=rows,added=union(added),removed=union(removed),v2_audit=b,changed_joins=sum(j['modified_from_v1'] for j in v2.get('joins',[])),unchanged_joins=sum(not j['modified_from_v1'] for j in v2.get('joins',[])),exclusions=catalog.get('exclusions',[]))

def report(project,v1,plan,catalog,evidence,comparison):
    def ranges(spans):return ', '.join(tc(a)+'–'+tc(b) for a,b in spans) or 'ninguno'
    supported=[r for r in comparison['events'] if r['review_status'] in ('supported','human_confirmed')]
    essential=[r for r in supported if r['essential']];humor=[r for r in supported if r['kind']=='humor']
    text=['# Elevated Dread — análisis narrativo V2',
        f"V1: **{tc(v1['duration_seconds'])}** · V2: **{tc(plan['duration_seconds'])}** · {len(plan['clips'])} clips · {len(plan['joins'])} empalmes. La duración no se usa como indicador de calidad.",
        'La importación de V1 en Premiere fue confirmada por ENEERRE. Se reutiliza exactamente el exportador; V2 tiene validación técnica, su importación concreta queda pendiente.',
        '## Qué se analizó y qué no',
        'Se reutilizaron la transcripción, VAD, intensidad y análisis visual V1. Se revisaron fotogramas reales adicionales de puntos concretos. Las interpretaciones de este catálogo fueron realizadas por el asistente con texto e imágenes, no por un modelo multimodal local instalado. No se escuchó directamente el audio en esta revisión; la atribución de voz permanece probable o desconocida. El adaptador Ollama es opcional y está desactivado por defecto; no hubo llamadas a APIs pagas.',
        'Los recuentos comparan intervalos de protección estrictos, incluidos sus márgenes: un acontecimiento parcial puede ser reconocible en V1 y aun así no contener todo el contexto marcado. La cobertura completa de un intervalo significa conservación temporal, no certificación del chiste ni de la percepción de terror. El catálogo puede no ser exhaustivo. Las frases de ASR se tratan como evidencia imperfecta y se citan por ID en v2/evidence.json.',
        '## Cambios editorialmente comprobables',
        f"Acontecimientos obligatorios del catálogo completos: V1 {sum(r['v1']['complete'] for r in essential)}/{len(essential)}; V2 {sum(r['v2']['complete'] for r in essential)}/{len(essential)}. Candidatos humorísticos revisados con intervalos de preparación/remate completos: V1 {sum(r['v1']['complete'] for r in humor)}/{len(humor)}; V2 {sum(r['v2']['complete'] for r in humor)}/{len(humor)}.",
        '- Se restituye el contexto del portero/carteles (00:53–01:20) y la puerta abierta. La referencia posterior a una desaparecida queda conectada con esa pista, sin afirmar identidad visual definitiva.',
        '- Se preserva la contradicción entre repartir flyers y tener que correr/esconderse, y se recupera el remate sobre también arreglar la luz (09:42–09:55).',
        '- Se conserva la secuencia del bebé de 17:40 a 18:45, incluido el tramo 17:48–17:55 que V1 omitía entre observación y reacción. El disparador exacto sigue sujeto a escucha; la corrección temporal es verificable.',
        '- La revisión cercana muestra latas Tomato Soup a 17:30–17:31.5. Por eso se rechaza la interpretación de esa pregunta como chiste sobre manchas: es un ejemplo de corrección por evidencia visual, no de detección por palabras.',
        '- Se conserva la aproximación final, aparición visible de 22:59 y Thanks for playing a 23:00. No se inventa una victoria o una huida exitosa. El comentario final sobre asustarse cuando se gana depende de esta escena.',
        '## Historia, humor, terror y dependencias',
        '| Acontecimiento / origen | Tipo | V1 | V2 | Dependencias |', '|---|---|---|---|---|']
    for r in comparison['events']:
        state=lambda v:'completo' if v['complete'] else f"parcial {v['coverage']*100:.0f}%" if v['coverage'] else 'ausente'
        text.append(f"| {r['id']} · {tc(r['start'])}–{tc(r['end'])} · {r['title']} | {r['kind']} / {r['review_status']} | {state(r['v1'])} | {state(r['v2'])} | {', '.join(r['dependencies']) or '—'} |")
    text+=['## Evidencia y decisiones por acontecimiento']
    for r in comparison['events']:
        e=next(e for e in catalog['events'] if e['id']==r['id']);phases='; '.join(p['role']+' '+tc(p['start'])+'–'+tc(p['end']) for p in e['phases'])
        text += [f"### {r['id']} — {r['title']}",f"**{tc(r['start'])}–{tc(r['end'])}** · confianza {r['confidence']:.2f} · {r['review_status']} · voz: {e['attribution']['speaker']} ({e['attribution']['confidence']:.2f}).",r['description'],'Fases: '+phases,'Evidencia: '+', '.join(e['evidence_ids']), 'Faltantes V1: '+ranges(r['v1_missing'])+'. Faltantes V2: '+ranges(r['v2_missing'])+'.','Dudas: '+' '.join(r['uncertainties'])]
    text+=['## Tiempo añadido y omitido frente a V1','Añadido: '+ranges(comparison['added']),'Omitido: '+ranges(comparison['removed']),
        'Se comprime el tanteo del portero y conversaciones de chat sin resolución nueva. Se excluyen reiteraciones del TTS y del susto del bebé con bajo valor marginal. Los comentarios ambiguos sobre la tele, cobrar por flyers y hacerse el valiente quedan como candidatos; no se convierten en chistes confirmados. La espera del ascensor y la huida permanecen protegidas, aunque contengan poca voz.',
        '## Empalmes: todos pendientes de revisión perceptual',f"Nuevos/modificados: {comparison['changed_joins']}; idénticos con preview V1 reutilizable: {comparison['unchanged_joins']}. Los previews nuevos se codifican con una sola concatenación para evitar un empalme intermedio de AAC."]
    for j in plan['joins']:
        text.append(f"- {j['join']:02}: {tc(seconds(j['out_frame'],plan['source']['fps']))} → {tc(seconds(j['in_frame'],plan['source']['fps']))}. {'MODIFICADO' if j['modified_from_v1'] else 'MISMO V1'}. "+'; '.join(j['warnings'])+f". Preview: {j.get('preview','no solicitado')}")
    text+=['## Reproducción y límites', 'El planificador trabaja sobre acontecimientos sustentados y cierra dependencias, protege fases y penaliza reiteración, tiempo marginal y nuevos empalmes. Las puntuaciones son criterios editables, no una medida objetiva de diversión. Ningún acontecimiento obligatorio se elimina para cumplir 15 minutos. Para una grabación nueva sin catálogo revisado, se genera un paquete de evidencia para revisión; opcionalmente un modelo Ollama local puede proponer candidatos. No se simula comprensión automática cuando no hay un modelo configurado.','Los 26 tests V1 se mantienen y se agregan pruebas de dependencias, fases y protección del proyecto. Consultar tests/resultados_v2.txt y v2/verification.json.']
    (Path(project)/'ANALISIS_NARRATIVO.md').write_text('\n\n'.join(text),encoding='utf-8')

def _generate(project,target=15,previews=True):
    project=Path(project).resolve();v1,audio,visual,evidence,catalog=load_inputs(project)
    originals={p.name:digest(p) for p in [project/'plan.json',project/'ELEVATED_DREAD_ROUGH_WIP.xml',project/'audio.json',project/'visual.json'] if p.exists()}
    policy_file=ROOT/'config'/'editorial_v2.json';config=read(policy_file) if policy_file.exists() else {}
    plan=plan_events(v1['source'],catalog,evidence,target,config.get('policy'))
    plan['semantic_catalog_path']=str(project/'v2'/'events.json');plan['semantic_catalog_sha256']=digest(project/'v2'/'events.json')
    review_semantic(plan,catalog,audio,visual,project/'v2'/'previews',v1,previews);validate(plan)
    comparison=compare(v1,plan,catalog);save(project/'v2'/'comparison.json',comparison)
    destination=project/'plan_v2.json'
    if destination.exists():
        backup=project/'v2'/'history';backup.mkdir(exist_ok=True);(backup/('plan_v2_'+digest(destination)[:12]+'.json')).write_bytes(destination.read_bytes())
    save(destination,plan);export_xml(plan,project/(plan['name']+'.xml'));report(project,v1,plan,catalog,evidence,comparison)
    unchanged={name:digest(project/name)==h for name,h in originals.items()}
    if not all(unchanged.values()):raise RuntimeError('La integridad de V1/caché cambió inesperadamente.')
    save(project/'v2'/'verification.json',dict(v1_and_cache_unchanged=unchanged,semantic_audit=plan['semantic_audit'],duration_seconds=plan['duration_seconds'],clips=len(plan['clips']),joins=len(plan['joins']),new_previews=comparison['changed_joins'],v1_import_confirmed_by_user=True,v2_import_confirmed=False,paid_api_calls=0,semantic_analysis_origin=catalog['analysis_origin']))
    print(f"V2: {tc(plan['duration_seconds'])}, {len(plan['clips'])} clips, {len(plan['joins'])} empalmes. V1 y caché intactos.",flush=True)
    return destination

def generate(project,target=15,previews=True):
    import msvcrt
    project=Path(project).resolve()
    with (project/'.processing.lock').open('a+b') as lock:
        lock.seek(0,2)
        if lock.tell()==0:lock.write(b'0');lock.flush()
        lock.seek(0)
        try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:raise SemanticError('Este proyecto ya tiene otro análisis/planificación en curso.')
        try:return _generate(project,target,previews)
        finally:lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)

def main():
    p=argparse.ArgumentParser(description='EDITOR ENEERRE V2 — análisis semántico y planificación')
    sub=p.add_subparsers(dest='command',required=True)
    g=sub.add_parser('plan');g.add_argument('project');g.add_argument('--target',type=float,default=15);g.add_argument('--no-previews',action='store_true')
    r=sub.add_parser('prepare');r.add_argument('project')
    w=sub.add_parser('sample-window');w.add_argument('project');w.add_argument('--start',type=float,required=True);w.add_argument('--end',type=float,required=True);w.add_argument('--step',type=float,default=1)
    a=sub.add_parser('analyze-window');a.add_argument('project');a.add_argument('--start',type=float,required=True);a.add_argument('--end',type=float,required=True)
    args=p.parse_args()
    if args.command=='plan':generate(args.project,args.target,not args.no_previews)
    elif args.command=='prepare':print(prepare_review(args.project))
    elif args.command=='sample-window':print(capture_window(args.project,args.start,args.end,args.step))
    else:
        project=Path(args.project);prepare_review(project);evidence=read(project/'v2'/'evidence.json');source=read(project/'plan.json')['source'];config=read(ROOT/'config'/'editorial_v2.json')['ollama'];catalog=ollama_candidates(evidence,source,config,args.start,args.end);save(project/'v2'/f'candidates_{args.start:g}_{args.end:g}.json',catalog);print('Candidatos guardados; requieren revisión antes de incorporarse a events.json.')

if __name__=='__main__':main()
