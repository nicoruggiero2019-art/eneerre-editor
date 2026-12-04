"""V3 artifacts and continuity on the existing XMEML/media pipeline."""
from __future__ import annotations
import argparse,copy,math,time,re
from pathlib import Path
from .core import ROOT,read,save,seconds,validate,export_xml,identity
from .semantic import SemanticError,digest
from .pipeline import review as review_v1
from .v2 import tc,ambience,preview_join,missing_intervals
from .micro import plan_micro,audit_micro,density_audit,union,total,covered,validate_micro

def load(project):
    project=Path(project).resolve();base=read(project/('plan_v2.json' if (project/'plan_v2.json').exists() else 'plan.json'));cat=read(project/'v3/micro.json');evidence=read(project/'v3/evidence.json')
    if identity(base['source']['path'])!=base['source']['id']:raise SemanticError('Medio cambiado.')
    for name,h in evidence.get('cache_fingerprints',{}).items():
        if digest(project/name)!=h:raise SemanticError('Cambió la caché: '+name)
    validate_micro(cat,evidence,base['source'])
    return base,cat,evidence,read(project/'audio.json')['result'],read(project/'visual.json')['result']

def review_micro(plan,catalog,audio,visual,folder,baseline=None,previews=True):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    # Reuse V1 frame/word correction and boundary images. Never review in a V1/V2 folder.
    before=[(c['in'],c['out']) for c in plan['clips']];review_v1(plan,audio,visual,folder,False)
    plan['boundary_adjustments']=dict(before=before,after=[(c['in'],c['out']) for c in plan['clips']])
    audit=audit_micro(plan,catalog)
    if not audit['ok']:raise SemanticError('Continuidad semántica inválida: '+str(audit['violations']))
    plan['micro_audit']=audit;units={u['id']:u for u in catalog['units']};selected=set(plan['selected_unit_ids'])
    for clip in plan['clips']:
        a=seconds(clip['in'],plan['source']['fps']);b=seconds(clip['out'],plan['source']['fps']);clip['unit_ids']=[i for i,u in units.items() if i in selected and u['start']<b and u['end']>a]
    previous={(j['out_frame'],j['in_frame']):j for j in (baseline or {}).get('joins',[])}
    for j in plan['joins']:
        pair=(j['out_frame'],j['in_frame']);out=seconds(pair[0],plan['source']['fps']);inn=seconds(pair[1],plan['source']['fps']);old=previous.get(pair)
        j['modified_from_v2']=old is None;j['verified']=False;j['warnings']=list(dict.fromkeys(j['warnings']+['Escucha y continuidad perceptual pendientes']))
        left=[units[i] for i in plan['clips'][j['join']-1]['unit_ids']];right=[units[i] for i in plan['clips'][j['join']]['unit_ids']]
        lu=max(left,key=lambda u:u['end'],default=None);ru=min(right,key=lambda u:u['start'],default=None)
        j['information_before']=lu['information'] if lu else 'Sin valor identificado';j['information_after']=ru['information'] if ru else 'Sin valor identificado'
        if lu and ru and lu.get('location')!=ru.get('location'):j['warnings'].append('Cambio de espacio: revisar orientación; no se certifica naturalidad por diferencia de imágenes.')
        j['bridges']=[b for b in catalog.get('bridges',[]) if b['before'] in (ru or {}).get('requires',[]) or (ru and b['before']==ru['id'])]
        for t,label in [(out,'OUT'),(inn,'IN')]:
            if any(s['start']+.2<t<s['end']-.2 for tr in audio['tracks'] for s in tr['segments']):j['warnings'].append(label+' dentro de segmento ASR largo: se eligió límite de cláusula; confirmar frase por escucha.')
            if any(w['start']+.001<t<w['end']-.001 for tr in audio['tracks'] for w in tr['words']):raise SemanticError('Límite corta una palabra estimada.')
        j['ambience']=[]
        for tr in audio['tracks']:
            a=ambience(tr['wav'],out,True);b=ambience(tr['wav'],inn,False)
            if a and b:
                distance=sum(abs(x-y) for x,y in zip(a['bands'],b['bands']))/2;j['ambience'].append(dict(stream=tr['stream'],db_jump=b['db']-a['db'],spectral_distance=distance))
                if abs(b['db']-a['db'])>8 or distance>.45:j['warnings'].append('Salto de ambiente/volumen: revisar sonido en el preview; no implica susto.')
        if previews:
            if old and old.get('preview') and Path(old['preview']).exists():j['preview']=old['preview'];j['preview_origin']='V2_reused_readonly'
            else:
                path=folder/f'join_{pair[0]}_{pair[1]}.mp4'
                if not path.exists():preview_join(plan['source'],*pair,path)
                j['preview']=str(path);j['preview_origin']='V3_changed_join'
        j['preview_audio']='Primera pista; todas las pistas originales se conservan en XML.'
        j['warnings']=list(dict.fromkeys(j['warnings']))
    save(folder/'review.json',plan['joins']);validate(plan);return plan

def compare(base,plan,catalog):
    old=copy.deepcopy(base);old['selected_unit_ids']=plan['selected_unit_ids'];a=audit_micro(old,catalog);b=audit_micro(plan,catalog)
    removed=union([r for c in base['clips'] for r in missing_intervals(plan,[seconds(c['in'],base['source']['fps']),seconds(c['out'],base['source']['fps'])])])
    added=union([r for c in plan['clips'] for r in missing_intervals(base,[seconds(c['in'],plan['source']['fps']),seconds(c['out'],plan['source']['fps'])])])
    classified=[]
    for u in catalog['units']:
        if u['role']=='filler' and u['decision']=='drop' and u['status']=='reviewed':
            spans=[[max(x,u['start']),min(y,u['end'])] for x,y in removed if min(y,u['end'])>max(x,u['start'])]
            if spans:classified.append(dict(id=u['id'],spans=spans,seconds=round(total(spans),3),reason=u['reason']))
    scenes=[]
    for e in catalog['events']:
        if 'original_v2_interval' not in e:continue
        lo,hi=e['original_v2_interval'];duration=lambda p:sum(max(0,min(seconds(c['out'],p['source']['fps']),hi)-max(seconds(c['in'],p['source']['fps']),lo)) for c in p['clips'])
        scenes.append(dict(id=e['id'],title=e['title'],start=lo,end=hi,v2_seconds=round(duration(base),3),v3_seconds=round(duration(plan),3)))
    return dict(baseline_name=base['name'],v2_seconds=base['duration_seconds'],v3_seconds=plan['duration_seconds'],v2_clips=len(base['clips']),v3_clips=len(plan['clips']),joins=len(plan['joins']),modified_joins=sum(j['modified_from_v2'] for j in plan['joins']),removed=removed,added=added,removed_seconds=total(removed),added_seconds=total(added),reviewed_filler_removed_seconds=total([s for row in classified for s in row['spans']]),filler_decisions=classified,events_v2=a['events'],events_v3=b['events'],groups_v2=a['groups'],groups_v3=b['groups'],lost_context=b['violations'],scenes=scenes,unknown_preserved=plan.get('unknown_preserved',[]),quality_not_proven_by_duration=True)

def reports(project,base,plan,cat,comparison):
    p=Path(project);audit_before=density_audit(base,cat);audit_after=density_audit(plan,cat);save(p/'v3/density.json',dict(baseline=audit_before,v3=audit_after));save(p/'v3/comparison.json',comparison)
    r=comparison;ess=[x for x in r['events_v3'] if x['essential']];hum=[x for x in r['groups_v3'] if x['kind']=='humor' and x['selected']];terror=[x for x in r['groups_v3'] if x['kind']=='terror' and x['selected']]
    text=['# Comparación V2 → V3',f"**{tc(base['duration_seconds'])} → {tc(plan['duration_seconds'])}** · {len(base['clips'])} → {len(plan['clips'])} fragmentos · {len(plan['joins'])} empalmes ({r['modified_joins']} nuevos). Exportador XMEML y pistas existentes conservados.",f"Eliminados del montaje anterior: **{r['removed_seconds']:.2f} s**; recuperados: **{r['added_seconds']:.2f} s**. De lo eliminado, **{r['reviewed_filler_removed_seconds']:.2f} s** corresponden a intervalos propuestos como relleno/repetición. Es una clasificación editorial revisable, no una medición objetiva de aburrimiento.",f"Información esencial completa: **{sum(x['complete'] for x in ess)}/{len(ess)}**; grupos humorísticos revisados completos: **{sum(x['complete'] for x in hum)}/{len(hum)}**; secuencias de terror completas temporalmente: **{sum(x['complete'] for x in terror)}/{len(terror)}**. La causa exacta de algunas reacciones sigue desconocida. Contexto registrado perdido: **{len(r['lost_context'])}**. Estos recuentos no demuestran que el catálogo sea exhaustivo.",'## Bloques y contexto','| Acontecimiento | Origen | V2 | V3 |','|---|---|---:|---:|']
    text.insert(4,'## Humor y terror: cobertura por grupo\n\n| Grupo | Tipo / causa | V2 | V3 |\n|---|---|---|---|\n'+'\n'.join('| '+g['id']+' | '+g['kind']+' / '+g['trigger']+' | '+('Completo' if next(x for x in r['groups_v2'] if x['id']==g['id'])['complete'] else 'Parcial/ausente')+' | '+('Completo' if g['complete'] else 'Parcial/ausente')+' |' for g in r['groups_v3']))
    for s in r['scenes']:
        if s['v2_seconds'] or s['v3_seconds']:text.append(f"| {s['title']} | {tc(s['start'])}–{tc(s['end'])} | {s['v2_seconds']:.1f}s | {s['v3_seconds']:.1f}s |")
    text+=['## Arranque',str(cat.get('opening',{}).get('chosen','natural'))+': '+next((o['reason'] for o in cat.get('opening',{}).get('candidates',[]) if o['type']=='natural'),'Inicio revisado en el catálogo.'),'Las alternativas de cold open y sus motivos quedan en plan_v3.json. No se revela el desenlace para abrir.','## Límites y revisión','Se revisaron texto y fotogramas reales, no se escuchó directamente el audio. Las unidades se seleccionan por información, no por ser diálogo. Atribución de voces y entonación pueden ser ambiguas. Los comentarios ambiguos siguen siendo candidatos, no chistes confirmados. Todos los empalmes tienen preview y quedan pendientes de revisión humana. V1/V2 fueron confirmadas importables por el usuario; importar V3 sigue pendiente.','## Empalmes (timecodes de la fuente)']
    for j in plan['joins']:
        text.append(f"- {j['join']:02}: {tc(seconds(j['out_frame'],plan['source']['fps']))} → {tc(seconds(j['in_frame'],plan['source']['fps']))}. [Preview]({Path(j['preview']).as_posix()})" if j.get('preview') else f"- {j['join']:02}: preview no solicitado.")
        flags=[w for w in j['warnings'] if 'ASR' in w or 'ambiente/' in w or 'espacio:' in w]
        if flags:text[-1]+=' '+ ' '.join(flags)
    if plan['source'].get('sample_scope'):text.insert(1,'**ENSAYO PARCIAL de otra grabación.** '+str(plan['source']['sample_scope']))
    notes=p/'v3/qa/NOTAS_REVISION.md'
    if notes.exists():text+=['## Inspección visual de empalmes',notes.read_text(encoding='utf-8')]
    (p/'COMPARACION_V2_V3.md').write_text(re.sub(r'\|\n\n(?=\|)', '|\n', '\n\n'.join(text)),encoding='utf-8')
    text=['# Auditoría contextual de tiempos muertos',f"Umbral: 7 segundos sin valor identificado, con contexto anterior/posterior. Nunca se elimina automáticamente por duración o silencio. Relleno propuesto efectivamente eliminado frente al montaje anterior: {r['reviewed_filler_removed_seconds']:.2f}s.",'## Omisiones con motivo','| Origen | Segundos | Motivo |','|---|---:|---|']
    for row in r['filler_decisions']:text.append('| '+', '.join(tc(a)+'–'+tc(b) for a,b in row['spans'])+f" | {row['seconds']:.2f} | {row['reason']} |")
    text+=['## Tiempo sin valor identificado que permanece']
    if not audit_after['rows']:text.append('No quedan intervalos continuos mayores al umbral fuera de las unidades valoradas. Esto no certifica ausencia de aburrimiento dentro de una unidad.')
    for row in audit_after['rows']:text.append(f"- {tc(row['start'])}–{tc(row['end'])}: revisar. Antes: {row['before']}. Después: {row['after']}.")
    text+=['## Silencios que se conservan','Las unidades identificadas como tensión y los intervalos de anticipación de cada grupo se conservan según su evidencia. Su valor no se decide por RMS. Los intervalos largos que aún tengan información pueden subdividirse en la interfaz; las dependencias y grupos se vuelven a comprobar.','## Dudas','No hubo escucha directa. Los límites de cláusula dentro de segmentos largos de ASR necesitan confirmación auditiva. No se afirma que toda omisión sea tiempo muerto ni que toda frase conservada sea humor.']
    (p/'AUDITORIA_TIEMPOS_MUERTOS.md').write_text(re.sub(r'\|\n\n(?=\|)', '|\n', '\n\n'.join(text)),encoding='utf-8')

def generate(project,target=12,previews=True):
    import msvcrt
    p=Path(project).resolve()
    with (p/'.processing.lock').open('a+b') as lock:
        lock.seek(0,2)
        if lock.tell()==0:lock.write(b'0');lock.flush()
        lock.seek(0)
        try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:raise SemanticError('Proyecto ocupado.')
        try:
            base,cat,e,a,v=load(p);protected=[x for x in p.glob('*.json') if x.name not in {'plan_v3.json'}]+list((p/'v2').rglob('*.json'))+[x for x in p.glob('*.xml') if '_V3' not in x.name];hashes={str(x.relative_to(p)):digest(x) for x in protected}
            plan=plan_micro(base['source'],cat,e,target,read(ROOT/'config/feedback.json') if (ROOT/'config/feedback.json').exists() else []);review_micro(plan,cat,a,v,p/'v3/previews',base,previews)
            plan['micro_catalog_sha256']=digest(p/'v3/micro.json');plan['micro_catalog_path']=str(p/'v3/micro.json')
            destination=p/'plan_v3.json'
            if destination.exists():save(p/'v3/history'/('plan_'+digest(destination)[:12]+'.json'),read(destination))
            comparison=compare(base,plan,cat);save(destination,plan);export_xml(plan,p/(plan['name']+'.xml'));reports(p,base,plan,cat,comparison)
            unchanged={name:digest(p/name)==h for name,h in hashes.items()};assert all(unchanged.values())
            save(p/'v3/verification.json',dict(previous_versions_and_cache_unchanged=unchanged,source_identity_unchanged=identity(plan['source']['path'])==plan['source']['id'],audit=plan['micro_audit'],duration_seconds=plan['duration_seconds'],clips=len(plan['clips']),joins=len(plan['joins']),paid_api_calls=0,external_model_used=False,v3_premiere_import_confirmed=False))
            print(f"V3 {tc(plan['duration_seconds'])}; {len(plan['clips'])} clips; {len(plan['joins'])} empalmes; {len(plan['selected_unit_ids'])} unidades revisadas; empalmes pendientes.",flush=True);return destination
        finally:lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='command',required=True)
    g=sub.add_parser('plan');g.add_argument('project');g.add_argument('--target',type=float,default=12);g.add_argument('--no-previews',action='store_true')
    q=sub.add_parser('prepare');q.add_argument('project')
    s=sub.add_parser('sample');s.add_argument('project');s.add_argument('--start',type=float,required=True);s.add_argument('--end',type=float,required=True);s.add_argument('--step',type=float,default=2)
    x=sub.add_parser('export-review');x.add_argument('project');x.add_argument('--start',type=float,required=True);x.add_argument('--end',type=float,required=True)
    i=sub.add_parser('import-review');i.add_argument('project');i.add_argument('response')
    o=sub.add_parser('local-model');o.add_argument('project');o.add_argument('--start',type=float,required=True);o.add_argument('--end',type=float,required=True)
    args=p.parse_args()
    if args.command=='plan':generate(args.project,args.target,not args.no_previews)
    elif args.command=='sample':
        from .v3_evidence import capture
        print(capture(args.project,args.start,args.end,args.step))
    else:
        from . import v3_review as review
        if args.command=='prepare':print(review.prepare_catalog(args.project))
        elif args.command=='export-review':print(review.export_packet(args.project,args.start,args.end))
        elif args.command=='import-review':print(review.import_packet(args.project,args.response))
        else:print(review.local_candidates(args.project,args.start,args.end))
if __name__=='__main__':main()
