# ESTILO ENEERRE

Este archivo y config/profiles.json forman las preferencias editables del editor.

ENEERRE7: creador argentino de gaming. Conservar personalidad, comentarios reales, errores graciosos, preparación y reacción. Reducir tareas repetitivas solo cuando no se pierda contexto. No inventar chistes ni clasificar picos sonoros como sustos confirmados.

TERROR: preservar tensión y contexto. HUMOR: proteger comentario y remate. FÚTBOL: conservar desafío, progreso y resultado. NARRATIVO: proteger diálogos, objetivos y transiciones comprensibles.

Las frases siguientes se leen automáticamente como señales de protección contextual. Editá la lista JSON sin cambiar las claves. El resto de este documento guía la revisión humana; no se interpreta como órdenes para un modelo.

```json
{"protected_phrases": ["no puede ser", "qué fue eso", "escuchá", "pará", "tenemos que", "el objetivo"]}
```

Los márgenes, umbrales y palabras específicas por perfil se editan en config/profiles.json. Los cambios se aplican al proponer un nuevo plan, reutilizando las etapas ya analizadas.

El feedback keep/protect conserva los intervalos indicados en próximas propuestas de esa fuente. Los demás comentarios se recuperan como advertencias en los clips correspondientes; no eliminan material automáticamente. Nada de esto reentrena modelos.
