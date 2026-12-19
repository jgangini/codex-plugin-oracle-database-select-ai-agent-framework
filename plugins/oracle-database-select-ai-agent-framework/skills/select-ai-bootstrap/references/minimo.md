# Prueba mínima con un perfil existente

Comprueba el perfil y la herramienta con el propietario. Verifica que los cuatro nombres sean de tu espacio de ensayo, los tres nuevos estén libres y que la herramienta sea de solo lectura. Escoge un modelo disponible en la región con capacidad para respetar el contrato de esa herramienta. Con un perfil existente no registres una clave OCI adicional. Para un perfil nuevo usa los parámetros aprobados de [CREATE_PROFILE](https://docs.oracle.com/en-us/iaas/autonomous-database-serverless/doc/dbms-cloud-ai-package.html).

Ejemplo para un cliente Oracle con variables enlazadas y autorización de creación. La tarea y el rol provienen de archivos revisados en el proyecto. Incluye `{query}` en la tarea. La copia se crea en el esquema de desarrollo. El cliente debe registrar cada creación correcta antes de pasar a la siguiente.

```sql
begin
  dbms_cloud_ai_agent.create_agent(
    agent_name => :agent_name,
    attributes => json_object('profile_name' value :profile_name, 'role' value :role_text));
end;
/
begin
  dbms_cloud_ai_agent.create_task(
    task_name => :task_name,
    attributes => json_object('instruction' value :task_text, 'tools' value json_array(:tool_name)));
end;
/
begin
  dbms_cloud_ai_agent.create_team(
    team_name => :team_name,
    attributes => json_object('process' value 'sequential',
        'agents' value json_array(json_object('name' value :agent_name,'task' value :task_name))));
end;
/
```

Relee el catálogo y coteja las asignaciones antes de inferir. Ante fallos o al cerrar el ensayo, retira únicamente los objetos cuya creación quedó confirmada, en orden equipo, tarea y agente. Conserva perfil y herramienta compartidos. [Contrato de Oracle](https://docs.oracle.com/en-us/iaas/autonomous-database-serverless/doc/dbms-cloud-ai-agent-package.html).
