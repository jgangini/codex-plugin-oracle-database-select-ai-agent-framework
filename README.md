<p align="center">
  <img src="docs/assets/portada.png" alt="Búho que revisa un documento sobre una base de datos" width="224">
</p>

<h3 align="center">Oracle Database Select AI Agent Framework</h3>

<p align="center">Compara instrucciones o modelos de Oracle Select AI Agent. Comprueba si el agente conserva los aciertos y las llamadas a herramientas cuando tarda menos en responder.</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/Licencia-MIT-165D63?style=flat-square" alt="Licencia MIT"></a>
  <a href="https://github.com/jgangini/codex-plugin-oracle-database-select-ai-agent-framework/releases/tag/v0.6.0"><img src="https://img.shields.io/badge/Plugin-0.6.0-C74634?style=flat-square" alt="Plugin 0.6.0"></a>
</p>

<p align="center"><strong>Tecnologías</strong></p>

<p align="center">
  <a href="#inicio-rápido"><img src="https://img.shields.io/badge/Codex-CLI-303134?style=flat-square" alt="Codex CLI"></a>
  <a href="docs/testing.md"><img src="https://img.shields.io/badge/Python-3.10%2B-306998?style=flat-square" alt="Python 3.10 o posterior"></a>
  <a href="docs/architecture.md"><img src="https://img.shields.io/badge/Oracle_Database-Select_AI-C74634?style=flat-square" alt="Oracle Database Select AI"></a>
</p>

<p align="center">
  <a href="#inicio-rápido">Inicio rápido</a> ·
  <a href="docs/architecture.md">Arquitectura</a> ·
  <a href="docs/testing.md">Pruebas</a> ·
  <a href="docs/tutorial.md">Tutorial</a>
</p>

## Inicio rápido

Para probar el evaluador local basta el clon, Python 3.10 o posterior y un sistema de archivos con enlaces físicos. Sigue el [ejercicio de dos preguntas](docs/tutorial.md).

Para instalar las trece habilidades necesitas además Git y Codex CLI con soporte para plugins. Elige una sola de estas opciones.

**OCI Local.** Si ya tienes este catálogo, comprueba si incluye el plugin con `codex plugin list --marketplace oci-local --available --json`. Si está disponible y aún no lo instalaste, ejecuta en PowerShell `codex plugin add oracle-database-select-ai-agent-framework@oci-local --json`. Verifica que figure instalado y habilitado con `codex plugin list --marketplace oci-local --json`.

**Instalación independiente.** Si no usas OCI Local, abre la raíz del clon en PowerShell y registra el catálogo del proyecto una sola vez.

```powershell
codex plugin marketplace add . --json
codex plugin add oracle-database-select-ai-agent-framework@oracle-select-ai --json
codex plugin list --marketplace oracle-select-ai --json
```

Comprueba el identificador, la ruta y que el plugin esté habilitado. Abre una sesión de Codex en el proyecto que quieres evaluar y pide **«Usa $select-ai-bootstrap para preparar un proyecto privado y revisar qué falta para conectar Oracle»**. La instalación deja los modelos y las bases de datos intactos.

Para consultar mediante MCP basta una conexión autorizada en Codex con la herramienta correspondiente. Para las campañas de evaluación en Oracle se necesita una sesión autorizada con `python-oracledb`, un equipo de desarrollo y acceso a su historial. El proyecto aporta la rúbrica y comprueba la respuesta contra los originales.

## Qué puedes comprobar

| Habilidad | Resultado |
| --- | --- |
| [select-ai-bootstrap](plugins/oracle-database-select-ai-agent-framework/skills/select-ai-bootstrap/SKILL.md) | Estructura privada, huellas del corpus y comprobación local de la configuración |
| [select-ai-inspect](plugins/oracle-database-select-ai-agent-framework/skills/select-ai-inspect/SKILL.md) | Perfiles, equipos, agentes, tareas y herramientas que conviene verificar |
| [select-ai-graph](plugins/oracle-database-select-ai-agent-framework/skills/select-ai-graph/SKILL.md) | Estado de los grafos y protocolo para revisar documentos, páginas y permisos |
| [select-ai-eval](plugins/oracle-database-select-ai-agent-framework/skills/select-ai-eval/SKILL.md) | Aciertos, pérdidas, abstenciones y errores por grupo de preguntas |
| [select-ai-improve](plugins/oracle-database-select-ai-agent-framework/skills/select-ai-improve/SKILL.md) | Casos de regresión y propuesta de cambio para el siguiente ensayo |
| [select-ai-mcp](plugins/oracle-database-select-ai-agent-framework/skills/select-ai-mcp/SKILL.md) | Consultas en Codex, citas documentales, diagnóstico de acceso y permisos por equipo |
| [select-ai-prompts](plugins/oracle-database-select-ai-agent-framework/skills/select-ai-prompts/SKILL.md) | Revisiones de instrucciones en Markdown con huellas verificables |
| [select-ai-sandbox](plugins/oracle-database-select-ai-agent-framework/skills/select-ai-sandbox/SKILL.md) | Equipos temporales para probar cambios con las funciones autorizadas del proyecto |
| [select-ai-diagnostics](plugins/oracle-database-select-ai-agent-framework/skills/select-ai-diagnostics/SKILL.md) | Clasificación del fallo y comprobación del turno en el historial de Oracle |
| [select-ai-benchmark](plugins/oracle-database-select-ai-agent-framework/skills/select-ai-benchmark/SKILL.md) | Precisión, latencia y coste medido de dos modelos OCI con las mismas instrucciones |
| [select-ai-stability](plugins/oracle-database-select-ai-agent-framework/skills/select-ai-stability/SKILL.md) | Variaciones de respuesta, ruta y llamadas entre repeticiones |
| [select-ai-campaign](plugins/oracle-database-select-ai-agent-framework/skills/select-ai-campaign/SKILL.md) | Piloto con presupuesto y criterios para ampliar la comparación |
| [select-ai-learning](plugins/oracle-database-select-ai-agent-framework/skills/select-ai-learning/SKILL.md) | Casos de regresión que conviene repetir en la siguiente revisión |

Para probar una instrucción nueva, pide a Codex «Usa `$select-ai-campaign` para repetir los fallos anteriores con un control y detenerte al terminar el piloto». El [flujo de evaluación](plugins/oracle-database-select-ai-agent-framework/skills/select-ai-eval/references/workflow.md) explica qué aporta tu proyecto y cómo interpretar la decisión.

Si ya tienes el servidor de AI Document Analyzer en Codex, prueba **«Usa $select-ai-mcp para listar mis equipos en document_team»**. Después pregunta por una cláusula y pide el archivo y la página en el mismo chat. El [ejemplo de consulta](docs/tutorial.md#consultar-documentos-en-codex) explica cómo interpretar el resultado. El plugin reutiliza tu conexión y no distribuye credenciales.

Para preparar una entrega pide **«Usa $select-ai-mcp para inspeccionar cómo compartir el equipo con un consumidor de prueba. Conserva la autorización de la aplicación»**. El [procedimiento MCP](plugins/oracle-database-select-ai-agent-framework/skills/select-ai-mcp/references/operacion.md) distingue acceso nativo y acceso mediado por la aplicación. Los scripts funcionan sin red y generan hojas independientes para revisión.

## Cómo funciona

El piloto repite los fallos conocidos junto con preguntas de control. Si B cumple el objetivo y conserva los aciertos y las llamadas requeridas, puedes ampliar la prueba a las preguntas reservadas. El equipo activo permanece intacto.

[![El piloto compara dos equipos de Oracle, verifica su historial y decide si amplía la prueba. Si se pierde la conexión, concilia los turnos pendientes.](docs/assets/arquitectura.png)](docs/architecture.md)

[Descargar el diagrama interactivo](docs/assets/evaluacion.html) · [Probar la comparación de tiempos sin Oracle](docs/tutorial.md#comparar-tiempos-sin-conectarse-a-oci)

## Documentación

- [Arquitectura](docs/architecture.md) explica qué se conserva en el proyecto y qué llega a Oracle.
- [Pruebas](docs/testing.md) muestra cómo validar el evaluador local y reconocer una ejecución incompleta.
- [Tutorial](docs/tutorial.md) muestra cómo comparar aciertos sobre las mismas preguntas y localizar casos que dejaron de ser evaluables.
