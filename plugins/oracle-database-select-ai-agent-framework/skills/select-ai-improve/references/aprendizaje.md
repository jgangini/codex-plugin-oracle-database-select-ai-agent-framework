# Cómo convertir una campaña en una mejora verificable

Desde la carpeta de `select-ai-eval` ejecuta `python scripts/campaign.py learn ensayo`. Conserva el JSON en el directorio privado de la campaña. Los grupos indican qué ocurrió en cada par, qué rutas se observaron y qué IDs deben revisarse. No deducen una causa a partir de un porcentaje.

| Grupo | Acción |
|---|---|
| `investigate` | Reconcilia ejecución, tarea, errores de invocación y dependencia. No atribuyas el cambio al contenido de la respuesta. |
| `check_evidence` | Inspecciona qué sujeto, valor, unidad o página contradice o deja sin apoyo la respuesta B. Incluye controles negativos que ahora producen un resultado. |
| `recover` | A funcionaba y B dejó de responder correctamente. Preserva el par como regresión. |
| `replicate` | B corrigió el caso. Comprueba que se reproduce con otra redacción y en un caso reservado independiente. |
| `protect` | Ambas versiones funcionan. Incluye ejemplos vecinos de esta clase al evaluar la siguiente propuesta. |
| `diagnose` | Ambas versiones fallan o piden precisión. Busca la primera decisión que las separa del resultado esperado. |

Revisa también `pending` y `reconcile_without_retry`. La misma campaña puede contener resultados útiles y una medición incompleta. El comando `report` da las pérdidas completas, incluidas las que también requieran revisar evidencia.

## Localización de la causa

| Observación | Primera comprobación | Cambio mínimo que se puede ensayar |
|---|---|---|
| No consta uso de herramientas | Distinguir fallo de tarea, decisión de aclarar y salida que la aplicación no reconoce | Aclarar la elección de herramienta en la tarea, si el historial demuestra duda de ruta |
| Nombre de herramienta vacío o incluye argumentos | Separar el nombre registrado del contenido de la acción. Verificar ambos con el mismo proveedor y perfil | Aislar el contrato de invocación, revisar ejemplos del rol y el formato que espera Oracle |
| Consulta SQL devuelve una lista donde se esperaba una respuesta | Revisar la instrucción que separa lectura documental de consulta estructurada | Cambiar el criterio de elección en la tarea y proteger consultas SQL válidas |
| Documento no seleccionado o selección ambigua | Comparar el conjunto visible con la selección previa a la búsqueda | Revisar los parámetros de selección en la herramienta. Si el dato solo existe dentro del PDF, comprobar si el flujo permite buscarlo antes de seleccionar archivo |
| Archivo correcto, pasaje ausente | Revisar extracción, límites de página, tablas, listas, fragmentación, recuperación semántica y léxica | Hacer una campaña de recuperación separada. Un cambio de instrucciones no implica regenerar vectores |
| Pasaje presente pero dato de otro caso | Examinar si la pregunta transmitida conserva todas las condiciones del sujeto | Pedir al lector evidencia conjunta del dato y sus condiciones en la misma fuente |
| Un código aislado produce una ficha extensa | Revisar por separado la localización y la información solicitada. Comprobar si se divulgaron atributos innecesarios | Contrastar el código solo con una petición expresa de detalle. Proponer que se identifique el archivo y se pregunte qué dato se necesita |
| B evita falsos positivos a costa de omitir respuestas | Medir aciertos sobre todas las preguntas, cobertura y abstenciones a la vez | Añadir un positivo difícil por cada negativo corregido y revisar si la política de abstención es demasiado amplia |

## Registro privado de decisión

Mantén una entrada por revisión con la huella del plan, fecha, hipótesis, componente, cambios propuestos, pares ganados y perdidos, causa verificada, incertidumbre, casos de protección, impacto en coste y latencia, decisión y reversión. Asocia la entrada al diff exacto y al resultado de `learn`. Vincula casos entre campañas solo con el mismo identificador estable y la misma definición de pregunta y criterio. Si cambia la verdad esperada, versiona el caso.

**Ejemplo sintético**. Una pregunta por ubicación resuelve el pasaje en recuperación independiente. El equipo pide precisión sin invocar herramientas. Se añade al conjunto de desarrollo el caso y una variante que sí requiere aclaración. Se propone cambiar únicamente la tarea para distinguir ambas intenciones. Se conserva el umbral y se reserva una familia de archivos diferente para verificar el efecto.

## Cuándo consolidar

Reutiliza el aprendizaje de procedimiento en otras campañas. Mantén las reglas de negocio y los datos en el proyecto. Las instrucciones candidatas deben funcionar sin nombres de documentos reales, cifras de referencia, listas de excepciones o respuestas anticipadas. Las transiciones sirven para proponer pruebas. No reescribas, instales ni publiques la siguiente versión automáticamente. Si la evidencia no alcanza, conserva la versión anterior y registra la pregunta pendiente.
