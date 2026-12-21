# Comprobar si una instrucción ayudó

Imagina que el equipo de atención debe contestar qué plazo indica una garantía. Quieres saber si una instrucción nueva recupera el dato sin inventar condiciones cuando el documento guarda silencio. Practica con dos casos ficticios y aprende a reconocer una comparación incompleta.

Necesitas un clon, Python 3.10 o posterior y un sistema de archivos que admita enlaces físicos. Puedes completar el ejercicio sin instalar el plugin. Desde su raíz, en PowerShell, crea una carpeta privada para esta prueba.

```powershell
$skill = (Resolve-Path "plugins/oracle-database-select-ai-agent-framework/skills/select-ai-eval").Path
$work = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $work | Out-Null
python -B "$skill/scripts/project.py" init --root "$work"
```

Verás cero documentos y cero preguntas. El proyecto de ejemplo empieza vacío. En una evaluación real coloca los PDF en `.source/documents` y escribe una línea JSON por caso en `.source/questions/cases.jsonl`. Identifica la procedencia y el permiso de uso en `.source/README.md`.

```jsonl
{"id":1,"q":"¿Qué plazo indica la garantía?"}
{"id":2,"q":"¿Qué cobertura ofrece en otro país?"}
```

## Cómo se registra una respuesta

El plan de ejemplo ya incluye dos identificadores y un presupuesto de cuatro turnos. Usa el caso 1 para practicar el registro de una respuesta respaldada. El veredicto de muestra está preparado de antemano. Estos pasos solo escriben archivos locales.

```powershell
$run = Join-Path $work ".select-ai/ensayo"
$plan = "$skill/references/plan-ejemplo.json"
python -B "$skill/scripts/campaign.py" init $run $plan
python -B "$skill/scripts/campaign.py" reserve $run $plan A 1
python -B "$skill/scripts/campaign.py" record $run "$skill/references/resultado-ejemplo.json"
python -B "$skill/scripts/campaign.py" report $run
```

Busca `totals.A.states.supported` con valor 1 y los tres turnos de `pending`. La pregunta 1 todavía carece de resultado B. Por eso `groups` está vacío. Si se repite la reserva del turno A del caso 1, el registro la rechaza.

## Cómo se lee una comparación completa

Reproduce cuatro observaciones ficticias de un ensayo independiente. `replay` usa una carpeta temporal y deja `$run` intacto. El caso 1 pasa de una aclaración a una respuesta respaldada. En el caso 2 ambas versiones reconocen que falta evidencia.

```powershell
$result = python -B "$skill/scripts/campaign.py" replay "$skill/references/ensayo-ejemplo.json" | ConvertFrom-Json
$result.report
```

Dentro de `report.groups`, en el grupo `catalog`, verás el caso 1 en `wins`. En `learning.transitions`, `replicate` propone verificar si la mejora se repite y `protect` identifica el control negativo que conviene conservar. Cada cambio necesita una explicación que se pueda comprobar en las fuentes.

Para practicar con un fallo de servicio, cambia el resultado B del control negativo en una copia temporal del ejemplo.

```powershell
$example = Get-Content "$skill/references/ensayo-ejemplo.json" -Raw | ConvertFrom-Json
$turn = $example.observations | Where-Object { $_.arm -eq 'B' -and $_.case -eq 2 }
$turn.state = 'error'
$turn.verified = $false
$turn.execution_hash = $null
$copy = Join-Path $work "incompleto.json"
$example | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $copy -Encoding utf8
$partial = python -B "$skill/scripts/campaign.py" replay $copy | ConvertFrom-Json
$partial.report.groups | Select-Object family, kind, split, paired, scored, comparable_successes, at_risk, losses
```

En el grupo negativo verás el caso 2 en `at_risk` y ninguna pérdida confirmada en `losses`. Hay un par registrado y cero pares puntuables. Cuando `scored` es cero, deja el porcentaje sin calcular. Revisa el historial y la ruta antes de retocar las instrucciones. Si ambos turnos pueden puntuarse y B pasa de acertar a pedir aclaración, el ID queda en `losses`. Para un control negativo el acierto esperado es `abstained`.

## Cómo retomar una comparación

Si la conexión cae después de reservar un turno, detén los trabajadores y conserva la carpeta del ensayo. Consulta `report`. En `reconcile_without_retry` verás los turnos que pudieron llegar al proveedor. En `pending` verás los que aún no empezaron. Si creaste equipos temporales y guardaste un recibo, sigue la [recuperación del piloto](../plugins/oracle-database-select-ai-agent-framework/skills/select-ai-eval/references/recovery.md). Para un adaptador propio, integra el [ejemplo de conciliación](../plugins/oracle-database-select-ai-agent-framework/skills/select-ai-eval/references/adaptador.md#recuperar-un-turno-interrumpido) y reabre la misma campaña. Si falta una respuesta, una llamada verificada sigue siendo útil para el diagnóstico, pero no acredita un acierto.

Para saber dónde se concentra la espera, guarda `tool_calls` y revisa `totals` por variante. Si una herramienta registra diez llamadas y solo ocho duraciones, la mediana y el percentil 95 se calculan con esas ocho. Revisa también cuántas preguntas se resolvieron. Una respuesta rápida sin evidencia podría indicar que el agente omitió la búsqueda.

## Elegir la próxima prueba

En la misma consola, genera una lección con las observaciones de muestra.

```powershell
$lesson = Join-Path $work "leccion.json"
python -B "$skill/scripts/learning.py" "$skill/references/ensayo-ejemplo.json" "$lesson"
(Get-Content $lesson -Raw | ConvertFrom-Json).checks
```

El caso 1 aparece en `gains`. El ejemplo carece del detalle de las llamadas. Por eso `invocations` es falso y el programa impide ampliar la prueba. Para evaluar estabilidad también necesitas al menos dos repeticiones con ejecuciones independientes. Si repites el ejercicio, elige un nuevo nombre de salida para conservar el registro anterior.

## Comparar tiempos sin conectarse a OCI

Este ejercicio inventa dos modelos y sus tiempos para comprobar el cálculo. Usa la misma carpeta `$skill` del primer paso. El ejemplo lee la muestra incluida, simula una llamada verificada en el caso positivo y cambia los tiempos en memoria. Nunca modifiques los registros de una campaña real.

```powershell
Push-Location "$skill/scripts"
@'
from benchmark import compare, model_plan
from campaign import fingerprint, read

sample = read("../references/ensayo-ejemplo.json")
plan = sample["plan"]
base = dict(context=plan["context"], cases=plan["cases"],
            max_turns=plan["max_turns"], revision=plan["versions"]["A"])
models = {"A": "modelo-original", "B": "modelo-alternativo"}
profiles = {arm: dict(model=name, settings=fingerprint("mismos ajustes"))
            for arm, name in models.items()}
study = model_plan(base, profiles)
rows = sample["observations"]
for row in rows:
    if row["case"] == 1:
        row.update(state="supported", tool_calls=[dict(name="READ", ms=5)])
    if row["arm"] == "B":
        row["ms"] = 15
result = compare(study, models, [rows], objective="latency")
print(result["paired"], result["comparison"]["checks"]["stable"])
'@ | python -B -
Pop-Location
```

Deberías ver dos pares, una mediana de 20 ms para A y de 15 ms para B y `False` en estabilidad. B fue más rápida en el ejemplo, pero una sola ronda no permite saber si mantendrá esa ventaja. Para probar perfiles reales usa [la comparación de modelos OCI](../plugins/oracle-database-select-ai-agent-framework/skills/select-ai-benchmark/SKILL.md). Elige ambos perfiles desde la configuración autorizada y conserva la búsqueda y las instrucciones.

## Pasar de la muestra a Oracle

Pide a Codex que use `$select-ai-bootstrap` en tu proyecto y sigue la [guía de conexión](../plugins/oracle-database-select-ai-agent-framework/skills/select-ai-bootstrap/references/conexion.md). Desde la misma sesión de PowerShell, abre el directorio del proyecto preparado. El valor de `$skill` conserva la ruta absoluta al evaluador. Coteja los recuentos y las huellas con el corpus de desarrollo.

```powershell
python -B "$skill/scripts/project.py" doctor --root (Get-Location).Path
```

Con `$select-ai-inspect` revisa la asignación de herramientas. Con `$select-ai-graph` comprueba qué páginas puede leer el usuario. Antes de usar `$select-ai-eval`, integra el [adaptador](../plugins/oracle-database-select-ai-agent-framework/skills/select-ai-eval/references/adaptador.md) con el actor de prueba, una copia aislada del equipo, un presupuesto y una referencia real por caso. Sustituye todas las huellas de ejemplo. Los datos esperados se quedan en el verificador.

Por último, pide a `$select-ai-improve` que revise una pérdida y proponga un cambio de instrucciones junto con una prueba que lo pueda refutar. Conserva la versión anterior mientras compruebas la nueva.

Para repetir los fallos en Oracle conecta el adaptador al [piloto con presupuesto](../plugins/oracle-database-select-ai-agent-framework/skills/select-ai-eval/references/workflow.md).

## Consultar documentos en Codex

Este ejercicio independiente requiere que Codex tenga una conexión autorizada de AI Document Analyzer con la herramienta `document_team.ASK_TEAM`. La instalación del plugin por sí sola no crea esa conexión.

1. En el chat pide **«Usa $select-ai-mcp para listar los equipos disponibles en document_team»**. Si Oracle rechaza la credencial, revisa el [diagnóstico de conexión](../plugins/oracle-database-select-ai-agent-framework/skills/select-ai-mcp/references/operacion.md#cómo-interpretar-un-fallo) antes de continuar.
2. Si hay varios equipos, elige uno de la lista. En el mismo chat pregunta por un documento al que tengas acceso. Por ejemplo, **«¿Qué plazo de garantía figura en el contrato de prueba? Cita el archivo y la página»**.
3. Abre la página citada y comprueba el plazo. Si recibes un agregado SQL, una petición de consentimiento o una respuesta sin página, la cláusula sigue sin comprobarse. Para acreditar una ejecución concreta, coteja también su identificador con el historial autorizado del equipo.
