---
name: select-ai-improve
description: Analiza los fallos de una campaña Oracle Select AI Agent, prepara un diff Markdown mínimo y conserva el aprendizaje comprobado como regresiones reutilizables.
---

# Del fallo al siguiente ensayo

Revisa el informe de `select-ai-eval` y las evidencias autorizadas. Usa la [guía de aprendizaje](references/aprendizaje.md). Selecciona la primera capa donde se separaron los resultados. Una respuesta sin evidencia puede comenzar en la selección de archivos, antes de cualquier búsqueda.

1. Conserva el resultado original y la pregunta sin pistas. Agrupa por ruta, tipo de pregunta, datos aportados y familia. Separa pérdidas de precisión, omisiones, respuestas parciales, aclaraciones, abstenciones y errores de servicio.
2. Cruza `at_risk` con las transiciones `investigate`. Comprueba primero la ejecución y las llamadas previstas en el historial. Si faltan, conserva la incertidumbre y el caso de protección. Reproduce un fallo con la misma identidad. Si debes facilitar el archivo o reformular, registra una prueba diagnóstica independiente. Reutiliza el presupuesto aprobado solo dentro de su alcance.
3. Propón un cambio reversible en el componente causal y explica qué caso positivo podría romper. Conserva funciones y parámetros confiables. Si el dato deseado jamás llega al modelo, no intentes corregirlo con texto del rol.
4. Convierte el fallo en un caso de regresión y acompáñalo de un control positivo parecido. No incluyas las respuestas esperadas ni prohibiciones específicas del caso dentro del Markdown de producción.
5. Compara versiones pareadas y conserva por separado los casos reservados. Si el conjunto reservado ya orientó un cambio, pásalo al conjunto de desarrollo y prepara uno nuevo. Conserva las revisiones anteriores y revisa la reversión antes de solicitar publicación.
6. Registra en el repositorio del proyecto la hipótesis, alcance, huellas, IDs de casos, evidencia, decisión, límites y próximo experimento. Excluye secretos, respuestas clínicas, preguntas privadas y datos personales. Promueve al plugin solo lecciones generales validadas.

No cambies el equipo activo ni publiques sin autorización. En una publicación aprobada comprueba la huella previa de cada componente, conserva las personalizaciones, aplica el diff mínimo y relee desde Oracle las asignaciones y el estado. Si hay deriva detén la publicación. No utilices la restauración para pisar ediciones concurrentes.
