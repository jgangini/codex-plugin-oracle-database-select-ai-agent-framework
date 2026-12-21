---
name: select-ai-benchmark
description: Compara dos modelos OCI en Oracle Select AI Agent con las mismas instrucciones y datos. Usa esta habilidad para decidir si se puede reducir la latencia sin perder precisión ni llamadas verificadas.
---

# Comparar dos modelos OCI

El [comparador](../select-ai-eval/scripts/benchmark.py) trabaja con registros del proyecto. Para reproducirlos basta Python. Para una prueba real usa el [flujo autorizado](../select-ai-eval/references/workflow.md), un cursor del propietario y dos perfiles OCI habilitados. Verifica antes qué preguntas y documentos pueden salir al proveedor y el presupuesto disponible. Mantén la selección de modelos en la configuración del proyecto.

## Preparar la comparación

1. Fija la revisión de rol, tarea y herramientas, el corpus, la identidad, las reglas de acceso, la búsqueda y la rúbrica. Elige un objetivo antes del piloto.
2. Obtén los nombres de perfil de la configuración privada. En el adaptador del proyecto, con `select-ai-eval/scripts` en la ruta de importación, usa la misma función para preparar el plan y volver a comprobarlo en cada turno.

```python
from benchmark import profiles, model_plan

def snapshot():
    inventory = profiles(cursor)
    selected = {arm: inventory[name] for arm, name in profile_names.items()}
    return model_plan(read_base(), selected)
```

`profile_names` asigna A y B a sus perfiles. `read_base()` relee `context`, `cases`, `max_turns` y una sola `revision` con las huellas de rol, tarea y herramientas. Verifica también la asignación real de los perfiles en los [equipos aislados](../select-ai-sandbox/SKILL.md). El plan sustituye la huella común de perfiles por la de los atributos compartidos y distingue el modelo en cada versión. Si hay otra diferencia, detén el ensayo. Conserva los perfiles de recuperación y sus parámetros en la huella de búsqueda.

3. Selecciona los casos con `learning.representative`. Pasa el plan y el mismo `snapshot` a `workflow.run`. Para optimizar la espera usa `objective="latency"`. Examina las pérdidas y la cola de tiempos antes de ampliar. Usa el [diagnóstico](../select-ai-diagnostics/SKILL.md) para separar el tiempo hasta la primera llamada de la ventana entre herramientas.
4. Para analizar rondas completas de idéntico alcance llama a `compare(plan, models, rounds, costs=None, objective="latency")`. `models` asigna A y B al valor de `model` de cada perfil. Cada ronda es la lista de observaciones del [protocolo](../select-ai-eval/references/protocolo.md), sin la envoltura de almacenamiento. Elige el mismo objetivo que en la campaña. Si omites `objective`, la decisión exige ganar aciertos. Se rechazan ejecuciones repetidas. También puedes pasar los mismos argumentos como objeto JSON a `python benchmark.py estudio.json`.

## Interpretar los resultados

La precisión positiva divide los aciertos con llamada por la suma de esos aciertos y las respuestas positivas incorrectas o sin respaldo. Si el denominador es cero queda sin valor. Revisa también los totales, errores, abstenciones, falsos positivos en controles y variaciones de ruta. Los tiempos usan solo pares con éxito verificado y duración en ambos lados. Si faltan pares, el piloto de latencia queda bloqueado.

Para informar de gasto real, proporciona `costs` con `currency` de tres letras y los totales enteros de A y B en millonésimas de la misma moneda. Sin medición, `costs_micros` queda en `null`. No asumas un precio ni cambies automáticamente el modelo activo.
