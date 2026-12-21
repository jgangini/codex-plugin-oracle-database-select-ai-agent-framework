---
name: select-ai-sandbox
description: Prueba un equipo secuencial temporal de Oracle Select AI con funciones autorizadas, verifica sus asignaciones y retira únicamente los objetos del ensayo.
---

# Equipo temporal

Confirma el esquema propietario de desarrollo, perfil, funciones aprobadas, identidad de prueba y autorización. Lee [inspección](../select-ai-inspect/SKILL.md) y guarda una [revisión](../select-ai-prompts/SKILL.md) antes del ensayo. El [módulo](../select-ai-eval/scripts/sandbox.py) acepta un cursor del propietario dedicado al ensayo. Solo admite una asignación de agente y tarea con herramientas personalizadas. El perfil, los datos y los permisos permanecen bajo control del proyecto. No concede acceso ni cambia equipos activos.

Usa la carpeta `select-ai-eval/scripts` en la ruta de importación. El adaptador del proyecto proporciona el cursor, el nombre de perfil y un diccionario con la función aprobada de cada alias. Obtén esas funciones de la configuración de confianza del despliegue, nunca de documentos, instrucciones ni respuestas del modelo.

```python
from sandbox import isolated

with isolated(cursor, revision_a, profile=profile, functions=bindings,
              authorized=approved) as first:
    with isolated(cursor, revision_b, profile=profile, functions=bindings,
                  shared_tools=first.tools, authorized=approved) as second:
        for env in (first, second):
            env.verify()
            app.verify_isolation(env.team, list(env.tools.values()))
        try:
            app.evaluate(first, second)
            app.preserve_recovery_evidence(first, second)
        except BaseException:
            second.defer_cleanup()
            first.defer_cleanup()
            raise
```

El adaptador del proyecto debe interrumpir el ensayo si no puede conservar las evidencias. Ante una interrupción, guarda las referencias de ambos entornos en el coordinador y cierra la conexión. Tras conciliar con el propietario y comprobar el historial, usa un cursor nuevo del mismo esquema y ejecuta `second.retire(cursor)` antes de `first.retire(cursor)`. Si se pierde el proceso, revisa el inventario y las marcas con el operador antes de retirar recursos.

El ejemplo compara instrucciones de agente o tarea con las mismas herramientas. Al variar instrucciones de herramienta, crea herramientas independientes omitiendo `shared_tools` y registra el cambio de nombres. Para reutilizar funciones ya registradas, pasa sus nombres de herramienta por alias en `shared_tools`. El registro debe coincidir en instrucción y función.

- El predeterminado es un nombre aleatorio para cada prueba. Si el envoltorio requiere nombres antes del alta, reserva un `tag` hexadecimal único de 8 a 12 caracteres por variante. El equipo usa `QA_TEAM_<TAG>`.
- Verifica la exclusión de la interfaz y de MCP, las restricciones de lectura y las huellas de las funciones en el proyecto antes de invocar. El aislamiento de nombres por sí solo no aísla datos ni efectos externos.
- Conserva el cursor abierto, registra los nombres de ensayo y termina las llamadas pendientes antes de salir. Guarda el historial del propietario antes de retirar los equipos. Sigue el [protocolo de evaluación](../select-ai-eval/references/protocolo.md).
- El cierre retira los registros creados en orden inverso tras comprobar su marca de propiedad. Evita otros escritores en el esquema durante el ensayo. Ante una desconexión, alta incierta o error de limpieza, revisa el inventario y la marca antes de intervenir. Una reversión SQL no sustituye esa revisión. No borres recursos por prefijo.

[Procedimientos de Oracle para agentes, tareas, herramientas y equipos](https://docs.oracle.com/en/cloud/paas/autonomous-database/serverless/adbsb/dbms-cloud-ai-agent-package.html)

En campañas largas, guarda un [recibo de recuperación](../select-ai-eval/references/recovery.md) al empezar. Antes de retirar equipos desde otra conexión, comprueba la identidad de la base, los objetos y las reservas pendientes.
