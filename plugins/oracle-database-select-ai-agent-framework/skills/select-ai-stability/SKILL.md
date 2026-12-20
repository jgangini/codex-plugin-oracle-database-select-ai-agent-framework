---
name: select-ai-stability
description: Mide fallos intermitentes en repeticiones A/B controladas. Usa esta habilidad para comprobar si un fallo del equipo es reproducible.
---

# Estabilidad de Select AI

Elige la primera capa que falla con [diagnósticos](../select-ai-diagnostics/SKILL.md). Define antes de invocar las repeticiones, los casos fallidos, un control positivo comparable y los límites autorizados. Conserva los casos reservados fuera del piloto.

Usa la [campaña](../select-ai-campaign/SKILL.md) con al menos dos repeticiones. Mantén las mismas revisiones, perfil, funciones, nombres de herramienta, corpus, permisos y rúbrica. Abre una conversación independiente en cada turno. El ejecutor alterna el orden A/B por caso y repetición y conserva una reserva por turno. Un reintento de transporte nunca constituye una repetición.

Consulta `pilot.cases` y compara por caso y variante el número de aciertos, errores, invocaciones y el indicador `variable`. Este detecta cambios de veredicto, verificación, ruta o secuencia de herramientas. No mide diferencias semánticas entre dos textos con el mismo veredicto. Contrasta los datos y las citas con la rúbrica del proyecto. Muestra aparte la mediana y el percentil 95 en los informes de cada repetición.

Una sola repetición no prueba estabilidad. Un empate en los fallos previos puede indicar variabilidad. Informa los denominadores y conserva los controles para la siguiente revisión.
