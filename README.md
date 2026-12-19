<p align="center">
  <img src="docs/assets/portada.png" alt="Búho que revisa un documento sobre una base de datos" width="224">
</p>

<h3 align="center">Oracle Database Select AI Agent Framework</h3>

<p align="center">Compara dos versiones de un agente de Oracle Database y encuentra las preguntas que ganan o pierden respaldo según la rúbrica del proyecto.</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/Licencia-MIT-165D63?style=flat-square" alt="Licencia MIT"></a>
  <a href="plugins/oracle-database-select-ai-agent-framework/plugin.json"><img src="https://img.shields.io/badge/Plugin-0.1.4-C74634?style=flat-square" alt="Plugin 0.1.4"></a>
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

Para instalar las cinco habilidades necesitas además Git y Codex CLI con soporte para plugins. Abre la raíz del clon en PowerShell.

```powershell
codex plugin marketplace add . --json
codex plugin add oracle-database-select-ai-agent-framework@oracle-select-ai --json
```

Si tu catálogo **OCI Local** ya ofrece el plugin, puedes instalarlo directamente con `codex plugin add oracle-database-select-ai-agent-framework@oci-local --json` y omitir los dos comandos anteriores.

Comprueba el identificador y la ruta devuelta. Abre una sesión de Codex en el proyecto que quieres evaluar y pide **«Usa $select-ai-bootstrap para preparar un proyecto privado y revisar qué falta para conectar Oracle»**. La instalación deja los modelos y las bases de datos intactos.

Para las consultas reales se necesita una sesión autorizada con `python-oracledb`, un equipo de desarrollo y acceso a su historial. El proyecto aporta la rúbrica y comprueba la respuesta contra los originales.

## Qué puedes comprobar

| Habilidad | Resultado |
| --- | --- |
| [select-ai-bootstrap](plugins/oracle-database-select-ai-agent-framework/skills/select-ai-bootstrap/SKILL.md) | Estructura privada, huellas del corpus y comprobación local de la configuración |
| [select-ai-inspect](plugins/oracle-database-select-ai-agent-framework/skills/select-ai-inspect/SKILL.md) | Perfiles, equipos, agentes, tareas y herramientas que conviene verificar |
| [select-ai-graph](plugins/oracle-database-select-ai-agent-framework/skills/select-ai-graph/SKILL.md) | Estado de los grafos y protocolo para revisar documentos, páginas y permisos |
| [select-ai-eval](plugins/oracle-database-select-ai-agent-framework/skills/select-ai-eval/SKILL.md) | Aciertos, pérdidas, abstenciones y errores por grupo de preguntas |
| [select-ai-improve](plugins/oracle-database-select-ai-agent-framework/skills/select-ai-improve/SKILL.md) | Casos de regresión y propuesta de cambio para el siguiente ensayo |

## Documentación

- [Arquitectura](docs/architecture.md) explica qué se conserva en el proyecto y qué llega a Oracle.
- [Pruebas](docs/testing.md) muestra cómo validar el evaluador local y reconocer una ejecución incompleta.
- [Tutorial](docs/tutorial.md) enseña a comparar, interpretar y repetir una evaluación.
