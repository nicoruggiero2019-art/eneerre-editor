# Arquitectura y contratos V1

El plan de cortes es la representación central. Las etapas de evidencia no dependen del plan: editar clips/exportar no requiere analizar de nuevo.

Inspección → [medio CFR/alineado si hace falta] → audio+VAD+palabras / proxy+cambios+contactos → propuesta → revisión → JSON → XMEML.

Los tiempos de análisis están en segundos desde el cero de video del medio validado. Los cortes se cuantizan a fotogramas con fracciones racionales; OUT es exclusivo. El timeline empieza en cero y se concatena sin huecos. Los canales de audio comparten IN/OUT y start/end con el video. Las pistas múltiples se extraen como WAV independientes alineados, enlazados en XMEML con sourcetrack por canal del WAV.

La inspección recorre todos los PTS de paquetes de video, no decodifica y compara cada muestra visual. Tolera cuantización temporal de hasta 1 ms o 2.5% de un fotograma. Distingue redondeo de avg_frame_rate y cadencia nominal auditada. Comprueba inicio/duración declarada del audio; no puede inferir un desfase de captura que ya exista dentro del contenido. La alineación se prueba con una señal de retraso conocido; no es una medición de sincronía labial del bruto real.

La normalización conserva el desfase acústico usando PTS y resampling/padding. Cuando existe VFR/origen de video distinto de cero, genera H264 CFR. La copia normalizada se inspecciona de nuevo antes de exportar; se bloquean fuentes temporales no validadas.

El motor usa intervalos variables derivados de evidencia, sin cantidad fija de clips. Toda voz reconocida/VAD se protege con contexto. Palabras de perfil y frases del estilo amplían la protección. Picos son candidatos de reacción, nunca sustos confirmados. La continuidad prima ante evidencia insuficiente. Esta política es deliberadamente limitada y puede devolver todo el bruto.

El revisor fusiona los intervalos protegidos de palabras con 150 ms de margen; expande los límites hacia fuera y fusiona clips superpuestos o separados menos de medio segundo. Calcula diferencia visual de bordes y salto de intensidad de cada pista. Las causas/reacciones y continuidad narrativa se señalan para evaluación humana; no hay detector semántico capaz de certificarlas. Los previews son auxiliares de resolución reducida y audio mezclado de la primera pista; el XML preserva todas las pistas. Revisar otras pistas en Premiere cuando existan.

El validador rechaza fuentes ausentes/modificadas, límites negativos/fuera de fuente, duraciones no positivas, clips superpuestos, inversiones cronológicas y huecos de timeline. No implementa cold open deliberado. Exportar reconstruye timeline/duración y valida vínculos XML y congruencia de cortes por pista. No se ejecutó una validación de DTD ni una importación real en Adobe; la validación estructural es un contrato interno y XML bien formado.

La interfaz usa un hilo de trabajo y una cola para no bloquear Tkinter. Guarda respaldos antes de modificaciones. Los medios originales no se abren en escritura. Los planes revisados/asistidos se preservan al ejecutar otro análisis y la nueva propuesta se escribe aparte. Los feedbacks keep/protect se convierten en intervalos protegidos; ejemplos no destructivos se muestran como advertencias.

Límites operativos: solo Windows, Python 3.12; sin CUDA, APIs pagas, render final ni control de Premiere. Peso base int8 local. El tiempo de análisis depende de CPU, disco y complejidad. Las cachés se reanudan por etapa, no dentro de una transcripción. El XML debe acompañarse de los medios realmente referenciados; moverlos exige actualizar/revalidar rutas.
