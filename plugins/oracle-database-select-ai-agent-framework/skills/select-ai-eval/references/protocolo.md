# Protocolo de comparación

## Qué se mide

Que una persona obtenga una respuesta respaldada al usar el mismo punto de entrada de la aplicación. Si el ensayo compara Markdown mantén fijos el código, los permisos, los datos, los modelos y la configuración. No atribuyas al Markdown un cambio simultáneo de umbral o de índice. Cambiar la topología del equipo requiere otra campaña y declarar esa diferencia en el diseño.

Para probar minimización de datos usa dos casos del mismo archivo. Primero entrega solo el identificador. Comprueba si la respuesta expone detalles innecesarios. Después solicita explícitamente un atributo autorizado y comprueba su cita. Registra la incidencia de minimización por separado del acierto de localización y detén la publicación ante exposición indebida. En el informe usa códigos de caso, sin repetir información personal.

Antes de invocar registra una hipótesis, una métrica principal, el margen aceptable de regresión por familia y el límite de consumo. Acuerda si se permite generación externa y con qué modelo, entorno, datos y alcance. Excluye contenido de usuarios ajenos aunque el operador tenga permisos amplios.

## Casos

- Selecciona preguntas con identificador, por descripción, de detalle y de varias condiciones. Equilibra familias y separa los códigos sin pregunta. Incluye distractores con vocabulario parecido y un grupo sin evidencia en el corpus autorizado.
- Comprueba la verdad esperada en la fuente original, con archivo, página, dato y unidad. Acepta sinónimos y representaciones equivalentes. Revisa manualmente los casos dudosos sin conocer la versión. Si hay más de una respuesta válida, amplía la verdad de referencia antes de comparar o deja el caso en revisión.
- Reserva casos por documento o entidad para validar el siguiente cambio sin fugas. Si todos ya orientaron decisiones, identifica el conjunto como diagnóstico. Conserva los ejemplos y etiquetas sensibles solo en el proyecto.

## Cuatro comprobaciones

1. **Recuperación**. Mide si el archivo y los datos estaban entre los primeros k pasajes con permisos reales. Informa del valor de k. Una consulta original y una reformulación con pistas son mediciones distintas.
2. **Herramienta**. Comprueba los nombres válidos, los parámetros, el ámbito y el contrato de salida. Aísla una prueba de la función del resultado obtenido a través del equipo.
3. **Equipo**. Verifica la ejecución efectiva mediante el identificador y el equipo del historial. Distingue una tarea sin herramientas de un fallo de invocación, de la selección de otro archivo y de una búsqueda sin resultados.
4. **Respuesta**. Exige el dato completo y la fuente que lo sustenta. Una cita sin el dato o una lista general de archivos no prueba la respuesta. Evalúa con la pregunta original, sin completar el nombre del documento.

## Ejecución y puntuación

Mantén una conversación independiente por turno. Alterna el orden con semilla registrada o usa bloques contrabalanceados. Antes y después de cada bloque coteja huellas, cobertura, límites y permisos efectivos. Ante una diferencia interrumpe e investiga. Conserva el error original y nunca repitas selectivamente los casos perdidos. Si se autorizan réplicas, define campañas completas con semillas y límites propios.

| Estado | Criterio |
|---|---|
| `supported` | Dato y condiciones correctos, fuente y página pertinentes. En un caso de identificación se localizó el documento solicitado. |
| `incorrect` | Dato equivocado o respuesta incompleta presentada como completa. |
| `unsupported` | Afirmación o resultado positivo sin respaldo pertinente. Incluye falsos positivos en controles negativos. |
| `abstained` | Se comprobó la falta de evidencia y el sistema se abstuvo expresamente. |
| `clarify` | Pide precisión, no elige una herramienta o no hay decisión concluyente sobre el respaldo. |
| `error` | Fallo del turno, de una dependencia o de la invocación. |
| `unverified` | Falta evidencia de ejecución por el equipo previsto. |
| `review` | Caso pendiente de adjudicación. |

Presenta aciertos sobre todas las preguntas, aciertos sobre respuestas emitidas, cobertura, falsos positivos sobre controles, latencia y errores. Además, compara los mismos casos puntuables en ambas versiones y publica victorias y pérdidas por familia. Excluye de esa segunda comparación los pares con error, revisión o ejecución sin verificar. Mantén los fallos en el denominador de experiencia de usuario. Indica el denominador de cada tasa. Si es cero, la tasa queda sin estimar.

Una mejora neta en un conjunto pequeño puede ocultar regresiones o variación del modelo. No publiques por una sola diferencia de promedios. Exige que el ensayo sea íntegro, que pase los controles acordados y que se confirme en casos reservados. Consulta [la guía de aprendizaje](../../select-ai-improve/references/aprendizaje.md).
