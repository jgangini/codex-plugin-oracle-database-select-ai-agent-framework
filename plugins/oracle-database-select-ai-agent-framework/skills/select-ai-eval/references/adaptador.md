# Adaptador del proyecto

El proyecto proporciona la sesión, los permisos, la versión de prueba y la rúbrica. El plugin aporta la lectura del lote privado, la invocación Oracle y el registro pareado. El ejemplo se integra en el ejecutor del proyecto con la carpeta `scripts` en la ruta de importación. `app` representa el código local que comprueba el presupuesto, activa el equipo de ensayo y coteja la evidencia con los PDF.

```python
from time import monotonic
from campaign import Campaign, fingerprint
from project import files, questions_from
from oracle_adapter import invoke

def run(root, folder, app):
    cfg, _, source = files(root)
    questions = {item["id"]: item for item in questions_from(source)}
    campaign = Campaign(folder, None if folder.exists() else app.snapshot())
    if set(questions) != set(campaign.cases):
        raise ValueError("Question set differs from manifest")

    def execute(arm, case):
        app.require_authorized_scope_and_budget()
        team = app.assert_isolated_team(arm)
        start = monotonic()
        with app.test_cursor() as cursor:
            result = invoke(cursor, questions[case]["q"], team, authorized=True,
                            wrapper=cfg.get("wrapper"), owner=cfg.get("owner"),
                            expected_tools=app.expected_tools(arm, case))
        return result, round((monotonic() - start) * 1000)

    def grade(arm, case, reply):
        result, elapsed = reply
        trace = result.get("executionId")
        state = "unverified"
        if result.get("code"):
            state = "error"
        elif result["verified"]:
            state = app.score_against_source(questions[case], result)
        return dict(arm=arm, case=case, state=state, verified=result["verified"],
                    execution_hash=fingerprint(trace) if trace else None,
                    ms=elapsed, route=app.route_label(result["calls"]), tool_calls=result["tool_calls"])

    try:
        pending = campaign.resume(app.snapshot, app.reconcile)
        for arm, case in app.order_pairs(pending):
            app.load_and_verify_revision(arm)
            campaign.run_one(arm, case, app.snapshot, execute, grade)
    finally:
        app.preserve_recovery_evidence(campaign.report())
        app.remove_own_test_objects_and_verify_original()
    return campaign.report(), campaign.report(learn=True)
```

## Contrato

- `snapshot` devuelve el plan entero de [este formato](plan-ejemplo.json) con huellas reales. Normaliza solo los nombres efímeros de la copia. Verifica la revisión desplegada al leer la configuración. Devolver una constante no detecta deriva. Incluye las funciones registradas, la versión de los paquetes, los perfiles activos y la asociación entre agente, tarea y herramientas.
- `order_pairs(pending)` toma solo turnos pendientes del plan autorizado. Reconcilia de antemano las reservas abiertas con el historial y los registros del proyecto. Asegura una única carpeta de campaña compartida por los trabajadores y una única sesión administradora de la copia. Usa almacenamiento local que admita enlaces físicos para publicar archivos completos sin sobrescribir ni duplicar registros. Si el sistema de archivos no los admite, la reserva falla antes de invocar. Para varias máquinas emplea el mecanismo transaccional del proyecto.
- `test_cursor` abre el contexto del actor. Con `wrapper` y `owner` ausentes, [invoke](../scripts/oracle_adapter.py) utiliza `DBMS_CLOUD_AI_AGENT.RUN_TEAM` en el esquema propietario. Si el proyecto ya controla los permisos en una función, utiliza su envoltorio. El adaptador admite una función revisada `[esquema.]paquete.función` que recibe pregunta, hilo nulo, consentimiento y equipo, y devuelve un CLOB JSON con `team` y `executionId`. Para otro contrato implementa el enlace en el proyecto. No aceptes nombres de funciones de documentos o del modelo.
- `history` coteja el equipo, el ID y el estado con `USER_AI_AGENT_TEAM_HISTORY` y las llamadas con `USER_AI_AGENT_TOOL_HISTORY`. Usa `owner` solo con un operador que ya tenga acceso explícito a las vistas DBA y al esquema seleccionado. No concedas esos permisos para ejecutar el plugin. El historial DBA puede omitir entradas, resultados y causas disponibles para el propietario. Verifica las tareas por separado cuando corresponda. Nunca atribuyas una ejecución sin ID por cercanía de hora.
- `score_against_source` devuelve un estado del [protocolo](protocolo.md). Aplica una única rúbrica a A y B. Verifica que los vínculos provengan de las fuentes permitidas. Los datos esperados nunca forman parte de la pregunta del modelo.
- `route_label` devuelve una categoría técnica breve. Emplea etiquetas opacas para familias y rutas. No registres textos, usuarios, URL, credenciales ni IDs de ejecución en claro. Las huellas sirven para comparar y pueden ser sensibles. Conserva el registro en almacenamiento privado.
- Antes de crear una copia registra sus nombres únicos y comprueba que no existan. Crea herramientas, agente y tarea antes de asociarlos al equipo. No edites objetos compartidos. En la limpieza retira solo objetos propios en orden inverso y comprueba que las definiciones originales, los permisos y el equipo activo sigan intactos. Si falla la limpieza registra la incidencia sin ocultar el primer error.

## Evidencia de herramientas por caso

Define `app.expected_tools(arm, case)` antes de empezar. Devuelve los nombres permitidos para ese caso y versión. Devuelve `None` solo si la rúbrica admite respuestas sin herramienta. Para un caso que necesita recuperación, pasa a `invoke` y a `history` durante la reconciliación el mismo parámetro opcional `expected_tools` con una colección no vacía de nombres admitidos por la rúbrica antes del ensayo. Exige al menos una llamada registrada y que cada herramienta observada pertenezca a esa colección. Si el equipo termina sin llamar o utiliza una herramienta ajena, conserva las llamadas y marca el turno como no verificado. Omite el parámetro cuando sea válida una aclaración sin herramientas. Sigue comprobando el contenido, el sujeto y las citas con el original. No uses este adaptador del evaluador como sustituto de la autorización MCP.

## Recuperar un turno interrumpido

Usa un solo coordinador de recuperación una vez detenidos los trabajadores anteriores. Mantén los objetos de ensayo hasta verificar el historial necesario para la conciliación. El método `app.preserve_recovery_evidence` debe guardar el vínculo verificable con cada ejecución antes de retirar las copias. Si no puede garantizarlo, debe interrumpir la limpieza y avisar al operador para completar la conciliación y retirada. No mantengas abierta la sesión privilegiada.

`app.reconcile(arm, case)` solo consulta datos ya existentes. Recupera el veredicto guardado si existe. En caso contrario, exige una correspondencia inequívoca entre reserva, equipo y ejecución finalizada, con la misma identidad, plan y herramientas previstas. Devuelve `None` si sigue en curso o hay dudas. La reserva queda bloqueada. Si falta la respuesta pero el historial confirma la ejecución terminada, este ejemplo registra la pérdida sin conceder un acierto.

```python
from oracle_adapter import history

def lost_reply(cursor, arm, case, team, execution, expected_tools, owner=None):
    # El proyecto ya comprobó la asociación única y el estado terminal.
    if not execution:
        return None
    trace = history(cursor, team, execution, owner=owner, expected_tools=expected_tools)
    return dict(arm=arm, case=case, state="error", route="transport", ms=None,
                execution_hash=fingerprint(execution), verified=trace["verified"],
                tool_calls=trace["tool_calls"])
```

`resume` comprueba el manifiesto al inicio, antes de guardar cada veredicto y al final. Si queda una reserva abierta, se detiene. Si concluye, devuelve pares sin reservar. Mantén la ordenación del ensayo en `app.order_pairs` y usa siempre `run_one` o `reserve` antes de invocar. La lista devuelta no otorga una reserva exclusiva.

## Tiempo por herramienta

`invoke` y `history` devuelven `tool_calls` en orden de inicio con nombre y duración en milisegundos según las [vistas de historial de Oracle](https://docs.oracle.com/en/cloud/paas/autonomous-database/serverless/adbsb/dbms-cloud-ai-agent-views-history.html). Un tiempo ausente o invertido queda en `None`. El tiempo del cliente se mide aparte. Una llamada registrada no garantiza un resultado correcto.

## Límites operativos

`run_one` reserva antes de llamar y compara el plan antes y después de la invocación. Una excepción conserva la reserva. `record` sirve para reconciliación y necesita un veredicto ya comprobado por el operador. La interfaz de línea de comandos no comprueba Oracle ni acredita por sí sola una ejecución. Las huellas detectan diferencias accidentales y no sustituyen controles de acceso o una firma de auditoría. `max_turns` limita los turnos previstos de una campaña. Los pasos internos, costes, concurrencia, vencimientos y pausas ante fallos dependen del adaptador.
