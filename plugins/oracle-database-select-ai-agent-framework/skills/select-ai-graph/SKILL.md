---
name: select-ai-graph
description: Diagnostica Property Graph y GraphRAG en Oracle Database. Compara la selección de documentos y páginas con las fuentes permitidas y verifica las citas del agente.
---

# Comprobar el grafo

Usa [project.py](../select-ai-eval/scripts/project.py) con `graphs --root RUTA` o [graphs(cursor)](../select-ai-eval/scripts/oracle_adapter.py) en el esquema propietario. Revisa nombres y estado de objetos. La mera existencia del grafo no valida su contenido.

1. Identifica en el proyecto las etiquetas, claves, aristas y vistas autorizadas. Revisa la vigencia de versiones, generaciones y permisos con el actor de prueba. No asumas que dos documentos con la misma plantilla están relacionados por un hecho.
2. Para una pregunta conocida coteja el conjunto visible, los primeros pasajes, sus rangos de páginas y la expansión por aristas. Separa las respuestas por nombre literal, búsqueda de contenido y filtros estructurados. Compara con la misma configuración de índice y modelo. Un resultado vacío no debe convertirse en una búsqueda sin restricciones.
3. Verifica que toda página citada pertenezca a la versión seleccionada y que las claves de la respuesta las resuelva el servidor. En comparaciones exige evidencia de cada documento. En búsquedas singulares descarta las respuestas que mezclen sujetos de archivos distintos. Controla permisos antes y después de invocar al lector.
4. Prueba casos sin evidencia, permisos revocados y una página que continúa en otra. Si no hay entorno para un control, registra la limitación. Mantén los datos sensibles en el proyecto.
5. Devuelve cantidades, etapa del fallo y casos reproducibles. Para medir cambios usa `select-ai-eval` y para ajustar instrucciones usa `select-ai-improve`. No reconstruyas índices ni cambies permisos durante un diagnóstico.
