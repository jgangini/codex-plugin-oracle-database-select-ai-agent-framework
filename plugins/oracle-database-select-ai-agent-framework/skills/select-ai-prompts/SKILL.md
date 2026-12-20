---
name: select-ai-prompts
description: Versiona el rol, la tarea y las instrucciones de las herramientas de un equipo secuencial Oracle Select AI en Markdown privado y detecta cambios antes de evaluarlo.
---

# Revisiones de instrucciones

Recupera el texto efectivo del propietario con [inspección](../select-ai-inspect/SKILL.md). Conserva los marcadores de la aplicación, nombres de argumentos y orden de las herramientas. No exportes credenciales, resultados de consultas, atributos del proveedor ni documentos. Revisa los textos antes de guardarlos en el directorio privado del proyecto.

Con [prompts.py](../select-ai-eval/scripts/prompts.py) en la ruta de importación, crea una carpeta nueva para cada revisión. El proyecto suministra `role_text`, `task_text` e `instructions`, un diccionario ordenado de alias y textos de herramienta. Mantén el mismo alias en las revisiones que deban compararse.

```python
from prompts import export, load

pin = export(folder, role=role_text, task=task_text, tools=instructions)
revision = load(folder, expected=pin)
```

`role.md`, `task.md` y cada `tool-N.md` se guardan como UTF-8 sin normalizar saltos de línea. El manifiesto conserva el proceso secuencial, los alias en orden y la huella SHA-256 de cada archivo. Guarda la huella devuelta en un archivo privado separado, fuera de la carpeta y del plan de campaña. Después de `load`, usa `fingerprint` de `campaign` para calcular las tres entradas de `versions[arm]`. Aplica la función a `revision["role"]`, `revision["task"]` y `list(revision["tools"].items())` para conservar el orden de herramientas. Al reanudar, carga con la huella guardada sin recalcular el valor esperado desde los archivos actuales.

Para probar un cambio, carga la revisión anterior, sustituye solo la parte elegida y exporta otra carpeta. Comprueba el diff, los límites de Oracle y la conservación de los marcadores del proyecto. Congela por separado las huellas del perfil, las asignaciones y funciones autorizadas. El proceso del equipo es un parámetro del manifiesto. El [entorno temporal](../select-ai-sandbox/SKILL.md) crea la asignación de un agente y una tarea con las herramientas en el orden registrado. Estos archivos no actualizan el equipo activo.
