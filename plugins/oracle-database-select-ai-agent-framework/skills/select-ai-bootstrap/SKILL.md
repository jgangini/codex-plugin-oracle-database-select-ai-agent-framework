---
name: select-ai-bootstrap
description: Prepara un proyecto Oracle Database Select AI Agent en local. Verifica el perfil OCI, la clave de firma, la conexión de base de datos y el wallet cuando correspondan.
---

# Preparar el entorno

Trabaja en el proyecto de destino. Usa Python 3.10 o posterior. Reutiliza el entorno virtual y la conexión del proyecto. La biblioteca estándar basta para preparar archivos y analizar resultados. Para una sesión Oracle importa `oracledb` desde el entorno del proyecto.

1. Ejecuta [project.py](../select-ai-eval/scripts/project.py) con `init --root RUTA` solo para preparar un proyecto nuevo. Para uno ya configurado empieza por `doctor --root RUTA`. Confirma que Git ignore `.source/`, `.oci/` y `.select-ai/`. El inicializador conserva archivos existentes.
2. Describe el alcance autorizado en `.source/README.md`. Usa `.source/documents/` para PDF y `.source/questions/cases.jsonl` para preguntas. En `.select-ai/config.json` puedes cambiar ambas rutas relativas a `.source`. En cada línea JSON requiere `id` entero positivo único y `q` no vacía. Conserva la verdad esperada y las páginas de respaldo solo en el proyecto.
3. Aplica [la guía de conexión](references/conexion.md). Valida los archivos antes de la conexión. Ejecuta `inventory --root RUTA` con el esquema propietario autorizado o llama a `catalog(cursor)` con el adaptador del proyecto. Verifica equipo, tareas, herramienta y perfil efectivos. No vuelques configuraciones completas.
4. Si existe un perfil habilitado y compatible, consérvalo. Para un entorno vacío, acuerda proveedor, región, credencial, capacidad, modelo de menor coste que pase los casos de referencia y herramienta autorizada. Revisa [el generador mínimo](references/minimo.md) antes de ejecutar cambios. La inicialización local no aprovisiona recursos ni genera inferencias.
5. Entrega las comprobaciones, huecos y siguiente prueba. Continúa con `select-ai-inspect` y `select-ai-eval`.
