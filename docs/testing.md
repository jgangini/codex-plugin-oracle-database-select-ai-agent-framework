# Pruebas

## Validación local

Ejecuta desde la raíz del clon con Python 3.10 o posterior y Git. Las pruebas crean archivos sintéticos en el directorio temporal. El sistema de archivos debe admitir enlaces físicos.

```powershell
python -B -m unittest discover -s plugins/oracle-database-select-ai-agent-framework/skills/select-ai-eval/scripts
```

Una ejecución correcta termina con `OK`. Los casos cubren la conservación de archivos existentes, los límites de directorios privados, las claves y el wallet opcionales, los identificadores repetidos, el contrato del cursor Oracle, las reservas, la deriva del manifiesto y la reproducción de resultados. También comprueban que el lector rechace una huella de ejecución ajena al turno, que un propietario inválido detenga la consulta antes de invocar al equipo y que una ruta privada redirigida a una carpeta rastreada falle. Las pruebas de sesión utilizan dobles de la base de datos. La [prueba guiada](tutorial.md) también funciona sin credenciales.

El paquete incluye un manifiesto estándar y otro para clientes locales que requieren `.codex-plugin`. La prueba de distribución compara el nombre, la versión, la ficha y las trece habilidades.

Las pruebas de Codex simulan el catálogo de equipos y los resultados de ASK_TEAM y READ_DOCUMENT. Comprueban que el diagnóstico distingue SQL de documentos, rechaza referencias inválidas y oculta los datos de entrada incluso ante un error de autenticación. Estas pruebas no certifican la conexión del usuario.

Las pruebas locales de MCP generan SQL sin conectarse a Oracle. Comprueban los dos contratos de entrada, las operaciones por usuario, la separación de permisos y los errores de verificación. El ensayo de aislamiento distingue una respuesta de cero documentos de una denegación o un servicio indisponible. Comprueba también la retirada con el mismo acceso autenticado. Para una verificación real sigue el [procedimiento de MCP](../plugins/oracle-database-select-ai-agent-framework/skills/select-ai-mcp/references/operacion.md) en un entorno de prueba autorizado.

Las pruebas de interrupción verifican que una segunda reanudación omite los turnos conciliados y conserva las reservas dudosas. Rechazan cambios de contexto, resultados ajenos y métricas con datos adicionales. Las pruebas de tiempos distinguen cero, valores desconocidos y mediciones repetidas de una misma herramienta. La reproducción sigue admitiendo registros anteriores sin tiempos por llamada.

## Separación de responsabilidades

El evaluador debe funcionar sin importar el adaptador Oracle ni la configuración del proyecto. A su vez, el adaptador recibe una sesión existente y permanece independiente de la configuración. Las tres reglas locales de Sentrux comprueban estas dependencias. Para comprobar el comportamiento sin una base de datos, ejecuta el ensayo de [reproducción local](tutorial.md#cómo-se-lee-una-comparación-completa).

## Validación con Oracle

1. Verifica destino, actor, equipo y proveedor. Obtén autorización para las preguntas y los pasajes de la campaña. Registra el límite de turnos.
2. Compara las huellas de los originales, las preguntas y el índice efectivo. Confirma que el esquema de prueba respeta los mismos permisos que el usuario.
3. Consulta el catálogo y comprueba las asignaciones. Si una vista no está disponible, registra qué verificación falta. Evita ampliar los permisos del usuario para resolverlo.
4. Prueba una pregunta con dato y página conocidos, otra sin respaldo y otra cuyo documento esté fuera del alcance del actor. Revisa la traza del equipo y las herramientas. La falta de acceso debe impedir la entrega del pasaje.
5. Compara los datos con la referencia y conserva las pérdidas y los fallos. Revisa las reservas abiertas antes de repetir una operación. Al finalizar verifica la retirada de los componentes temporales y la integridad del equipo original.

## Ensayo de acceso por MCP

En desarrollo se probó la ruta **gateway** contra un servidor MCP de Oracle con un equipo temporal y un documento sintético. Se usaron las hojas de inspección, registro, verificación y retirada de la habilidad instalada. Cada consumidor tenía su propia cuenta y dispositivo. Antes de aprobarlo, el dispositivo recibió una denegación.

| Consumidor | ¿Ve el equipo? | Respuesta al pedir el conteo |
| --- | --- | --- |
| Propietario del documento | Sí | 1 |
| Miembro del grupo sin documentos | Sí | 0 |
| Usuario ajeno al grupo | No | Acceso denegado al invocarlo por nombre |

Se contrastó cada conteo con los documentos visibles para su usuario, el turno guardado y la herramienta SQL del historial de Oracle. Tras retirar el acceso, los dos miembros conservaron la sesión, pudieron listar la herramienta y dejaron de ver o ejecutar el equipo. Se retiraron los recursos temporales y se cotejaron el equipo activo y sus permisos con el estado inicial. Este ensayo cubre la autorización de la aplicación. La vía nativa entre esquemas requiere su propia prueba.

## Interpretación

Cada grupo separa los aciertos de A y B sobre los mismos pares puntuables (`comparable_successes` sobre `scored`) de los resultados de todos los intentos. Si A acertó y B terminó en `error`, `unverified` o `review`, el ID aparece en `at_risk`. Investiga esos casos incluso cuando `losses` esté vacío. La variación de aciertos entre pares puntuables es igual a las ganancias menos las pérdidas.

Un resultado `complete: false` requiere revisar las causas. Un caso en `pending` aún no empezó. Uno en `reconcile_without_retry` ya tiene una reserva. Las categorías `error`, `review` y `unverified` impiden dar el par por evaluado. Informa también el número de aciertos sobre todos los intentos para que los fallos de servicio permanezcan visibles.

El [protocolo](../plugins/oracle-database-select-ai-agent-framework/skills/select-ai-eval/references/protocolo.md) separa la localización por código, las preguntas con respuesta y los controles negativos. Una muestra utilizada para ajustar las instrucciones sirve para diagnóstico. Reserva documentos diferentes si necesitas estimar la precisión futura.

## Comparación de modelos y tiempos

El [ejercicio de latencia](tutorial.md#comparar-tiempos-sin-conectarse-a-oci) muestra qué pares se pueden comparar. Las pruebas rechazan cambios simultáneos de modelo e instrucciones y ejecuciones duplicadas. Un fallo rápido o un acierto positivo sin llamada quedan fuera del cálculo de latencia. Verifica también el número de pares, los errores y los controles negativos. Sin datos de facturación el coste queda sin informar.

Ejecuta las suites nuevas con el mismo comando de descubrimiento de la sección de validación local. Para aislar la recuperación, añade `-p "test_recovery.py"` al comando de descubrimiento. Conserva la carpeta completa de scripts para que se carguen los contratos de registro y el cálculo compartido de métricas.

Las pruebas de recuperación simulan una desconexión durante la segunda repetición y comprueban que cada turno se envía una sola vez. También comprueban el propietario, la marca de los objetos y la conservación de herramientas ajenas. Para validar estos controles en Oracle se necesita un entorno aislado con autorización para crear y retirar esos objetos.

## Pilotos y recuperación

La suite local comprueba que un cambio de instrucciones invalide la revisión, que cada equipo retire solo sus recursos y que una llamada ambigua permanezca pendiente. También cubre límites acumulados, pérdida de un registro, cambios de ruta, invocaciones sin evidencia y la separación entre aclaraciones compartidas y errores. El [ejercicio de aprendizaje](tutorial.md#elegir-la-próxima-prueba) funciona sin credenciales.

Para validar en desarrollo registra el inventario inicial y el contexto de acceso. Crea dos equipos, comprueba las herramientas compartidas y compara las revisiones. Repite al menos dos veces cada variante y verifica las ejecuciones en el historial. Tras retirar ambos equipos, compara permisos, inventario y corpus con el estado inicial. Un piloto pequeño comprueba la integración. Para medir precisión en el conjunto completo hace falta una comparación independiente que incluya los casos reservados.
