"""Dependency-aware editorial planning over evidence-reviewed events."""
from __future__ import annotations
import copy,math
from .core import frame,seconds,rebuild
from .semantic import SemanticError,validate_catalog

DEFAULT_POLICY=dict(min_confidence=.6,seconds_cost=.055,over_target_cost=.12,join_cost=1.6,short_gap_seconds=2.0)

def union(spans,gap=0):
    out=[]
    for a,b in sorted(spans):
        if out and a<=out[-1][1]+gap:out[-1][1]=max(out[-1][1],b)
        else:out.append([a,b])
    return out

def total(spans):return sum(b-a for a,b in union(spans))

def covered(plan,span):
    fps=plan['source']['fps'];a=math.floor(span[0]*float(__import__('fractions').Fraction(fps)));b=math.ceil(span[1]*float(__import__('fractions').Fraction(fps)))
    pieces=union([[c['in'],c['out']] for c in plan['clips']])
    return any(x<=a and y>=b for x,y in pieces)

def fraction_covered(plan,span):
    pieces=[[seconds(c['in'],plan['source']['fps']),seconds(c['out'],plan['source']['fps'])] for c in plan['clips']]
    return min(1,sum(max(0,min(b,span[1])-max(a,span[0])) for a,b in union(pieces))/(span[1]-span[0]))

def audit_plan(plan,catalog,selected=None):
    events={e['id']:e for e in catalog['events']};selected=set(selected if selected is not None else plan.get('selected_event_ids',[]));violations=[];rows=[]
    for eid,e in events.items():
        full=all(covered(plan,r) for r in e['protected']);ratios=[fraction_covered(plan,r) for r in e['protected']]
        phases=[dict(role=p['role'],start=p['start'],end=p['end'],covered=covered(plan,[p['start'],p['end']])) for p in e['phases']]
        rows.append(dict(id=eid,kind=e['kind'],title=e['title'],essential=e['essential'],complete=full,coverage=round(sum(ratios)/len(ratios),4),phases=phases,selected=eid in selected,status=e['review_status']))
        if e['essential'] and e['review_status']!='rejected' and not full:violations.append(dict(code='missing_required_event',event_id=eid,message='Acontecimiento obligatorio incompleto/ausente'))
        if eid in selected:
            if not full:violations.append(dict(code='broken_protected_interval',event_id=eid,message='Preparación/resolución protegida incompleta'))
            for d in e['dependencies']:
                if not all(covered(plan,r) for r in events[d]['protected']):violations.append(dict(code='missing_dependency',event_id=eid,dependency=d,message='Falta el contexto requerido'))
    return dict(ok=not violations,violations=violations,events=rows,scope='Solo acontecimientos registrados; no certifica que el catálogo sea exhaustivo.')

def score(e):
    s=e['scores']
    return e['confidence']*(2*e['importance']+1.5*s.get('entertainment',0)+1.3*s.get('personality',0)+1.3*s.get('story',0)+1.1*s.get('tension',0)+.8*s.get('novelty',0)-2*s.get('repetition',0))

def plan_events(source,catalog,evidence,target_minutes=15,policy=None):
    validate_catalog(catalog,evidence,source)
    if not math.isfinite(target_minutes) or target_minutes<=0:raise SemanticError('Objetivo temporal inválido.')
    if not catalog['events']:raise SemanticError('No hay acontecimientos revisados. Prepará o revisá el catálogo semántico; no se simula comprensión.')
    policy=dict(DEFAULT_POLICY,**(policy or {}));events={e['id']:e for e in catalog['events']}
    eligible={i for i,e in events.items() if e['review_status'] in ('supported','human_confirmed') and e['confidence']>=policy['min_confidence']}
    def closure(ids):
        result=set(ids);stack=list(ids)
        while stack:
            eid=stack.pop()
            for d in events[eid]['dependencies']:
                if d not in result:result.add(d);stack.append(d)
        return result
    def spans(ids):return union([r for eid in ids for r in events[eid]['protected']],policy['short_gap_seconds'])
    required={i for i,e in events.items() if e['essential'] and e['review_status']!='rejected'}
    selected=closure(required)
    if not selected<=eligible:raise SemanticError('Acontecimientos obligatorios/contexto necesitan revisión: '+', '.join(sorted(selected-eligible)))
    decisions=[dict(id=i,selected=True,reason='Obligatorio o dependencia de un acontecimiento obligatorio') for i in sorted(selected)]
    target=target_minutes*60
    for eid in sorted(eligible-selected,key=lambda i:(-score(events[i]),events[i]['start'],i)):
        if eid in selected:continue
        group=closure({eid})-selected
        if not group<=eligible:
            decisions.append(dict(id=eid,selected=False,reason='Dependencia pendiente de revisión'));continue
        old=spans(selected);new=spans(selected|group);extra=total(new)-total(old)
        utility=sum(score(events[i]) for i in group)
        joins=max(0,len(new)-len(old));over=max(0,total(new)-target)-max(0,total(old)-target)
        cost=policy['seconds_cost']*extra+policy['over_target_cost']*over+policy['join_cost']*joins
        # Semantic redundancy must be annotated with explicit previous event IDs.
        repeats=set(events[eid].get('repeats',[]))&selected
        if repeats and events[eid]['scores'].get('novelty',0)<2:cost+=12
        if utility>cost:
            selected|=group;decisions.extend(dict(id=i,selected=True,reason=f'Utilidad contextual {utility:.2f} > costo de tiempo/empalmes {cost:.2f}',marginal_seconds=round(extra,3)) for i in sorted(group))
        else:decisions.append(dict(id=eid,selected=False,reason=f'Contexto ya cubierto o repetición: utilidad {utility:.2f}, costo {cost:.2f}'))
    for eid in events.keys()-eligible:decisions.append(dict(id=eid,selected=False,reason='Candidato incierto o descartado: revisión humana pendiente'))
    clips=[];fps=source['fps'];fps_float=float(__import__('fractions').Fraction(fps))
    for a,b in spans(selected):
        associated=[events[i] for i in sorted(selected) if any(x<b and y>a for x,y in events[i]['protected'])]
        clips.append(dict(**{'in':max(0,math.floor(a*fps_float)),'out':min(source['frames'],math.ceil(b*fps_float))},scene_type=' / '.join(sorted({e['kind'] for e in associated})),reason='; '.join(e['title'] for e in associated),confidence=min(e['confidence'] for e in associated),event_ids=[e['id'] for e in associated],warnings=sorted({u for e in associated for u in e['uncertainties']}),reviewed=False))
    if not clips:raise SemanticError('La evidencia revisada no permite una selección sustentada.')
    name='ELEVATED_DREAD_ROUGH_V2' if 'DREAD' in source.get('original',source)['path'].upper() else 'ENEERRE_ROUGH_V2'
    plan=rebuild(dict(schema_version=2,engine_version='2.0.0',origin='semantic_catalog_planner',name=name,source=copy.deepcopy(source),profile='TERROR',target_minutes=target_minutes,clips=clips,selected_event_ids=sorted(selected),editorial_decisions=decisions,cold_open=False,semantic_catalog_origin=catalog.get('analysis_origin'),semantic_catalog_source_id=catalog['source_id'],status='V2: planificación basada en evidencia; evaluación auditiva/narrativa humana pendiente',policy=policy))
    plan['semantic_audit']=audit_plan(plan,catalog)
    if not plan['semantic_audit']['ok']:raise SemanticError('Plan inválido: '+str(plan['semantic_audit']['violations']))
    plan['target_overrun_seconds']=max(0,plan['duration_seconds']-target)
    return plan
