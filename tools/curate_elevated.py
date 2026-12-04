"""One-time assisted WIP for the located Elevated Dread source, NOT a generic detector.
Selections were read against the cached transcript and 30-second contact sheets.
Auditory/narrative join validation remains human work. Every selection is traceable.
"""
from eneerre.core import *
from eneerre.pipeline import review
p=ROOT/'projects'/'d875128ec2c6549c99ba'
plan=read(p/'plan.json')
if plan.get('origin','automatic')=='automatic': save(p/'plan_automatic_conservative.json',plan)
audio=read(p/'audio.json')['result'];visual=read(p/'visual.json')['result']
selections=[
 (16,49,'Arranque, última casa y premisa del trabajo; presentación del juego.'),
 (110,132,'Comentario sobre ruido e impresión del edificio; contexto de terror.'),
 (136,176,'Flyers y primeras puertas: establece la tarea que luego se repite.'),
 (201,230,'Puertas pendientes y reacción alrededor de 220s; mantener la preparación.'),
 (247,272,'Ascensor/transición y comentario sobre lo que pasó al cerrar la puerta.'),
 (280,322,'Sombra y posibilidad de esconderse; anticipación explícita de peligro.'),
 (395,439,'Descubre correr y esconderse; comentario sobre buscar un trabajo serio.'),
 (443,501,'Escalada, miedo a darse vuelta y esconderse; mantener la espera.'),
 (504,558,'Reacción y comentario sobre falta de luz; rasgo de personalidad.'),
 (608,622,'Salida al piso siguiente y anticipación del miedo.'),
 (628,734,'Ruidos, puerta abierta y contexto del departamento; preservar continuidad.'),
 (757,779,'Entrada al sexto piso y primera reacción al TTS; no atribuirla al juego.'),
 (795,825,'Reacción al TTS y explicación de auriculares; conservar comentario personal.'),
 (904,950,'Reacción, silla y televisor; progresión del terror.'),
 (986,1008,'Entrada al octavo piso, anticipación y puerta abierta.'),
 (1033,1068,'Pinturas, habitación y avance hacia el bebé.'),
 (1075,1126,'Preparación silenciosa, reacción al bebé y comentario posterior.'),
 (1131,1145,'Reacción posterior y cierre de la tarea del piso.'),
 (1159,1178,'Comentario sobre el susto del bebé y salida hacia último piso.'),
 (1180,1286,'Último piso, televisor, reparto y fallo del ascensor: contexto completo.'),
 (1290,1386,'Bebé, huida y desenlace; conservar tramo largo sin saltos internos.'),
 (1423,1440,'Opinión final del juego y cierre del comentario.')]
clips=[]
for a,b,reason in selections:
    clips.append(dict(**{'in':frame(a,plan['source']['fps']),'out':min(plan['source']['frames'],frame(b,plan['source']['fps']))},scene_type='TERROR',reason=reason,confidence=.55,warnings=['Selección asistida por transcripción/hojas de contacto; escuchar y revisar continuidad'],reviewed=False,evidence=dict(transcript_interval=[a,b],contact_sheets=['contact_01.jpg','contact_02.jpg'])))
plan['name']='ELEVATED_DREAD_ROUGH_WIP';plan['clips']=clips;plan['origin']='assisted_transcript_contact_review';plan['status']='WIP asistido: sin verificación auditiva humana ni importación real';plan['decisions']=[dict(start=a,end=b,reason=r) for a,b,r in selections];plan['feedback_examples']=[]
rebuild(plan);review(plan,audio,visual,p,True);validate(plan);save(p/'plan.json',plan);export_xml(plan,p/'ELEVATED_DREAD_ROUGH_WIP.xml')
lines=['# Elevated Dread — WIP asistido',f"Duración: {plan['duration_seconds']/60:.2f} minutos; {len(plan['clips'])} clips.",'La propuesta automática inicial conservó 24 minutos porque no encontró omisiones con suficiente confianza. Está guardada en plan_automatic_conservative.json. Este WIP es una selección asistida específica de esta grabación; no es prueba de que el motor genérico entienda sustos o humor.','Se revisaron la transcripción completa y las dos hojas de contacto. Los márgenes se ajustaron contra palabras; se generaron comprobaciones visuales/sonoras y previews para todos los empalmes. No se verificó auditivamente cada frase ni la calidad narrativa final. Todos los empalmes quedan pendientes de escucha humana.','Se reducen saludos y charlas con el chat, repetición de flyers y recorridos. Se conservan premisa, anticipación, esconderse/correr, reacciones, bebé, último piso y huida. El TTS se identifica como tal, no como susto del juego.','La transcripción base contiene errores del habla argentina y audio mezclado: no usar como verdad literal. No se fuerza la duración a 15 minutos si los márgenes de frases requieren más tiempo.','El XML referencia working.mov alineado y conserva el video sin recomprimir. Conservar ese archivo junto con el proyecto. Importación real en Premiere pendiente.']
for i,c in enumerate(plan['clips'],1):lines.append(f"{i:02}. {seconds(c['in'],plan['source']['fps']):.2f}–{seconds(c['out'],plan['source']['fps']):.2f}s: {c['reason']}")
lines.append('## Revisión humana por empalme')
for j in plan['joins']:lines.append(f"Empalme {j['join']:02}: "+'; '.join(j['warnings'])+f". Preview: join_{j['join']:03}.mp4")
(p/'DECISIONES.md').write_text('\n\n'.join(lines),encoding='utf-8');print(f"WIP asistido: {plan['duration_seconds']/60:.2f}min; {len(plan['clips'])} clips")
