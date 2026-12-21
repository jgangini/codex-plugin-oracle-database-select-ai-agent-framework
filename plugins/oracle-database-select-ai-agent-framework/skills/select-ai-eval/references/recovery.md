# Recuperar una evaluación interrumpida

Usa [recovery.py](../scripts/recovery.py) con los [equipos temporales](../../select-ai-sandbox/SKILL.md) del mismo propietario. Conserva el recibo y todos los registros en una carpeta privada fuera del repositorio. Usa un único coordinador. Antes de recuperar o retirar objetos, detén los ejecutores anteriores.

## Guardar el recibo antes del primer envío

El adaptador aporta `profile`, `bundle` y `functions` en cada configuración. En este ejemplo B utiliza las herramientas que creó A. Si ambas variantes crean sus propias herramientas, omite `shared_tools`. Para una herramienta preexistente, conserva su mapa original de alias y nombres en la configuración privada.

```python
import recovery
import workflow
from sandbox import isolated

with isolated(cursor, **cfg_a, authorized=approved) as a, \
     isolated(cursor, **cfg_b, shared_tools=a.tools, authorized=approved) as b:
    teams = {"A": a, "B": b}
    sealed = False

    def first_run(index, arm, case):
        global sealed
        if not sealed:
            recovery.checkpoint(receipt, folder, teams)
            sealed = True
        return invoke_and_grade(teams[arm], index, arm, case)

    report = workflow.run(folder, execute=first_run, **options)
```

Usa este bloque una sola vez en un estudio nuevo. `options` incluye los demás argumentos del [flujo de evaluación](workflow.md). Al entrar en `first_run` ya existen el estudio y la reserva. Si usas una `Campaign` directamente, pasa la instancia en lugar de `folder` y guarda el recibo antes de reservar.

El recibo se crea atómicamente y conserva identificadores temporales, marcadores aleatorios y huellas. Excluye credenciales, texto de las pruebas y respuestas. Tras guardarlo, la limpieza queda a cargo de `retire`, incluso si el estudio termina normalmente. Si el proceso murió antes de guardarlo, revisa los objetos con su propietario. Nunca deduzcas la propiedad a partir de un prefijo.

## Reanudar desde otra conexión

Reconstruye las configuraciones desde las mismas fuentes y abre un cursor del mismo propietario en la misma base y contenedor. La referencia `"A"` en la configuración de recuperación de B permite reconstruir los nombres temporales sin conservar en memoria el equipo original.

```python
configs = {"A": cfg_a, "B": dict(cfg_b, shared_tools="A")}
teams, pending = recovery.resume(
    receipt, folder, new_cursor, configs, current_plan, expected_key, extract_key,
    authorized=approved,
)

def continued(index, arm, case):
    return invoke_and_grade(teams[arm], index, arm, case)

report = workflow.run(folder, execute=continued, **options)
```

- `current_plan()` vuelve a leer fuentes, permisos, perfiles y configuración efectivos. Conserva el plan y las opciones originales al reanudar.
- `expected_key(index, arm, case)` devuelve la clave única que el proyecto conservó antes del envío. `extract_key(text)` recupera esa misma clave de la entrada de la tarea en Oracle. Si el proyecto usa JSON con un campo `turn_id`, puede leer ese campo. El adaptador debe garantizar su presencia y unicidad. Una pregunta repetida o una coincidencia parcial son insuficientes.
- El índice vale cero para una campaña independiente. En el flujo comienza en cero para los pilotos y vale `repetitions` para la fase completa. `pending` enumera pares de variante y caso sin reserva, agrupados por índice en el flujo. Deja que `workflow.run` respete el orden, los límites y las paradas previstas.
- `resume` consulta el historial sin invocar al modelo. Si falta evidencia, hay varias coincidencias o sigue ejecutándose el turno, conserva la reserva y bloquea la continuación. Una respuesta perdida con ejecución exitosa queda como `unverified`. Una ejecución fallida queda como `error`. Ninguna aporta un acierto.

## Retirar los objetos

Después de cerrar la evaluación, llama explícitamente a `recovery.retire(receipt, folder, new_cursor, configs, authorized=approved)`. Si existe alguna reserva sin resolver, conserva los equipos y concilia el historial antes de volver a intentarlo. Una parada temprana puede dejar casos sin reservar.

El retiro comprueba los marcadores y atributos antes de eliminar los equipos, tareas, agentes y, al final, las herramientas creadas en el ensayo. Las herramientas externas permanecen. Si se corta la conexión durante el retiro, repite `retire` con otro cursor del propietario. Los objetos ya retirados se omiten. Un marcador o atributo diferente bloquea la limpieza.
