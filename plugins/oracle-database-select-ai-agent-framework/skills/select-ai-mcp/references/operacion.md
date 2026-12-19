# Operación por esquema

## Preparación

Revisa [MCP Server de Oracle](https://docs.oracle.com/en-us/iaas/autonomous-database-serverless/doc/use-mcp-server.html) y sus [límites de seguridad](https://docs.oracle.com/en-us/iaas/autonomous-database-serverless/doc/security.html). Revisa **Tool configuration** y la política de red en OCI. Comprueba qué herramientas integradas y personalizadas muestra realmente el cliente. Las restricciones de un perfil de IA no garantizan por sí mismas consultas de solo lectura por MCP. Conserva los controles de filas y columnas, permisos de objetos y consentimiento para transferir datos.

Usa una identidad por consumidor y permisos mínimos. Evita cuentas administrativas, herramientas SQL genéricas, credenciales compartidas y acceso a vistas DBA por comodidad. Comprueba si la base admite OAuth con la identidad configurada. Para un token de base de datos usa la entrada protegida del cliente y una variable temporal de sesión. Configura el transporte HTTP soportado con la URL HTTPS copiada de OCI. Nunca insertes tokens en la URL. En Codex, contrasta `codex mcp add --help` con la versión instalada y utiliza `--bearer-token-env-var` con el **nombre** de la variable cuando proceda. Si ya existe un conector, comprueba su destino y autenticación antes de reutilizarlo.

## Generar las hojas

Resuelve `$script` como la ruta absoluta de [share_team.py](../scripts/share_team.py) del plugin instalado. Sustituye los nombres sintéticos por identificadores simples verificados. Genera cada paso por separado y conserva su salida en el espacio privado del proyecto. En SQL Developer utiliza F5 en una hoja independiente y sin transacciones pendientes. Una operación de DDL o concesión puede quedar confirmada aunque el paso siguiente falle. Registra solo los objetos y permisos realmente creados para esta entrega.

### Aplicación que administra sus propios permisos

```powershell
$opciones = @('--owner','APP_OWNER','--consumer','READER_A','--tool','ASK_DOCS','--gateway','ASK_ALLOWED')
python -B $script gateway inspect @opciones
```

- Comprueba que la aplicación incluya el equipo en su catálogo elegible y que el grupo del usuario esté autorizado. Verifica cambios concurrentes según el mecanismo de la aplicación. Mantén separados el acceso del administrador, el equipo predeterminado y la pertenencia al grupo MCP.
- La función revisada debe ser independiente, `AUTHID CURRENT_USER`, recibir `QUESTION VARCHAR2, TEAM VARCHAR2` y devolver CLOB. El proyecto debe obtener la identidad desde Oracle, verificar permisos y caducidad antes de consultar y antes de entregar la respuesta, cerrar la sesión en caso de error y omitir datos de diagnóstico sensibles. Revisa también los privilegios efectivos de los paquetes internos. No expongas el procedimiento interno de despacho. Si el contrato es otro, adapta el enlace en el proyecto.
- La cuenta dedicada utiliza los permisos de ejecución aprobados por el proyecto. En una cuenta nueva ejecuta **register** y después **verify** como consumidor. En una cuenta ya configurada empieza con **verify**. Si se exige vinculación, completa el flujo local de un solo uso y compara la huella con la que muestra el dispositivo antes de aprobarlo. La vinculación complementa la autenticación de Oracle.
- En un cliente reconectado verifica `tools/list`, sus parámetros y la ausencia de capacidades inesperadas. Solo para este contrato, envía `{"QUESTION":"List teams","TEAM":"*"}` a la herramienta registrada. Debe listar exclusivamente los equipos permitidos sin consultar el modelo. Utiliza el nombre explícito elegido para cada pregunta. Evita enviar identificadores de usuario, grupo, perfil o dispositivo como si acreditaran identidad.
- Revoca un equipo desde la política de la aplicación o revoca el dispositivo para retirar toda la vinculación. Repite la consulta sin cambiar el token y revisa el catálogo. Reserva **withdraw** para retirar por completo una herramienta propia que ya no tenga consumidores. No concedas acceso directo a la base para sortear los permisos de la aplicación.

### Equipo independiente compartido por Oracle

```powershell
$opciones = @('--owner','TEAM_OWNER','--consumer','READER_A','--tool','ASK_REPORTS','--team','REPORTS')
python -B $script native inspect @opciones
```

1. Comprueba los [requisitos de Oracle](https://docs.oracle.com/en-us/iaas/autonomous-database-serverless/doc/prerequisites-sharing-select-ai-agent-teams.html) y el [contrato del paquete](https://docs.oracle.com/en-us/iaas/autonomous-database-serverless/doc/dbms-cloud-ai-agent-package.html). Verifica que el equipo está habilitado, el flujo es de un solo turno y existen las operaciones necesarias. Revisa concesiones directas y por roles, derechos del invocador, acceso a datos, perfiles y funciones. El usuario necesita los permisos mínimos del paquete y de sus dependencias. Para crear la función se requiere el privilegio correspondiente y las concesiones directas necesarias para compilarla. No otorgues privilegios globales. Si la versión no soporta este flujo, registra la limitación.
2. Como propietario genera **grant** para el equipo sin prefijo. El generador limita esta vía a usuarios individuales. Documenta si el usuario ya tenía acceso. Como consumidor genera **wrapper**. La función de uso exclusivo recibe solo la pregunta y llama a `RUN_TEAM` con el equipo cualificado por propietario y una conversación nueva. Revisa su compilación y comprueba el código fuente real antes de registrar. No admite sesiones de conversación persistentes ni reanudación humana.
3. Como consumidor genera **register** y **verify**. La cuenta dedicada debe tener únicamente la herramienta prevista. Revisa el resultado de `tools/list` al reconectar. Esta herramienta acepta solo QUESTION. La concesión del equipo admite también ejecución directa desde la base y no debe usarse en aplicaciones que necesiten mediación obligatoria.
4. Para [retirar el acceso](https://docs.oracle.com/en/cloud/paas/autonomous-database/serverless/adbsb/how-to-share-and-run-select-ai-agent-team.html) genera **revoke** como propietario únicamente para la concesión creada en la prueba. Comprueba accesos por otros roles. La revocación bloquea futuras ejecuciones y puede dejar terminar las que estaban en curso. Como consumidor, tras comprobar la denegación, usa **withdraw** para la herramienta propia y retira únicamente la función creada si no tiene dependientes. Confirma el inventario final. No borres objetos anteriores.

## Verificar aislamiento y revocación

Prepara dos consumidores de prueba distintos, un tercero excluido y un único registro sintético privado del primero. Mantén el mismo equipo y pregunta de conteo. El propietario del registro debe ver uno y el segundo consumidor cero. El tercero no debe descubrir el equipo ni ejecutarlo por nombre. Para cada éxito confirma el equipo, el actor y la ejecución exacta en su historial autorizado. Verifica el resultado contra el origen. Tras revocar a ambos, prueba una nueva llamada con cada credencial original aún válida. Exige denegación expresa por permisos y verifica la limpieza. Un error de servicio, una sesión caducada o un tiempo de espera no demuestran una denegación.

En la ruta **gateway**, coteja el identificador de conversación y el de ejecución de la respuesta con el turno guardado por la aplicación y con el historial del equipo y sus herramientas. Confirma que el propietario del turno sea el usuario vinculado. Comprueba que el catálogo ya no muestre el equipo después de revocar el permiso y que la credencial aún permita listar la herramienta.

En la ruta **native**, la función de ejemplo genera la conversación internamente y devuelve la respuesta de `RUN_TEAM`. Si el proyecto necesita acreditar el aislamiento, debe poder relacionar cada llamada con su ejecución mediante una traza privada y autorizada. Si esa correlación falta, deja el resultado sin verificar. Nunca atribuyas al usuario la última ejecución por orden de llegada o cercanía horaria.

Usa un archivo JSON privado generado a partir de las comprobaciones del proyecto. Cada clave `owner` y `peer` contiene `visible` (booleano), `status` (succeeded), `count` (entero), `execution_hash` (SHA-256 en hexadecimal minúsculo de la ejecución concreta), `history_verified` (booleano), `same_session_after_revoke` (booleano para la misma identidad y credencial) y `after_revoke` (denied). La clave `outsider` contiene solo `visible` (false) y `status` (denied). Evita datos, tokens, URL, preguntas o identificadores en claro. Mantén también las huellas en privado.

```powershell
Get-Content -Raw -LiteralPath $evidencia | python -B $comprobador
```

`$comprobador` apunta a [check_isolation.py](../scripts/check_isolation.py). El programa comprueba la coherencia del ensayo documentado. No contacta con la base ni acredita la procedencia del archivo. Si algún control no se puede realizar, identifica el que falta y conserva el resultado como pendiente.
