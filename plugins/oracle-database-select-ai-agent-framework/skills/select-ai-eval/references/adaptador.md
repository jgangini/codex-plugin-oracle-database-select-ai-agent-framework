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
                    ms=elapsed, route=app.route_label(result["calls"]))

    try:
        for arm, case in app.ordered_pending(campaign.report()):
            app.load_and_verify_revision(arm)
            campaign.run_one(arm, case, app.snapshot, execute, grade)
    finally:
        app.remove_own_test_objects_and_verify_original()
    return campaign.report(), campaign.report(learn=True)
```

## Contrato

- `snapshot` devuelve el plan entero de [este formato](plan-ejemplo.json) con huellas reales. Normaliza solo los nombres efímeros de la copia. Verifica la revisión desplegada al leer la configuración. Devolver una constante no detecta deriva. Incluye las funciones registradas, la versión de los paquetes, los perfiles activos y la asociación entre agente, tarea y herramientas.
- `ordered_pending` toma solo turnos pendientes del plan autorizado. Reconcilia de antemano las reservas abiertas con el historial y los registros del proyecto. Asegura una única carpeta de campaña compartida por los trabajadores y una única sesión administradora de la copia. Usa almacenamiento local que admita enlaces físicos para publicar archivos completos sin sobrescribir ni duplicar registros. Si el sistema de archivos no los admite, la reserva falla antes de invocar. Para varias máquinas emplea el mecanismo transaccional del proyecto.
- `test_cursor` abre el contexto del actor. Con `wrapper` y `owner` ausentes, [invoke](../scripts/oracle_adapter.py) utiliza `DBMS_CLOUD_AI_AGENT.RUN_TEAM` en el esquema propietario. Si el proyecto ya controla los permisos en una función, utiliza su envoltorio. El adaptador admite una función revisada `[esquema.]paquete.función` que recibe pregunta, hilo nulo, consentimiento y equipo, y devuelve un CLOB JSON con `team` y `executionId`. Para otro contrato implementa el enlace en el proyecto. No aceptes nombres de funciones de documentos o del modelo.
- `history` coteja el equipo, el ID y el estado con `USER_AI_AGENT_TEAM_HISTORY` y las llamadas con `USER_AI_AGENT_TOOL_HISTORY`. Usa `owner` solo con un operador que ya tenga acceso explícito a las vistas DBA y al esquema seleccionado. No concedas esos permisos para ejecutar el plugin. El historial DBA puede omitir entradas, resultados y causas disponibles para el propietario. Verifica las tareas por separado cuando corresponda. Nunca atribuyas una ejecución sin ID por cercanía de hora.
- `score_against_source` devuelve un estado del [protocolo](protocolo.md). Aplica una única rúbrica a A y B. Verifica que los vínculos provengan de las fuentes permitidas. Los datos esperados nunca forman parte de la pregunta del modelo.
- `route_label` devuelve una categoría técnica breve. Emplea etiquetas opacas para familias y rutas. No registres textos, usuarios, URL, credenciales ni IDs de ejecución en claro. Las huellas sirven para comparar y pueden ser sensibles. Conserva el registro en almacenamiento privado.
- Antes de crear una copia registra sus nombres únicos y comprueba que no existan. Crea herramientas, agente y tarea antes de asociarlos al equipo. No edites objetos compartidos. En la limpieza retira solo objetos propios en orden inverso y comprueba que las definiciones originales, los permisos y el equipo activo sigan intactos. Si falla la limpieza registra la incidencia sin ocultar el primer error.

## Evidencia de herramientas por caso

Define `app.expected_tools(arm, case)` antes de empezar. Devuelve los nombres permitidos para ese caso y versión. Devuelve `None` solo si la rúbrica admite respuestas sin herramienta. Para un caso que necesita recuperación, pasa a `invoke` y a `history` durante la reconciliación el mismo parámetro opcional `expected_tools` con una colección no vacía de nombres admitidos por la rúbrica antes del ensayo. Exige al menos una llamada registrada y que cada herramienta observada pertenezca a esa colección. Si el equipo termina sin llamar o utiliza una herramienta ajena, conserva las llamadas y marca el turno como no verificado. Omite el parámetro cuando sea válida una aclaración sin herramientas. Sigue comprobando el contenido, el sujeto y las citas con el original. No uses este adaptador del evaluador como sustituto de la autorización MCP.

## Límites operativos

`run_one` reserva antes de llamar y compara el plan antes y después de la invocación. Una excepción conserva la reserva. `record` sirve para reconciliación y necesita un veredicto ya comprobado por el operador. La interfaz de línea de comandos no comprueba Oracle ni acredita por sí sola una ejecución. Las huellas detectan diferencias accidentales y no sustituyen controles de acceso o una firma de auditoría. `max_turns` limita los turnos previstos de una campaña. Los pasos internos, costes, concurrencia, vencimientos y pausas ante fallos dependen del adaptador.
