# Conexión

La identidad OCI, la identidad de la base y el perfil del modelo cumplen funciones diferentes.

- Para proyectos que llaman a OCI con una clave de firma, usa el archivo privado `.oci/config`, su perfil e identifica la clave mediante `key_file`. Puede apuntar a `.oci/key.pem` o a una ruta privada preexistente. Usa una ruta absoluta cuando la herramienta de OCI lo requiera. En `.select-ai/config.json` asigna a `oci_profile` el nombre real de la sección. El validador comprueba campos y presencia local de la clave. No prueba la firma ni valida permisos remotos.
- Si solo consumes Select AI desde Oracle Database con un perfil existente, deja `oci_profile` en null. No copies una clave del operador al esquema ni la incluyas en scripts.
- Para el cliente Thin inyecta `DB_USER`, `DB_PASSWORD` y `DB_DSN` desde el gestor de credenciales. Usa la cadena TLS que entrega el servicio. Para mTLS configura `wallet` con el directorio privado bajo el proyecto, por ejemplo `.oci/wallet`, con los archivos de conexión y el material PEM del wallet. Usa el alias del servicio como DSN y suministra `DB_WALLET_PASSWORD` por el mecanismo protegido cuando haga falta. Evita mezclar la clave OCI y la del wallet. Mantén las comprobaciones de certificados del controlador.
- En sistemas con sesión de aplicación o credenciales efímeras, inyecta el cursor autorizado en [el adaptador](../../select-ai-eval/scripts/oracle_adapter.py). No suplantes un actor ni uses una conexión administrativa para ampliar el conjunto visible.
- Solicita los archivos faltantes por su ubicación segura. No pegues secretos en el chat, la línea de comandos, los informes o el repositorio. Si Git ya rastrea material privado, detén la publicación y aplica el procedimiento del propietario.

[Conexiones de python-oracledb](https://python-oracledb.readthedocs.io/en/latest/user_guide/connection_handling.html) · [Perfiles de Oracle Select AI](https://docs.oracle.com/en-us/iaas/autonomous-database-serverless/doc/dbms-cloud-ai-package.html)
