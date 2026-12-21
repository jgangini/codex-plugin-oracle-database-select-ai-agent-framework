---
name: select-ai-diagnostics
description: Clasifica fallos de herramienta y lectura sin publicar preguntas. Usa esta habilidad para diagnosticar la primera capa fallida del turno en Oracle.
---

# Diagnóstico de Select AI

Lee primero los permisos y la revisión con [inspección](../select-ai-inspect/SKILL.md). Conserva el turno original, incluso si el equipo termina sin una llamada. Verifica el historial con el adaptador antes de comprobar la respuesta contra el documento.

1. En la sesión del propietario del equipo temporal, usa `terminal(cursor, team, matches)` de [diagnostics.py](../select-ai-eval/scripts/diagnostics.py). El proyecto aporta una función que reconoce una clave única en la entrada de la tarea. Exige coincidencia exacta. No uses una subcadena de la pregunta ni el último turno por hora. Si falta evidencia o se repite la clave, deja la reserva pendiente.
2. Llama a `classify(reply, failure=evidence["failure"], expected=allowed)` si existe evidencia, o sin `failure` si la respuesta ya está verificada. Distingue nombre vacío, formato unido, delimitadores de código, herramienta no autorizada, ausencia de llamadas, transporte, lector y búsqueda. El adaptador debe traducir códigos específicos del proyecto a categorías. Una invocación tampoco acredita el dato de la respuesta.
3. Para una interrupción usa `reconcile(result, evidence)` con el veredicto local y el registro terminal de ese mismo turno. Solo completa la huella. Ante una respuesta perdida registra el error de transporte sin otorgar un acierto. Usa la recuperación del [evaluador](../select-ai-eval/SKILL.md) antes de continuar.

El historial puede contener datos privados. Mantén la entrada en memoria. Entrega categoría, identificador de caso y capa afectada. No emitas preguntas, salidas del proveedor, nombres de pacientes ni SQL.

## Medir la demora

Usa `terminal(cursor, team, matches, with_timing=True)` para incluir `timing` si hay un turno terminal único. Si ya conoces la ejecución, `diagnostics.measure(cursor, team, execution, diagnostic=category, client_ms=elapsed, server_ms=server)` admite los tiempos disponibles en el proyecto. Guarda solo registros confirmados, fuera del repositorio.

Ejecuta `python telemetry.py auditoria.json` desde [scripts](../select-ai-eval/scripts/telemetry.py). Admite varios archivos de listas con `execution_hash` o mapas por huella única. Contrasta la mediana y el percentil 95 antes de la primera herramienta, entre el inicio de la primera y el final de la última y desde allí hasta el cierre. La ventana puede incluir esperas entre llamadas. Un nombre nulo identifica un fallo de invocación. Por sí solo no identifica al proveedor responsable. Revisa por separado los errores del lector, del transporte y los relojes incompatibles.
