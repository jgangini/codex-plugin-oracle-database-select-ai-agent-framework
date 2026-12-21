# Cómo probar un cambio de instrucciones

Formula una hipótesis y decide con el responsable del proyecto qué errores bloquean el cambio. Deja una sola diferencia intencional entre A y B. Usa el [protocolo](protocolo.md) para preparar un plan completo y el [adaptador](adaptador.md) para verificar las llamadas. El proyecto conserva los originales, permisos, costes y rúbrica.

## Antes de llamar a Oracle

1. Guarda las [revisiones en Markdown](../../select-ai-prompts/SKILL.md) en carpetas privadas. Conserva sus huellas fuera de esas carpetas. Cada versión identifica rol, tarea y herramientas. El contexto identifica casos, corpus, acceso, perfiles, recuperación, asignaciones y evaluador.
2. Reproduce resultados previos con `learning.from_replay(payload)`. Selecciona fallos de prueba y controles. Mantén las preguntas reservadas para la comparación completa. Si el corpus, el acceso o las preguntas cambian, establece otra referencia.
3. Crea [dos equipos temporales](../../select-ai-sandbox/SKILL.md) con sesiones autorizadas. Si cambias solo el rol, comparte las herramientas verificadas. Comprueba también la identidad que invoca, los permisos efectivos y la configuración de búsqueda. Para cada turno abre una conversación independiente.

## Conectar el proyecto

Añade la carpeta `select-ai-eval/scripts` a la ruta de importación de Python. Este ejemplo se ejecuta dentro del adaptador del proyecto. Obtén las variables de su configuración privada y conserva el mismo directorio al reanudar.

```python
from learning import targets
from workflow import run

ids = targets(previous, plan, controls=controls)
report = run(
    folder, plan=plan, pilot_ids=ids, repetitions=repetitions,
    budget=limits, stage=stage, authorized=approved, hypothesis=hypothesis,
    snapshot=current_plan, execute=invoke_and_grade, reconcile=recover,
)
print(report["pilot"]["checks"])
```

- `current_plan()` reconstruye las huellas desde las fuentes efectivas y comprueba los equipos. Devolver una constante impediría detectar cambios en Oracle.
- `invoke_and_grade(index, arm, case_id)` envía un solo turno y devuelve el veredicto de [Campaign](../scripts/campaign.py), con duración, ruta, huella de ejecución y `tool_calls` del historial verificado. Usa [diagnósticos](../../select-ai-diagnostics/SKILL.md) para clasificar los fallos y la rúbrica para comprobar datos y citas.
- `recover(index, arm, case_id)` busca evidencia única del mismo turno, sin inferencia. Devuelve el veredicto comprobado o `None`. Una reserva sin resolver bloquea el reenvío. Conserva el registro completo y detén al ejecutor anterior antes de reanudar.
- `limits["turns"]` cubre dos variantes por caso y repetición, más dos turnos por cada caso del plan si autorizas la fase completa. Las claves opcionales `calls` y `micros` reciben listas de dos enteros positivos, total disponible y máximo por turno. El cálculo presupone el máximo en todos los turnos. El adaptador debe imponer esos topes dentro de Oracle y registrar el gasto real.
- `approved` exige autorización explícita. Usa `stage="pilot"` para limitar la ejecución al piloto. Para ampliar, conserva el presupuesto original y vuelve a llamar con `stage="full"` y autorización suficiente.

## Interpretar la decisión

El piloto alterna el orden A/B durante al menos dos repeticiones. Para ampliar, B debe ganar aciertos sin perder ninguno, conservar las llamadas verificadas y acreditar llamadas en los casos positivos. Se bloquea ante errores, respuestas incorrectas o sin respaldo y variación de veredicto, verificación, ruta o secuencia de herramientas de B. Una aclaración se distingue de un error. Examina las pérdidas incluso si un error excluyó el par del cálculo de precisión.

El registro `study.json` fija parámetros y huellas. Cada repetición tiene su propio directorio. `lesson.json` conserva la decisión del piloto bajo `pilot`. El ensayo completo usa ejecuciones nuevas e incluye los casos reservados. Revisa `full/lesson.json` por separado. Una sola pasada completa no mide estabilidad. En ese caso, tanto `stable` como `advance` quedan en falso. Usa la lección para elegir los siguientes casos de prueba y confirma el retiro de los objetos temporales. El responsable decide si aplica el cambio al equipo activo.

## Reducir la espera y conservar las evidencias

El criterio anterior corresponde a `objective="accuracy"`. Para un piloto de latencia, elige `objective="latency"` y exige una mediana menor y un percentil 95 igual o menor. Se necesitan todos los pares correctos con duración, verificación y llamadas para cada caso positivo, además de estabilidad de B. Al [comparar dos modelos OCI](../../select-ai-benchmark/SKILL.md) conserva una sola revisión de instrucciones.

Con `stop_on_regression=True` se evalúa cada par de la fase completa. Si B pierde un acierto o una llamada requerida, falla, queda sin verificar o responde mal o sin respaldo, se detienen los envíos. Cuando faltan pares el resultado incluye `stopped` y `remaining_pairs`. La decisión se conserva en `full/stopped.json`. Si ya se procesó el último par, revisa las pérdidas en el resultado completo. Reanudar la campaña conserva la política inicial.

Para sobrevivir a una desconexión usa el [recibo de recuperación](recovery.md). Con `archive` puedes elegir una carpeta privada para guardar huellas, comprobaciones y totales de cada fase sin preguntas ni respuestas. Una decisión de piloto habilita únicamente la siguiente fase. La campaña nunca despliega una versión.
