"""Evidence-reviewed Elevated Dread V3 case data, not a game-specific engine."""
from eneerre.core import *
from eneerre.micro import complement,validate_micro,plan_micro
p=ROOT/'projects/d875128ec2c6549c99ba';v2=read(p/'v2/events.json');evidence=read(p/'v3/evidence.json');source=read(p/'plan.json')['source'];units=[];events=[];groups=[]
old={e['id']:e for e in v2['events']};index=evidence['items']
def add(uid,event,role,a,b,info,deps=(),decision='keep',confidence=.84,reason=None,visual=False,trigger='unknown'):
    refs=[x['id'] for x in index if x['start']<b and x['end']>a and x['modality'] in ('transcript','image')]
    u=dict(id=uid,event_id=event,role=role,start=a,end=b,information=info,requires=list(deps),decision=decision,status='reviewed',confidence=confidence,evidence_ids=refs,reason=reason or 'Conservar esta información concreta; el resto del acontecimiento no queda protegido por dependencia.',visual_claim=visual,trigger=trigger,attribution=old.get(event,{}).get('attribution',{'speaker':'unknown','confidence':0,'basis':'Voz no aislada'}),location=old.get(event,{}).get('location','unknown'),value=4,provenance='assistant_review_text_and_sampled_images',audio_listened=False)
    units.append(u);return uid
add('premise','intro','premise',25.3,47.8,'Último edificio: repartir flyers para cobrar el primer salario.',visual=True)
add('access','entry_clues','action',62.8,70.5,'Cómo acceder al edificio: portero y números.',deps=['premise'])
add('missing','entry_clues','clue',70.5,76.4,'Carteles de personas desaparecidas y comentario que los reconoce.',deps=['premise'],visual=True)
add('entry','entry_payoff','transition',105,120.6,'Entrada y reacción al ambiente del edificio.',deps=['access'])
add('task','flyers','action',135.8,163.4,'Primera demostración de flyers; comparación con vivienda de estudiante y expectativa de que no pase nada.',deps=['entry','premise'],visual=True)
add('door_setup','first_disruption','scare_setup',212.8,218,'Puerta y vacilación antes del sobresalto.',deps=['task'])
add('door_impact','first_disruption','appearance',218,221.6,'Intervalo de sobresalto candidato; causa exacta no confirmada.',deps=['door_setup'])
add('door_reaction','first_disruption','reaction',221.6,229,'Reacción y pregunta por la puerta pendiente.',deps=['door_impact'])
add('elevator_setup','elevator_threat','scare_setup',254.5,260,'Cierre de ascensor antes de la figura.',deps=['task'],visual=True)
add('elevator_tension','elevator_threat','tension',260,261,'Anticipación inmediata al cierre.',deps=['elevator_setup'])
add('elevator_impact','elevator_threat','appearance',261,262.5,'Figura que cruza la puerta.',deps=['elevator_tension'],visual=True,trigger='game')
add('elevator_reaction','elevator_threat','reaction',262.5,275,'Reacción inmediata a la figura.',deps=['elevator_impact'])
add('elevator_comment','elevator_threat','resolution',282.5,290.2,'Comentario que identifica lo visto corriendo.',deps=['elevator_reaction'])
add('hide_action','hide','action',297.6,300.6,'Se descubre la posibilidad de esconderse.',deps=['elevator_impact'],visual=True)
add('hide_meaning','hide','clue',316,320.6,'Explicación completa: si permite esconderse, se vienen cosas malas.',deps=['hide_action'])
add('floor3_arrive','floor3','transition',379,388,'Ascensor y llegada al tercer piso.',deps=['hide_meaning'],visual=True)
add('run_action','floor3','action',402.8,411,'Aparece SHIFT y se descubre correr.',deps=['floor3_arrive'],visual=True)
add('job_setup','job_joke','setup',411.7,422.21,'Repartir diarios en un lugar que exige correr/esconderse.',deps=['premise','hide_action','run_action'],decision='optional')
add('job_payoff','job_joke','punchline',422.21,430.9,'Remate sobre conseguir un trabajo serio.',deps=['job_setup'],decision='optional')
add('floor3_unfinished','floor3_tension','action',442.8,452,'El ascensor exige completar el piso: explica por qué vuelve.',deps=['floor3_arrive'],visual=True)
add('fear_turn','floor3_tension','scare_setup',459.8,472.2,'No quiere darse vuelta y termina las puertas.',deps=['floor3_unfinished'])
add('hide_wait','floor3_tension','tension',478.5,497,'Escondite y espera antes de accionar el ascensor: se conserva sin diálogo.',deps=['fear_turn'],visual=True)
add('scare498','floor3_tension','appearance',497,499,'Sobresalto en el ascensor, disparador no aislado.',deps=['hide_wait'],visual=True)
add('react498','floor3_tension','reaction',499,505.8,'Reacción inmediata al sobresalto.',deps=['scare498'])
add('precario','floor3_tension','punchline',510,514.5,'Comentario posterior que califica el susto.',deps=['react498'])
add('dark_floor','light_setup','setup',519.5,534.0,'Piso 4 y pedido de luz: premisa suficiente para la reparación.',deps=['react498'],visual=True)
add('repair','light_setup','action',573.5,582,'Tablero con FIX LIGHT visible a 09:37; acción necesaria para el chiste.',deps=['dark_floor'],visual=True)
add('light_phrase','light_joke','phrase',582,588.53,'Además de repartir: comentario previo al remate.',deps=['premise','repair'],decision='optional')
add('light_payoff','light_joke','punchline',588.53,595,'Repartir diarios y encima arreglar la luz.',deps=['light_phrase'],decision='optional')
add('floor5_arrive','floor5','transition',606.8,618.4,'Sale del cuarto piso y llega al siguiente.',deps=['react498'],visual=True)
add('open_apartment','floor5','clue',630.8,644.5,'Ruidos y descubrimiento de un departamento abierto.',deps=['floor5_arrive'],visual=True)
add('woman_clue','floor5','clue',679,697.3,'Imagen de mujer y niño; la voz la relaciona con una desaparecida, sin confirmar identidad.',deps=['missing','open_apartment'],visual=True)
add('floor6_arrive','floor6_tts','transition',743,747.2,'Llegada al sexto piso.',deps=['woman_clue'])
add('tts_cause','floor6_tts','setup',759,772.5,'Contexto inmediato del sobresalto y voz no aislada.',deps=['floor6_arrive'],trigger='tts_reported')
add('tts_reaction','floor6_tts','reaction',772.5,781.1,'Se declara que el susto fue por TTS; no etiquetarlo como aparición del juego.',deps=['tts_cause'],trigger='tts_reported')
add('headphone_setup','headphone_joke','setup',794.8,805.3,'Explica que antes escuchaba de un solo lado.',deps=['tts_reaction'],decision='optional')
add('headphone_payoff','headphone_joke','punchline',805.3,810,'Ahora funcionan los dos lados: cierre de la explicación.',deps=['headphone_setup'],decision='optional')
add('turning_person','absurd_flyer','setup',817.3,834.8,'Alguien se da vuelta según el comentario y continúa la tarea.',deps=['task','tts_reaction'],decision='optional')
add('flyer_payoff','absurd_flyer','punchline',834.8,845.4,'Poner flyers como si nada de lo que pasa tuviera lógica.',deps=['turning_person'],decision='optional')
add('floor7_arrive','floor7','transition',884.5,889,'Anuncia el séptimo piso.',deps=['floor6_arrive'])
add('loquendo','floor7','setup',895.4,906.49,'Conversación sobre la voz de Loquendo previa a reacción ambigua.',deps=['floor7_arrive'],trigger='unknown')
add('floor7_reaction','floor7','reaction',906.49,925,'Reacción, silla y comentario sobre música; causa juego/TTS desconocida.',deps=['loquendo'],visual=True)
add('fifteen_setup','recovered_comment','setup',941.3,944,'Dice que el miedo que está teniendo no es serio.',deps=['floor7_reaction'],decision='optional',confidence=.68)
add('fifteen_payoff','recovered_comment','punchline',946.2,950,'Comentario sobre que le dijeron que el juego duraba quince minutos; posible humor, entonación pendiente.',deps=['fifteen_setup'],decision='optional',confidence=.68)
add('floor8_arrive','floor8','transition',986,992.6,'Anuncia el octavo piso y anticipa susto.',deps=['floor7_arrive'])
add('floor8_door','floor8','clue',1000,1015.2,'Descubre otra puerta abierta.',deps=['floor8_arrive'],visual=True)
add('paintings','paintings','clue',1033.2,1040,'Pinturas del departamento: orientación y comentario.',deps=['floor8_door'],visual=True)
add('baby_setup','baby_sequence','scare_setup',1060,1065,'Aproximación al bebé.',deps=['paintings'],visual=True)
add('baby_tension','baby_sequence','tension',1065,1068.4,'Bebé en silla y anticipación.',deps=['baby_setup'],visual=True)
add('baby_impact','baby_sequence','appearance',1068.4,1071.5,'Giro de cámara y reacción visible; disparador exacto desconocido, hay TTS simultáneo.',deps=['baby_tension'],visual=True)
add('baby_reaction','baby_sequence','reaction',1071.5,1083,'Reacción inicial, pausa y cambio a webcam; conservar lenguaje corporal.',deps=['baby_impact'],visual=True)
add('baby_comment','baby_sequence','reaction',1092.4,1102.2,'Recuperación verbal inmediata seleccionada.',deps=['baby_reaction'])
add('baby_payoff','baby_sequence','punchline',1118.5,1124,'Comentario de cierre sobre muñecos de bebés; ASR imperfecta, revisar escucha.',deps=['baby_comment'])
add('resume_game','return_to_game','transition',1144,1158.6,'Mostrá el juego, vuelve al reparto y completa las puertas pendientes.',deps=['baby_payoff'],visual=True)
add('last_arrival','last_floor','transition',1174.48,1195,'Último piso, número 9 y primera mirada al televisor.',deps=['resume_game'],visual=True)
add('tv_comment','last_floor','clue',1209,1215,'Qué son esos videos; retoma el reparto.',deps=['last_arrival'])
add('last_door','last_floor','action',1222.6,1232.5,'Solo queda una puerta: última entrega.',deps=['tv_comment','premise'],visual=True)
add('job_done','elevator_failure','resolution',1245.9,1250,'Dice que terminó el trabajo y vuelve al ascensor.',deps=['last_door'],visual=True)
add('elevator_wait','elevator_failure','tension',1257.8,1282.7,'Pedido de salir, espera que escala y fallo del ascensor; no eliminar por silencio.',deps=['job_done'],visual=True)
add('wrong_floor','elevator_failure','clue',1291.5,1300,'No era el primer piso: orientación al espacio inesperado.',deps=['elevator_wait'],visual=True)
add('baby_returns','baby_return_escape','appearance',1300,1319,'Bebé y comienzo de huida. No afirmar crecimiento no demostrado.',deps=['baby_impact','wrong_floor'],visual=True)
add('run_problem','baby_return_escape','action',1327.8,1334.5,'Pide correr y comenta que SHIFT no lo hace correr.',deps=['baby_returns','run_action'])
add('escape_route','baby_return_escape','action',1339.5,1356.6,'Encuentra por dónde pasar, figura elevada y aproximación.',deps=['run_problem'],visual=True)
add('escape_elevator','ending','transition',1360.8,1366,'Regreso al ascensor, conexión necesaria con la salida.',deps=['escape_route'],visual=True)
add('ending_setup','ending','scare_setup',1366,1374,'Primer piso y búsqueda de salida.',deps=['escape_elevator'],visual=True)
add('ending_tension','ending','tension',1374,1378.8,'Duda sobre la salida, sin anticipar el final.',deps=['ending_setup'],visual=True)
add('ending_impact','ending','appearance',1378.8,1380,'Figura que se aproxima a cámara.',deps=['ending_tension'],visual=True,trigger='game')
add('ending_reaction','ending','reaction',1380,1383,'Thanks for playing y reacción. No afirmar victoria o huida exitosa.',deps=['ending_impact'],visual=True)
add('end_setup','ending_joke','setup',1424.8,1434.2,'Valoración del juego y comparación con un laberinto de terror.',deps=['ending_reaction'],decision='optional')
add('end_payoff','ending_joke','punchline',1434.2,1440,'Te asustás cuando ganás: cierre personal, no descripción objetiva del desenlace.',deps=['end_setup'],decision='optional')

def group(i,kind,members,continuous=(),trigger='unknown'):
    groups.append(dict(id=i,kind=kind,members=members.split(),continuous=list(continuous),trigger=trigger))
group('job','humor','job_setup job_payoff',[[411.7,430.9]])
group('light','humor','dark_floor repair light_phrase light_payoff',[[573.5,595]])
group('headphones','humor','headphone_setup headphone_payoff',[[794.8,810]],trigger='tts_reported')
group('absurd','humor','turning_person flyer_payoff',[[817.3,845.4]])
group('ending_comment','humor','end_setup end_payoff',[[1424.8,1440]])
group('fifteen_candidate','humor_candidate','fifteen_setup fifteen_payoff')
group('elevator','terror','elevator_setup elevator_tension elevator_impact elevator_reaction',[[254.5,275]],trigger='game')
group('floor3_scare','terror','fear_turn hide_wait scare498 react498 precario',[[478.5,505.8]],trigger='unknown')
group('baby','terror','baby_setup baby_tension baby_impact baby_reaction baby_comment baby_payoff',[[1060,1083]],trigger='unknown')
group('final','terror','ending_setup ending_tension ending_impact ending_reaction',[[1366,1383]],trigger='game')
# Every original scene is represented; required information is explicit, not its old envelope.
requirements={'intro':['premise'],'entry_clues':['missing','access'],'entry_payoff':['entry'],'flyers':['task'],'elevator_threat':['elevator_impact','elevator_reaction'],'hide':['hide_action','hide_meaning'],'floor3':['floor3_arrive','run_action'],'floor3_tension':['floor3_unfinished','scare498','react498'],'floor5':['floor5_arrive','open_apartment','woman_clue'],'floor6_tts':['floor6_arrive','tts_cause','tts_reaction'],'floor7':['floor7_arrive','loquendo','floor7_reaction'],'floor8':['floor8_arrive','floor8_door'],'paintings':['paintings'],'baby_sequence':['baby_impact','baby_reaction'],'return_to_game':['resume_game'],'last_floor':['last_arrival','last_door'],'elevator_failure':['job_done','wrong_floor'],'baby_return_escape':['baby_returns','escape_route'],'ending':['ending_impact','ending_reaction']}
for e in v2['events']:
    events.append(dict(id=e['id'],title=e['title'],essential=e['id'] in requirements,required_units=requirements.get(e['id'],[u['id'] for u in units if u['event_id']==e['id']]),original_v2_interval=[e['start'],e['end']]))
events.append(dict(id='recovered_comment',title='Comentario de los quince minutos recuperado para valorar humor',essential=False,required_units=['fifteen_setup','fifteen_payoff']))
events.append(dict(id='omissions',title='Intervalos sin aporte suficiente en esta propuesta',essential=False,required_units=[]))
# Explicit editorial omission reasons by region, not automatic silence removal.
def omission_reason(a,b):
    if b<=25.3:return 'Convocatoria a plataformas e inicio previo al objetivo; se arranca con la premisa del trabajo.'
    if 47<=a<105:return 'Tanteo repetido del acceso o comentario lateral: conservar nota, carteles y entrada basta para conectar.'
    if 163<=a<254:return 'Reiteración de flyers y conversación de saludo/chat; se conserva la primera demostración y el sobresalto posterior.'
    if 275<=a<379:return 'Reiteración o conversación de chat entre la figura, el escondite y el siguiente piso; se retienen mecánica y explicación completa.'
    if 388<=a<402.8:return 'Conversación de juntada entre llegada al piso y nueva mecánica; no aporta al chiste del trabajo.'
    if 430<=a<478:return 'Tránsito/puertas ya demostradas; conservar la condición del ascensor y el temor antes del escondite.'
    if 505<=a<519:return 'Cola de reacción/pausa, conservando reacción inmediata y remate posterior.'
    if 534<=a<573.5:return 'Búsqueda y quejas repetidas por falta de luz; se conserva pedido inicial y reparación visible.'
    if 618<=a<679:return 'Recorrido del piso/departamento: se conserva descubrimiento de puerta abierta y pista de la mujer.'
    if 697<=a<759:return 'Reparto y chat sin nueva pista; comentario de cobrar por flyers revisado, remate poco definido para su costo de contexto.'
    if 781<=a<884:return 'Repetición de reacción/TTS o explicación de reglas del chat; se conserva causa declarada, auriculares y chiste de flyers.'
    if 925<=a<986:return 'Chat de la tele y otra reacción a TTS: autoría ambigua/repetición; se recupera el comentario de los quince minutos.'
    if 992<=a<1033:return 'Programación del stream, conversación lateral o repetir el TTS; conservar descubrimiento de puerta y orientación.'
    if 1040<=a<1060:return 'Ajuste de chat y referencia literal a latas de sopa; no hay humor demostrado. Se mantiene entrada al área del bebé.'
    if 1083<=a<1144:return 'Pausa/webcam prolongada o reacción verbal reiterada; conservar reacción inicial, recuperación verbal y comentario de cierre.'
    if 1158<=a<1174.5:return 'Reiteración del susto del bebé, seguida por llegada al último piso ya conservada.'
    if 1195<=a<1257.8:return 'Inspección repetida/recorrido entre televisor, última puerta y ascensor; conservar cada cambio de estado.'
    if 1282<=a<1291.5:return 'Cola de espera antes de constatar el piso incorrecto; dejar fallo del ascensor y orientación posterior.'
    if 1319<=a<1339.5:return 'Tanteo de pasillo o repetición verbal; preservar aparición, intento de correr y descubrimiento de salida.'
    if 1356<=a<1360.8:return 'Cola de desplazamiento; el retorno al ascensor se conserva como puente.'
    if a>=1383:return 'Pausa y gestión de TikTok después del desenlace; conservar la valoración y remate final.'
    return 'Margen/transición sin información nueva identificada entre dos unidades conservadas; sujeto a revisión perceptual.'
for n,(a,b) in enumerate(complement([[u['start'],u['end']] for u in units],[[0,1440]])):
    refs=[x['id'] for x in index if x['start']<b and x['end']>a and x['modality'] in ('transcript','image')]
    if refs:add(f'omit_{n:03}','omissions','filler',a,b,'Intervalo propuesto para omisión',decision='drop',confidence=.67,reason=omission_reason(a,b))
    # Gaps with no evidence remain unknown, and the engine retains them for review.
cat=dict(schema_version=3,source_id=source['id'],profile='TERROR',analysis_origin='assistant_review_text_and_sampled_images',audio_listened=False,scope=[[0,1440]],events=events,units=units,groups=groups,bridges=[dict(after='escape_route',before='ending_setup',units=['escape_elevator'],reason='Sin puente se salta del pasillo a la salida sin mostrar el ascensor.')],opening=dict(chosen='natural',candidates=[dict(type='natural',start=25.3,end=47.8,reason='Trabajo y objetivo en 22.5 segundos; personalidad propia y comprensión inmediata.'),dict(type='humor_cold_open',start=411.7,end=430.9,reason='Tiene remate pero exige esconderse/correr; costo de contexto y repetición. No elegido.'),dict(type='intrigue_cold_open',start=70.5,end=76.4,reason='Carteles intrigantes, pero pregunta antes de explicar trabajo. Se conserva cronológicamente tras premisa.')],spoiler=False),coverage_review_complete=False,limitations=['Revisión visual muestreada y ASR; no escucha directa.','La clasificación filler es una decisión editorial revisable, no prueba objetiva de aburrimiento.','Comentario de 15 minutos es candidato humorístico; TTS/entonación no aislados.'])
validate_micro(cat,evidence,source);save(p/'v3/micro.json',cat)
plan=plan_micro(source,cat,evidence,12);print('raw seconds',plan['duration_seconds'],'clips',len(plan['clips']),'units',len(units),'unknown',plan['unknown_preserved'])
