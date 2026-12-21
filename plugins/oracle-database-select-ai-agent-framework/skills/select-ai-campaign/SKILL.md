---
name: select-ai-campaign
description: Ejecuta un piloto con presupuesto y decide si ampliar la A/B. Usa esta habilidad para probar primero los fallos y decidir si procede el ensayo completo.
---

# Campañas de Select AI

Usa el [contrato ejecutable](../select-ai-eval/references/workflow.md) y [workflow.py](../select-ai-eval/scripts/workflow.py). Antes de invocar, verifica con el usuario el alcance autorizado, el proveedor y los límites aplicables. Usa una hipótesis concreta y congela las revisiones con [prompts](../select-ai-prompts/SKILL.md). Separa una modificación por comparación.

1. Identifica los fallos anteriores con [aprendizaje](../select-ai-learning/SKILL.md). Comprueba el corpus completo y elige controles ajenos al ajuste.
2. Crea los equipos mediante [sandbox](../select-ai-sandbox/SKILL.md) y verifica cada revisión. Mantén los datos y respuestas en el proyecto.
3. Ejecuta el piloto. Elige `stage="full"` solo con autorización para ampliar. Aun así, el programa exige superar el piloto antes de enviar la primera pregunta del conjunto completo. Por defecto se exige ganar aciertos. Para comparar tiempos con precisión conservada, consulta [comparar modelos](../select-ai-benchmark/SKILL.md). Activa `stop_on_regression=True` para cortar la fase completa ante la primera regresión.
4. Si hay interrupción, detén los trabajadores anteriores y concilia antes de invocar. Usa los mismos parámetros y directorio. Con contexto distinto conserva el ensayo y registra uno nuevo únicamente cuando esté autorizado.
5. Registra las pérdidas por error junto con los pares puntuables y confirma el retiro de recursos en Oracle. La campaña no modifica el equipo activo.
