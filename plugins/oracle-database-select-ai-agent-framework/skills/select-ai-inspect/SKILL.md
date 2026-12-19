---
name: select-ai-inspect
description: Inspecciona en modo de lectura un equipo Oracle Select AI Agent y prepara un experimento sobre sus instrucciones Markdown, permisos y fuentes.
---

# Inspección

Usa el adaptador y entorno ya autorizados del proyecto. Confirma el destino de desarrollo, el workspace, el actor de prueba y su ámbito visible antes de consultar el catálogo. Distingue inspección local, consulta a la base, ejecución con el modelo y publicación. Cada una tiene distinto alcance. No obtengas contraseñas de la interfaz. Conserva el proveedor, límites y mecanismos de consentimiento del proyecto.

1. Ejecuta [project.py](../select-ai-eval/scripts/project.py) con `inventory --root RUTA`, o usa [catalog(cursor)](../select-ai-eval/scripts/oracle_adapter.py) en el esquema propietario para obtener nombres y estados. Desde la entrada usada por la aplicación, sigue la llamada hasta el equipo real. Recupera el nombre y estado del equipo, orden y dependencias de sus asignaciones, agente y perfil, tareas, herramientas y funciones. En Oracle contrasta el catálogo `USER_AI_AGENT_*` con la configuración efectiva del proyecto. No exportes atributos privados del proveedor.
2. Lee de forma independiente el **rol**, la **instrucción de la tarea**, las **instrucciones de las herramientas** y el **proceso del equipo**. No asumas que editar el último mensaje modifica el contenido devuelto por una función. Anota si la aplicación devuelve una referencia verificada, un resultado SQL, una respuesta RAG o prosa libre.
3. Guarda localmente el texto exacto de origen y de propuesta. Conserva marcadores, formato Markdown, límite de longitud y nombres de argumentos. Compara con las definiciones de instalación y detecta personalizaciones del administrador. No uses una versión de fábrica para reemplazar un texto modificado.
4. Identifica el corpus realmente autorizado, el modelo de embeddings y su versión, el corte, máximo de pasajes, fragmentación, idioma y controles de acceso. Obtén huellas con orden estable del corpus, vectores y configuración. No incluyas contenido privado en el paquete, telemetría ni informes compartidos.
5. Formula una sola hipótesis medible y congela casos, particiones y rúbrica antes del ensayo. Si cambian juntos rol, tarea y herramienta, el efecto se atribuye al conjunto. Para aislar la causa, compara una sola pieza por ensayo posterior.

Entrega el inventario mínimo sin secretos y los cambios propuestos. Para ejecutar, usa la habilidad `select-ai-eval` del mismo plugin.
