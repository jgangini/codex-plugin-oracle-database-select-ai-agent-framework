---
name: select-ai-learning
description: Conserva aciertos en riesgo y selecciona casos para el siguiente piloto. Usa esta habilidad para convertir los resultados verificados en pruebas de regresión.
---

# Aprendizaje de Select AI

Desde la carpeta de scripts del [evaluador](../select-ai-eval/SKILL.md) ejecuta `python -B learning.py observaciones.json leccion.json` sobre veredictos con plan completo. [learning.py](../select-ai-eval/scripts/learning.py) reproduce el registro antes de escribir un archivo nuevo y conserva huellas, tipos, particiones, identificadores y métricas. No guarda el contenido de las respuestas.

Distingue los aciertos que se perdieron por error (`at_risk`), las pérdidas totales (`losses`) y las regresiones sobre pares puntuables del informe original. El primero es un subconjunto del segundo. Para una nueva campaña usa `targets(lesson, plan, controls=...)` sobre el mismo corpus, preguntas y acceso. Revisa los casos ambiguos con el propietario de la rúbrica. Una lección no aprueba una publicación ni concede permiso para invocar.

Conserva localmente la hipótesis, una revisión de instrucciones por variante, la decisión y los límites. Los cambios descartados siguen siendo evidencia. Usa [mejora](../select-ai-improve/SKILL.md) para aislar la causa antes de preparar la siguiente revisión.

Para incluir controles por familia y tipo usa `learning.representative(report, plan, per_group=1)`. Respeta la reserva de casos. Para comparar campañas guarda las decisiones con `archive` y consulta `experience.history(directory, context)`. Sin contexto verás los agregados de todos los proyectos de ese directorio privado. Comprueba si cambió el contexto antes de reutilizar una hipótesis.
