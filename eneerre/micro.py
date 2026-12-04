"""V3 microselection: precise information dependencies, contextual density, atomic jokes/scares.
No classifier here pretends to infer meaning from silence or image differences.
"""
from __future__ import annotations
import copy,math,re
from pathlib import Path
from fractions import Fraction
from .core import read,save,rebuild,seconds
from .semantic import SemanticError
from .editorial import union,total,covered,fraction_covered

ROLES={'premise','action','clue','setup','phrase','punchline','reaction','scare_setup','tension','appearance','resolution','transition','filler','unknown'}
DECISIONS={'keep','optional','drop','review'}

def validate_micro(catalog,evidence,source):
    if catalog.get('schema_version')!=3 or catalog.get('source_id')!=source['id'] or evidence.get('source_id')!=source['id']:raise SemanticError('Catálogo V3/evidencia de otra fuente o versión.')
    units=catalog.get('units',[]);byid={u['id']:u for u in units};index={x['id']:x for x in evidence['items']}
    if len(byid)!=len(units):raise SemanticError('Unidades duplicadas.')
    def interval(a,b):
        if any(type(x) not in (int,float) or not math.isfinite(x) for x in [a,b]) or not 0<=a<b<=source['duration']+.001:raise SemanticError('Intervalo V3 inválido.')
    for u in units:
        if any(k not in u for k in ['id','event_id','start','end','role','decision','status','confidence','evidence_ids','requires','reason','information']):raise SemanticError('Unidad incompleta.')
        interval(u['start'],u['end'])
        if u['role'] not in ROLES or u['decision'] not in DECISIONS or u['status'] not in {'reviewed','candidate','rejected'}:raise SemanticError('Rol/decisión/estado inválido.')
        if not isinstance(u['confidence'],(float,int)) or not math.isfinite(u['confidence']) or not 0<=u['confidence']<=1:raise SemanticError('Confianza inválida.')
        if u['decision'] in {'keep','optional','drop'} and u['status']=='candidate':raise SemanticError('Un candidato necesita revisión antes de decidir conservar/omitir.')
        if u['status']=='reviewed' and (not u['evidence_ids'] or not u['reason'] or not u['information']):raise SemanticError('Decisión sin evidencia o explicación.')
        refs=u['evidence_ids']+u.get('counterevidence_ids',[])
        for ref in refs:
            if ref not in index:raise SemanticError('Evidencia inexistente: '+ref)
            x=index[ref]
            if x['start']>=u['end'] or x['end']<=u['start']:raise SemanticError('Evidencia fuera de la unidad: '+ref)
        modalities={index[r]['modality'] for r in u['evidence_ids']}
        if u['status']=='reviewed' and modalities=={'acoustic'}:raise SemanticError('Una característica acústica no basta para decidir valor editorial.')
        if u.get('visual_claim') and 'image' not in modalities:raise SemanticError('Afirmación visual sin fotograma: '+u['id'])
        if u.get('counterevidence_ids') and not u.get('contradiction_resolution') and u['decision']!='review':raise SemanticError('Evidencia contradictoria sin resolver.')
        if u.get('trigger')=='game' and u.get('attribution',{}).get('speaker')=='tts':raise SemanticError('TTS no puede promoverse a susto de gameplay.')
        for dep in u['requires']:
            if dep not in byid or byid[dep]['start']>u['start']:raise SemanticError('Dependencia inexistente o futura: '+dep)
    visiting=set();done=set()
    def visit(i):
        if i in visiting:raise SemanticError('Dependencias cíclicas V3.')
        if i in done:return
        visiting.add(i)
        for dep in byid[i]['requires']:visit(dep)
        visiting.remove(i);done.add(i)
    for i in byid:visit(i)
    event_ids=set()
    for e in catalog.get('events',[]):
        if e['id'] in event_ids:raise SemanticError('Acontecimiento duplicado.')
        event_ids.add(e['id'])
        if any(i not in byid for i in e['required_units']) or (e['essential'] and not e['required_units']):raise SemanticError('Información obligatoria no especificada.')
    if any(u['event_id'] not in event_ids for u in units):raise SemanticError('Unidad sin acontecimiento padre.')
    group_ids=set()
    for g in catalog.get('groups',[]):
        if g['id'] in group_ids:raise SemanticError('Grupo duplicado.')
        group_ids.add(g['id'])
        if not g['members'] or any(i not in byid for i in g['members']):raise SemanticError('Grupo con miembros inválidos.')
        roles={byid[i]['role'] for i in g['members']}
        if g['kind'] not in {'humor','humor_candidate','terror'}:raise SemanticError('Tipo de grupo desconocido.')
        if g['kind'] in {'humor','humor_candidate'} and not {'setup','punchline'}<=roles:raise SemanticError('Chiste sin preparación/remate.')
        if g['kind']=='terror' and not {'scare_setup','tension','appearance','reaction'}<=roles:raise SemanticError('Terror sin fases completas.')
        if g.get('trigger')=='game' and any(byid[i].get('trigger')=='tts_reported' for i in g['members']):raise SemanticError('Secuencia TTS clasificada como gameplay.')
        for a,b in g.get('continuous',[]):
            interval(a,b)
            if a<min(byid[i]['start'] for i in g['members']) or b>max(byid[i]['end'] for i in g['members']):raise SemanticError('Continuidad fuera del grupo.')
    for b in catalog.get('bridges',[]):
        if any(i not in byid for i in [b['after'],b['before']]+b['units']):raise SemanticError('Puente inexistente.')
        if not b['units'] or any(not byid[b['after']]['start']<=byid[i]['start']<=byid[b['before']]['start'] for i in b['units']):raise SemanticError('Puente fuera de orden.')
    for a,b in catalog.get('scope',[[0,source['duration']]]):interval(a,b)
    return True

def closure(ids,catalog):
    byid={u['id']:u for u in catalog['units']};selected=set(ids)
    while True:
        old=set(selected)
        for i in list(selected):selected.update(byid[i]['requires'])
        for g in catalog.get('groups',[]):
            if selected.intersection(g['members']):selected.update(g['members'])
        for b in catalog.get('bridges',[]):
            if {b['after'],b['before']}<=selected:selected.update(b['units'])
        if old==selected:return selected

def complement(spans,scope):
    result=[]
    for lo,hi in union(scope):
        cursor=lo
        for a,b in union(spans):
            if b<=cursor or a>=hi:continue
            if cursor<a:result.append([cursor,min(a,hi)])
            cursor=max(cursor,b)
        if cursor<hi:result.append([cursor,hi])
    return result

def selected_spans(ids,catalog):
    units={u['id']:u for u in catalog['units']};spans=[[units[i]['start'],units[i]['end']] for i in ids]
    for g in catalog.get('groups',[]):
        if set(g['members'])&set(ids):spans+=g.get('continuous',[])
    return union(spans)

def audit_micro(plan,catalog):
    selected=set(plan.get('selected_unit_ids',[]));units={u['id']:u for u in catalog['units']};violations=[]
    full={i:covered(plan,[u['start'],u['end']]) for i,u in units.items()}
    def issue(code,**kw):violations.append(dict(code=code,**kw))
    for e in catalog['events']:
        if e['essential'] and not all(full[i] for i in e['required_units']):issue('missing_information',event=e['id'],units=[i for i in e['required_units'] if not full[i]])
    for i in selected:
        if i not in units:issue('unknown_unit',unit=i);continue
        u=units[i]
        if not full[i]:issue('broken_unit',unit=i)
        if u['status']!='reviewed' or u['decision']=='drop':issue('unreviewed_or_rejected_selection',unit=i)
        for d in u['requires']:
            if not full[d]:issue('missing_context',unit=i,dependency=d)
    for g in catalog.get('groups',[]):
        active=bool(selected.intersection(g['members']))
        if active:
            if not all(full[i] for i in g['members']):issue('broken_'+g['kind'],group=g['id'])
            if not all(covered(plan,s) for s in g.get('continuous',[])):issue('broken_anticipation',group=g['id'])
    for b in catalog.get('bridges',[]):
        if {b['after'],b['before']}<=selected and not all(full[i] for i in b['units']):issue('missing_bridge',after=b['after'],before=b['before'])
    for span in plan.get('feedback_protections',[]):
        if not covered(plan,span):issue('missing_feedback_protection',span=span)
    return dict(ok=not violations,violations=violations,events=[dict(id=e['id'],title=e['title'],essential=e['essential'],complete=bool(e['required_units']) and all(full[i] for i in e['required_units']),missing=[i for i in e['required_units'] if not full[i]]) for e in catalog['events']],groups=[dict(id=g['id'],kind=g['kind'],trigger=g.get('trigger','unknown'),selected=bool(selected.intersection(g['members'])),complete=all(full[i] for i in g['members']) and all(covered(plan,s) for s in g.get('continuous',[]))) for g in catalog.get('groups',[])],scope='Cobertura de información revisada; no certifica comprensión exhaustiva ni calidad perceptual.')

def plan_micro(source,catalog,evidence,target_minutes=12,feedback=()):
    validate_micro(catalog,evidence,source)
    if not math.isfinite(target_minutes) or target_minutes<=0:raise SemanticError('Duración orientativa inválida.')
    units={u['id']:u for u in catalog['units']};eligible={i for i,u in units.items() if u['status']=='reviewed' and u['decision'] in {'keep','optional'} and u['confidence']>=.6}
    required={i for e in catalog['events'] if e['essential'] for i in e['required_units']}|{i for i,u in units.items() if u['decision']=='keep'}
    selected=closure(required,catalog)
    if not selected<=eligible:raise SemanticError('Información necesaria pendiente/contradictoria: '+', '.join(sorted(selected-eligible)))
    decisions=[]
    for i in sorted(eligible-selected,key=lambda i:(-units[i].get('value',3),units[i]['start'],i)):
        if i in selected:continue
        group=closure(selected|{i},catalog)
        if not group<=eligible:decisions.append(dict(unit=i,selected=False,reason='Contexto o puente sin revisar'));continue
        old=selected_spans(selected,catalog);new=selected_spans(group,catalog);extra=total(new)-total(old)
        utility=sum(units[j].get('value',3)*units[j]['confidence'] for j in group-selected)
        cost=.025*extra+max(0,len(new)-len(old))*.6+.09*(max(0,total(new)-target_minutes*60)-max(0,total(old)-target_minutes*60))
        choose=utility>cost;decisions.append(dict(unit=i,selected=choose,utility=round(utility,2),cost=round(cost,2),reason='Valor frente a contexto y empalmes adicionales'))
        if choose:selected=group
    spans=selected_spans(selected,catalog)
    # Unclassified material is NOT silently called filler. Retain it pending review.
    classified=[[u['start'],u['end']] for u in units.values()]
    unknown=complement(classified,catalog.get('scope',[[0,source['duration']]]))
    unknown += [[u['start'],u['end']] for u in units.values() if u['decision']=='review']
    protections=[]
    for row in feedback:
        if row.get('action') not in {'keep','protect'}:continue
        # Feedback times belong to the normalized source. Never transfer across samples.
        if row.get('source_id')!=source['id']:continue
        a,b=row.get('start'),row.get('end')
        if not all(type(x) in (int,float) and math.isfinite(x) for x in (a,b)) or not 0<=a<b<=source['duration']:raise SemanticError('Intervalo de feedback inválido.')
        protections.append([a,b])
    spans=union(spans+unknown+protections,.35)
    if not spans:raise SemanticError('No hay selección sustentada.')
    fps=float(Fraction(source['fps']));clips=[]
    for a,b in spans:
        assoc=[u for i,u in units.items() if i in selected and u['start']<b and u['end']>a]
        clips.append(dict(**{'in':max(0,math.floor(a*fps)),'out':min(source['frames'],math.ceil(b*fps))},scene_type=' / '.join(sorted({u['role'] for u in assoc})) or 'Pendiente',reason='; '.join(dict.fromkeys(u['information'] for u in assoc)) or 'Sin valor identificado: revisar antes de omitir',confidence=min([u['confidence'] for u in assoc] or [.2]),warnings=['Continuidad perceptual pendiente'],reviewed=False,unit_ids=[u['id'] for u in assoc]))
    stem=Path(source.get('original',source)['path']).stem;name=re.sub(r'[^A-Za-z0-9_]+','_',stem).upper()+'_ROUGH_V3'
    if source.get('sample_scope'):name=re.sub(r'[^A-Za-z0-9_]+','_',stem).upper()+'_ENSAYO_V3'
    plan=rebuild(dict(schema_version=3,engine_version='3.0.0',origin='reviewed_microselection',name=name,source=copy.deepcopy(source),profile=catalog.get('profile','TERROR'),target_minutes=target_minutes,clips=clips,feedback_protections=protections,selected_unit_ids=sorted(selected),selected_event_ids=sorted({units[i]['event_id'] for i in selected}),editorial_decisions=decisions,unknown_preserved=union(unknown),cold_open=False,opening=catalog.get('opening',{}),status='V3: microselección revisada; empalmes requieren escucha humana'))
    if not selected:plan.update(origin='unreviewed_candidates',status='V3 provisional: revisión semántica pendiente')
    plan['micro_audit']=audit_micro(plan,catalog)
    if not plan['micro_audit']['ok']:raise SemanticError(str(plan['micro_audit']['violations']))
    return plan

def density_audit(plan,catalog,threshold=7):
    values=[[u['start'],u['end']] for u in catalog['units'] if u['status']=='reviewed' and u['role'] not in {'filler','unknown'} and u['decision'] in {'keep','optional'}]
    for g in catalog.get('groups',[]):values+=g.get('continuous',[])
    scope=[[seconds(c['in'],plan['source']['fps']),seconds(c['out'],plan['source']['fps'])] for c in plan['clips']]
    rows=[]
    for a,b in complement(values,scope):
        if b-a<threshold:continue
        left=max((u for u in catalog['units'] if u['end']<=a+.05 and u['role'] not in {'filler','unknown'}),key=lambda u:u['end'],default=None)
        right=min((u for u in catalog['units'] if u['start']>=b-.05 and u['role'] not in {'filler','unknown'}),key=lambda u:u['start'],default=None)
        overlaps=[u for u in catalog['units'] if u['start']<b and u['end']>a]
        approved=bool(overlaps) and all(u['decision']=='drop' and u['status']=='reviewed' for u in overlaps)
        rows.append(dict(start=a,end=b,duration=round(b-a,3),classification='omisión revisada' if approved else 'sin valor identificado; revisar',before=left['information'] if left else '',after=right['information'] if right else '',unit_ids=[u['id'] for u in overlaps],auto_delete=False))
    return dict(threshold_seconds=threshold,rows=rows,note='Umbral de revisión, nunca regla de eliminación. Silencio y baja actividad no demuestran aburrimiento.')
