# EDITOR ENEERRE V2 — uso y alcance

V2 extiende la instalación existente. No cambia el exportador, los 26 tests V1, el medio original ni la caché de Elevated Dread. El usuario confirmó que V1 importa correctamente en Premiere y sirve como rough cut. La importación específica de V2 todavía debe verificarse manualmente.

## Resultado de Elevated Dread

En projects/d875128ec2c6549c99ba:

- plan.json y ELEVATED_DREAD_ROUGH_WIP.xml: V1 intacta, 15:38.417.
- plan_v2.json y ELEVATED_DREAD_ROUGH_V2.xml: V2 independiente, 17:04.833, 61.490 fotogramas a 60 FPS según el manifiesto.
- ANALISIS_NARRATIVO.md: comparación con timecodes originales, fases, dependencias, incertidumbres y decisiones.
- v2/events.json: 32 acontecimientos; incluye interpretaciones sustentadas, candidatos pendientes y un falso candidato descartado por evidencia visual.
- v2/evidence.json: referencias a los 191 segmentos transcritos en V1, candidatos acústicos y fotogramas reales revisados.
- v2/previews/: previews de los 13 empalmes vigentes; los nombres contienen OUT e IN originales. Puede haber previews en caché de propuestas V2 anteriores; el plan y el informe enumeran los vigentes.
- v2/comparison.json y v2/verification.json: comparación y comprobaciones en formato estructurado.
- v2/v1_integrity_before.json: SHA-256 de V1 y caché previo al trabajo; se comprueba que sigan iguales.

La V2 recupera carteles/entrada, preparación de las mecánicas, el comentario de repartir diarios y arreglar la luz, referencias de piso y la secuencia del bebé que V1 cortaba entre 17:48 y 17:55. Conserva la aparición final de 22:59 seguida de Thanks for playing; no inventa una huida exitosa. La pregunta sobre sopa de tomate se descartó como humor al encontrar las latas rotuladas en pantalla.

Los recuentos del informe miden si se conservan intervalos completos de protección; no son puntuaciones objetivas de calidad. Un acontecimiento parcial en V1 puede ser reconocible pero perder parte de su contexto o margen. El tiempo añadido no se presenta automáticamente como una mejora: se explica qué aporta cada intervalo.

## Abrir y revisar

Doble clic en INICIAR_EDITOR.cmd. Si quedaba una ventana V1 abierta, cerrarla y abrir de nuevo para cargar el código V2. La nueva ventana carga plan_v2.json cuando existe; Abrir proyecto guardado permite elegir V1 o V2.

La pestaña Acontecimientos V2 muestra conservación, importancia obligatoria, confianza y dependencias. Al seleccionar uno se ve la descripción, atribución de voz, referencias y dudas.

Confirmar interpretación registra una confirmación humana; Excluir acontecimiento retira su obligación. Después pulsar Planificar V2 desde acontecimientos para aplicar esos cambios. Un evento aún requerido como dependencia de otro puede bloquear la planificación si se excluye: revisar primero esa dependencia, no inventar el contexto faltante.

Abrir registro de acontecimientos permite editar JSON: intervalos protegidos, fases, dependencias y descripciones. Un catálogo modificado invalida la revisión anterior para edición/exportación hasta volver a planificar. Los catálogos y planes V2 previos quedan en v2/history/.

Guardar ajuste y revisar conserva el revisor de palabras V1 y añade auditoría semántica/ambiente sonoro. Un ajuste que elimina información obligatoria o parte de una secuencia seleccionada se bloquea con los IDs afectados; si la protección está equivocada, corregir primero el catálogo y regenerar. Las rutas de guardado distinguen plan.json de plan_v2.json.

Todos los empalmes requieren escucha y evaluación perceptual. El preview usa la primera pista original; el XML conserva todas las pistas. La confirmación de un evento semántico no equivale a aprobar los empalmes.

## Qué hace realmente el análisis semántico

Este caso de prueba usa un catálogo interpretado por el asistente con la transcripción completa y fotogramas reales seleccionados. No se escuchó directamente el audio durante esta revisión. No se atribuyen con certeza voces mezcladas a ENEERRE, juego o TTS: se registra unknown o ENEERRE probable (eneerre_probable en JSON), con justificación y confianza. Una mención explícita de TTS permite registrar TTS declarado, pero no constituye diarización.

La aplicación no incluye un modelo local pesado ni finge que las características acústicas entienden la historia. El backend predeterminado es un catálogo local revisable. Sin catálogo sustentado, prepara evidencia y pide revisión; no genera una selección narrativa ficticia.

Existe un adaptador Ollama opcional para analizar ventanas con un modelo local instalado. Puede recibir texto e imágenes reales si vision está activado. No recibe el audio ni se presenta como escucha. No se instaló ni ejecutó un modelo Ollama en este equipo durante esta entrega; el adaptador se probó con respuestas simuladas y validación de contrato, no se midió su calidad editorial real. Está desactivado por defecto y no descarga modelos.

Solo admite endpoint HTTP de loopback y rechaza redirecciones, proxies, modelos cloud y endpoints externos. No se habilitaron APIs pagas. Cualquier salida del modelo queda como candidate; debe revisarse antes de participar en la planificación. Las referencias inventadas, afirmaciones visuales sin imágenes, picos acústicos usados como única prueba semántica y dependencias inválidas se rechazan. Eso comprueba trazabilidad, no demuestra que una interpretación sea verdadera.

config/editorial_examples.json aporta ejemplos recuperables: chiste con contexto laboral, atribución de TTS, pérdida de causa/reacción del bebé y pregunta literal sobre un objeto. No es entrenamiento de modelos. config/editorial_v2.json controla el backend opcional y la política de planificación.

## Planificación

Cada evento tiene intervalo original, tipo, descripción, importancia, confianza, dependencias previas, contexto, evidencia citada, atribución vocal, fases y rangos que deben conservarse. Los acontecimientos esenciales y sus dependencias se incluyen aun si exceden el objetivo temporal. Las fases de humor y terror se protegen como unidades coherentes.

Los eventos opcionales se eligen por utilidad marginal estimada: entretenimiento, personalidad, historia, tensión y novedad; se penalizan repetición anotada, segundos adicionales y nuevos empalmes. La meta es blanda, no una cuota. Es una selección heurística explicable, no un óptimo global ni un predictor calibrado de audiencia.

La auditoría detecta acontecimientos obligatorios ausentes, fases incompletas y contextos eliminados. Cubre solo el catálogo conocido: no puede garantizar que el análisis haya encontrado todos los chistes o amenazas del bruto.

El revisor añade advertencias por frases potencialmente incompletas dentro de segmentos ASR, cambios de piso/habitación y saltos de nivel o distribución espectral. La medición espectral lee solo un segundo de cada lado del WAV existente. Los empalmes idénticos a V1 reutilizan su preview; los modificados se codifican una sola vez y se conservan en caché por IN/OUT.

## CLI y nuevas grabaciones

Primero analizar la fuente mediante el flujo V1 existente, una sola vez. Desde la carpeta del editor:

```powershell
# Crear índice de evidencia y catálogo vacío revisable para un proyecto nuevo.
.\.venv\Scripts\python.exe -m eneerre.v2 prepare '.\projects\ID'

# Revisar imágenes de una ventana concreta, sin retranscribir ni rehacer el análisis global.
.\.venv\Scripts\python.exe -m eneerre.v2 sample-window '.\projects\ID' --start 60 --end 75 --step 1

# Opcional: proponer candidatos con Ollama local ya instalado/configurado.
.\.venv\Scripts\python.exe -m eneerre.v2 analyze-window '.\projects\ID' --start 60 --end 75

# Planificar a partir del catálogo revisado y exportar con el exportador V1.
.\.venv\Scripts\python.exe -m eneerre.v2 plan '.\projects\ID' --target 15

# Todas las pruebas (V1 + V2).
.\.venv\Scripts\python.exe -m pytest -q --basetemp='.\tests\tmp_v2'
```

sample-window admite como máximo 48 imágenes por solicitud y verifica que el seek corresponda al timestamp solicitado. El índice conserva su vínculo con la fuente y las huellas de caché. analyze-window requiere enabled=true y model explícito en config/editorial_v2.json; vision=true solo para un modelo capaz de interpretar imágenes. Para ventanas textuales no se atribuyen observaciones visuales al modelo. El resultado candidates_INICIO_FIN.json no reemplaza events.json: revisar e incorporar los eventos, resolver sus IDs/dependencias y confirmar su estado.

El comando plan crea respaldo de V2 previa, usa el bloqueo de proyecto y jamás escribe sobre el plan/XML V1. No retranscribe, no recalcula el proxy ni el análisis visual completo. Los campos extra del plan V2 se ignoran por el exportador compatible existente, que mantiene las mismas reglas de sincronización.

## Verificación y límites

Las 26 pruebas V1 permanecen sin cambios. Los tests nuevos cubren dependencias recursivas/cíclicas, acontecimientos faltantes, preparación/remate, terror sin voz, evidencia inválida, incertidumbre, bloqueo de llamadas externas, candidatos locales no autoaprobados, reutilización de previews, nuevas previews con video/audio, separación de guardados en GUI y el caso real del bebé.

No hay una escucha humana aprobada de los 13 empalmes, una importación real de V2 ni una medición de rendimiento/precisión de un modelo semántico local. Estos límites se mantienen visibles en el plan y en el informe. El análisis asistido de esta grabación no prueba selección autónoma equivalente en juegos nuevos.

Fuentes del adaptador opcional: https://docs.ollama.com/api/chat, https://docs.ollama.com/capabilities/structured-outputs y https://docs.ollama.com/capabilities/vision.
