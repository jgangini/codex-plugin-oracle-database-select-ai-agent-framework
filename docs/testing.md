# Pruebas

## Validación local

Ejecuta desde la raíz del clon con Python 3.10 o posterior y Git. Las pruebas crean archivos sintéticos en el directorio temporal. El sistema de archivos debe admitir enlaces físicos.

```powershell
python -B -m unittest discover -s plugins/oracle-database-select-ai-agent-framework/skills/select-ai-eval/scripts
```

Una ejecución correcta termina con `OK`. Los casos cubren la conservación de archivos existentes, los límites de directorios privados, las claves y el wallet opcionales, los identificadores repetidos, el contrato del cursor Oracle, las reservas, la deriva del manifiesto y la reproducción de resultados. También comprueban que el lector rechace una huella de ejecución ajena al turno, que un propietario inválido detenga la consulta antes de invocar al equipo y que una ruta privada redirigida a una carpeta rastreada falle. Las pruebas de sesión utilizan dobles de la base de datos. La [prueba guiada](tutorial.md) también funciona sin credenciales.

El paquete incluye un manifiesto estándar y otro para clientes locales que requieren `.codex-plugin`. La prueba de distribución compara el nombre, la versión, la ficha y las cinco habilidades.

## Separación de responsabilidades

El evaluador debe funcionar sin importar el adaptador Oracle ni la configuración del proyecto. A su vez, el adaptador recibe una sesión existente y permanece independiente de la configuración. Las tres reglas locales de Sentrux comprueban estas dependencias. Para comprobar el comportamiento sin una base de datos, ejecuta el ensayo de [reproducción local](tutorial.md#cómo-se-lee-una-comparación-completa).

## Validación con Oracle

1. Verifica destino, actor, equipo y proveedor. Obtén autorización para las preguntas y los pasajes de la campaña. Registra el límite de turnos.
2. Compara las huellas de los originales, las preguntas y el índice efectivo. Confirma que el esquema de prueba respeta los mismos permisos que el usuario.
3. Consulta el catálogo y comprueba las asignaciones. Si una vista no está disponible, registra qué verificación falta. Evita ampliar los permisos del usuario para resolverlo.
4. Prueba una pregunta con dato y página conocidos, otra sin respaldo y otra cuyo documento esté fuera del alcance del actor. Revisa la traza del equipo y las herramientas. La falta de acceso debe impedir la entrega del pasaje.
5. Compara los datos con la referencia y conserva las pérdidas y los fallos. Revisa las reservas abiertas antes de repetir una operación. Al finalizar verifica la retirada de los componentes temporales y la integridad del equipo original.

## Interpretación

Un resultado `complete: false` requiere revisar las causas. Un caso en `pending` aún no empezó. Uno en `reconcile_without_retry` ya tiene una reserva. Las categorías `error`, `review` y `unverified` impiden dar el par por evaluado. Informa también el número de aciertos sobre todos los intentos para que los fallos de servicio permanezcan visibles.

El [protocolo](../plugins/oracle-database-select-ai-agent-framework/skills/select-ai-eval/references/protocolo.md) separa la localización por código, las preguntas con respuesta y los controles negativos. Una muestra utilizada para ajustar las instrucciones sirve para diagnóstico. Reserva documentos diferentes si necesitas estimar la precisión futura.
