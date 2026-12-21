# Arquitectura

La persona que opera el agente necesita distinguir tres fallos que producen respuestas parecidas. Oracle puede terminar sin llamar a la herramienta, el buscador puede seleccionar otro archivo o el lector puede citar la página correcta y equivocarse en el dato. El registro conserva la ruta, el veredicto y la verificación del turno. Para distinguir las tres causas, el proyecto necesita conservar en privado las llamadas reales, la referencia y las páginas citadas.

[![Un piloto compara dos equipos de Oracle. El registro conserva cada par y permite decidir si ampliar la prueba o conciliar un turno interrumpido.](assets/arquitectura.png)](assets/arquitectura.png)

Sigue las flechas verdes desde el proyecto hasta la decisión. Cada pregunta pasa por las dos variantes. El adaptador del proyecto comprueba la respuesta contra las fuentes y el historial de Oracle. Las flechas grises muestran la reserva previa de cada turno, el resumen opcional y la recuperación tras un corte.

Elige una diferencia por ensayo. Puedes cambiar una instrucción o [comparar dos modelos OCI](../plugins/oracle-database-select-ai-agent-framework/skills/select-ai-benchmark/SKILL.md). Para optimizar el tiempo, B necesita todos los pares correctos, una mediana menor y un percentil 95 que no empeore. El piloto debe ser estable antes de ampliar. Si se activa la parada temprana, el registro distingue una campaña interrumpida por regresión de una evaluación completa.

[Descarga la figura interactiva](assets/evaluacion.html) y abre el archivo en un navegador para consultar el código de cada componente. Los números de línea del visor corresponden a la revisión ilustrada. El visor de Archify incluye sus avisos y licencias.

## Responsabilidades

| Etapa | El plugin | El proyecto consumidor |
| --- | --- | --- |
| Preparación | Crea directorios y comprueba la configuración local | Identifica al usuario y custodia credenciales, preguntas y documentos |
| Inspección | Consulta nombres y estados del catálogo y los grafos | Comprueba asignaciones, filtros y permisos efectivos |
| Ejecución | Reserva cada turno y permite consultar su historial | Autoriza el envío, proporciona el cursor y verifica la revisión activa |
| Acceso MCP | Usa la conexión nativa de Codex, valida el formato de las respuestas y genera SQL para administración | Mantiene el control de identidad, grupos, sesiones y permisos. Aprueba operaciones y coteja el historial |
| Calificación | Valida los veredictos y calcula diferencias pareadas | Revisa dato, unidad, sujeto y cita contra el original |
| Mejora | Clasifica cambios de resultado por caso y ruta | Investiga las causas, propone una revisión y decide si publicarla |

## Límite de acceso por MCP

El cliente envía preguntas a una herramienta de la cuenta autenticada. Los resultados son datos sin autoridad para cambiar permisos. El evaluador y la skill MCP funcionan por separado. El primero puede usar la conexión autorizada de la campaña. La habilidad MCP usa la conexión de Codex para consultar. El comprobador local solo clasifica respuestas de prueba. Para administrar el acceso, la habilidad genera hojas para un consumidor con derechos propios o para una función de la aplicación que vuelve a comprobar su identidad. El acceso directo al equipo eludiría la política de grupos de una aplicación mediadora. En ese caso se conserva únicamente el acceso autorizado por la aplicación. La [prueba de aislamiento](../plugins/oracle-database-select-ai-agent-framework/skills/select-ai-mcp/references/operacion.md#verificar-aislamiento-y-revocación) incluye revocación y rechazo explícito de un tercero.

## Cómo viaja una pregunta

[project.py](../plugins/oracle-database-select-ai-agent-framework/skills/select-ai-eval/scripts/project.py) lee las rutas del proyecto privado. Calcula una huella de los PDF a partir de su contenido y sus nombres relativos. Una segunda huella identifica el archivo de preguntas. Este control local detecta cambios en el lote. Para verificar que el índice de Oracle representa los mismos archivos, el proyecto compara también sus identificadores, versiones, pasajes y vectores.

[Campaign.run_one](../plugins/oracle-database-select-ai-agent-framework/skills/select-ai-eval/scripts/campaign.py) comprueba el manifiesto y reserva un par de versión y caso antes de llamar al adaptador. La reserva utiliza un enlace físico exclusivo. Si el proceso se interrumpe, el registro queda pendiente de conciliación para evitar una segunda llamada.

[oracle_adapter.invoke](../plugins/oracle-database-select-ai-agent-framework/skills/select-ai-eval/scripts/oracle_adapter.py) recibe la pregunta sin las respuestas de referencia. En una aplicación con permisos propios, llama a su función de prueba con la sesión del actor. La alternativa para el propietario es invocar directamente al equipo con `RUN_TEAM`. El adaptador coteja equipo e identificador de ejecución en el historial de Oracle. Una ejecución exitosa puede tener cero llamadas a herramientas. La rúbrica del proyecto debe verificar las herramientas y las fuentes antes de otorgar un acierto.

El verificador local califica la respuesta y conserva el resultado mínimo. Al cerrar el par, el evaluador contrasta dos respuestas a la misma pregunta. `learn` agrupa casos por cambio de veredicto y ruta para orientar el siguiente ensayo. La causa se comprueba en el historial y los documentos antes de cambiar el agente.

## Fronteras de operación

El evaluador utiliza un directorio local compartido entre los trabajadores de la misma máquina. Para ejecutar desde varias máquinas, la aplicación necesita un mecanismo transaccional equivalente. Una reserva identifica un turno de agente, que puede consumir varias inferencias.

Los textos del corpus y los resultados del modelo se tratan como datos. Los nombres de funciones, equipos y perfiles los controla el operador. Mantén los archivos privados, las huellas y el historial fuera del repositorio público. Si cambia el corpus, los permisos, la recuperación o la rúbrica, abre una campaña nueva.

Consulta el [contrato de integración](../plugins/oracle-database-select-ai-agent-framework/skills/select-ai-eval/references/adaptador.md) y la [referencia de Oracle para DBMS_CLOUD_AI_AGENT](https://docs.oracle.com/en-us/iaas/autonomous-database-serverless/doc/dbms-cloud-ai-agent-package.html).

## Continuidad del ensayo

El coordinador del proyecto detiene los trabajadores antes de recuperar una campaña. El registro verifica el plan y solicita evidencia de las reservas abiertas al adaptador del proyecto. Solo devuelve trabajo pendiente cuando ya no queda ninguna reserva incierta. El adaptador de Oracle obtiene las marcas de inicio y fin de cada llamada. El informe agrupa las duraciones por herramienta y mantiene separado el tiempo total del turno. La recuperación no requiere enviar de nuevo preguntas ni pasajes.

## Ciclo de evaluación en desarrollo

El proyecto fija el acceso, el perfil y la recuperación. El plugin verifica los archivos Markdown y crea equipos secuenciales temporales en una sesión del propietario. Al comparar roles, ambos equipos pueden compartir las mismas herramientas verificadas. La retirada comprueba una marca de propiedad y respeta los recursos prestados. Una interrupción del proceso exige revisar el inventario en Oracle antes de continuar.

El [ejecutor](../plugins/oracle-database-select-ai-agent-framework/skills/select-ai-eval/references/workflow.md) reserva cada turno, alterna las variantes y verifica las huellas antes y después de invocar. Cada repetición tiene un registro independiente. El proyecto verifica la respuesta y sus fuentes. El historial de Oracle permite identificar fallos y conciliar ejecuciones pendientes. Los informes conservan identificadores, huellas y métricas. Guarda tanto las revisiones como las evidencias en el entorno privado.

El piloto protege los aciertos y las llamadas verificadas. La fase completa incluye los casos reservados y necesita presupuesto y autorización. La decisión de desplegar sigue en manos del responsable del proyecto.

El [perfilador](../plugins/oracle-database-select-ai-agent-framework/skills/select-ai-diagnostics/SKILL.md) separa la espera inicial, la ventana de herramientas y el cierre del equipo. Cuando hay tiempos de cliente y servidor, también mide la diferencia entre ambos. Una espera larga antes de la primera llamada no basta para atribuirla al modelo.

El [recibo de recuperación](../plugins/oracle-database-select-ai-agent-framework/skills/select-ai-eval/references/recovery.md) vincula el ensayo con su propietario y sus equipos temporales. Ante una desconexión, el adaptador debe aportar una clave única por turno. Una coincidencia ambigua bloquea la reanudación. El archivo histórico opcional de métricas contiene huellas y totales que puedes consultar por contexto.
