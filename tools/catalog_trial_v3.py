"""Second recording evidence review; separate case data, no Elevated catalog reuse."""
from eneerre.core import ROOT,read,save
from eneerre.micro import complement,validate_micro
from eneerre.v3_review import save_correction
p=ROOT/'projects/e313cbf2770652c3e7b7_trial_1440_1860'
source=read(p/'plan.json')['source'];e=read(p/'v3/evidence.json');units=[];events=[]
def add(i,a,b,role,info,deps=(),essential=True,decision='keep',visual=False):
    refs=[x['id'] for x in e['items'] if x['start']<b and x['end']>a and x['modality'] in {'transcript','image'}]
    units.append(dict(id=i,event_id=i,start=a,end=b,role=role,information=info,requires=list(deps),decision=decision,status='reviewed',confidence=.82,evidence_ids=refs,reason='Información concreta del primer partido; tiempos relativos al extracto 24:00–31:00.',visual_claim=visual,attribution={'speaker':'unknown','confidence':0,'basis':'Audio mixto sin diarización'},location='match',value=4,provenance='assistant_review_text_and_sampled_images',audio_listened=False))
    events.append(dict(id=i,title=info,essential=essential,required_units=[i],original_v2_interval=[a,b]))
add('first_match',41.8,48.3,'premise','Primera fecha contra Quilmes; ENEERRE está en el banco.',visual=True)
add('halftime',196,204,'transition','Primer tiempo 0–0; espera que llegue su debut.',deps=['first_match'],visual=True)
add('expectation',206,213,'setup','Espera que lo hagan entrar después del descanso.',deps=['halftime'])
add('still_bench',235.8,242.6,'resolution','Todavía no lo hacen debutar.',deps=['expectation'])
add('free_kick',250.5,275.3,'action','Ataque, infracción y tiro libre; se conserva la acción con su preparación.',deps=['first_match'],visual=True)
add('bench_setup',275.3,281.2,'setup','No puede jugar: sigue esperando en el banco.',deps=['still_bench'])
add('messi_payoff',281.2,289.3,'punchline','Compara la espera de sesenta minutos con Messi en 2006.',deps=['bench_setup'])
add('late_hope',326.3,338.5,'reaction','Pide al profesor que lo ponga; ya van 87 minutos.',deps=['still_bench'])
add('no_debut',339.3,353.5,'resolution','Termina el partido sin que lo hayan puesto.',deps=['late_hope'],visual=True)
add('score',354.3,361,'resolution','Resultado del primer partido: 0–0.',deps=['no_debut'],visual=True)
add('closing',361.4,368.3,'punchline','Comentario de frustración: precario totalmente precario.',deps=['no_debut'],essential=False,decision='optional')
gaps=complement([[u['start'],u['end']] for u in units],[[0,source['duration']]])
for n,(a,b) in enumerate(gaps):
    if b-a<.6 or not any(x['start']<b and x['end']>a and x['modality'] in {'transcript','image'} for x in e['items']):continue
    reason=('Configuración, presentación extendida y charla antes del partido; la premisa seleccionada comunica rival y suplencia.' if b<=196 else 'Juego repetido durante la espera; se conserva el marcador, la expectativa y una acción completa.' if b<=326.3 else 'Cola de la situación sin nueva información para este relato.' if b<=368.3 else 'Tablas, próximas fechas y premios: pertenecen al siguiente relato, fuera de este ensayo de un partido.')
    add('omit_'+str(n),a,b,'filler',reason,essential=False,decision='drop')
    units[-1]['reason']=reason
cat=dict(schema_version=3,source_id=source['id'],profile='NARRATIVO',scope=[[0,source['duration']]],events=events,units=units,groups=[dict(id='bench_comparison',kind='humor',members=['bench_setup','messi_payoff'],continuous=[[275.3,289.3]],trigger='game')],bridges=[],analysis_origin='assistant_review_new_material_not_automatic_model',coverage_review_complete=True,opening=dict(chosen='natural',candidates=[dict(type='natural',reason='Presenta rival y suplencia en seis segundos; permite entender la espera.'),dict(type='humor',reason='La comparación con Messi necesita antes la suplencia; no abrir con remate aislado.'),dict(type='intrigue',reason='No hay evidencia de una intriga mejor que la pregunta de si llegará a debutar.')]))
validate_micro(cat,e,source);save(p/'v3/micro.json',cat)
save(p/'v3/generalization.json',dict(distinct_source=True,full_recording=False,original_window=[1440,1860],initial_candidates=len(read(p/'v3/initial_review_queue.json')['units']),initial_confirmed_events=0,assistant_semantic_review=True,elevated_catalog_reused=False,automatic_narrative_understanding_proven=False))
save_correction(p,'messi_payoff',dict(reason='La comparación humorística exige la espera previa en el banco; mencionar Messi por sí solo no demuestra humor.'),author='assistant_evidence_review')
print('Catálogo independiente de Ser Leyenda validado.')
