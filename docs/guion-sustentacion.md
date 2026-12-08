# Guion de 4 minutos (borrador)

| Tiempo | Qué se dice y se muestra |
|---|---|
| 0:00–0:30 | Problema: estimas 1 h, tomas casi 3 h y se cae el resto. "No logramos validar con un usuario real; usamos a Alex, un perfil ficticio" |
| 0:30–2:15 | Demo: Hoy (86 min previstos frente a 1 h, tarea justa), terminar con 2 h 52 min, Replanificación y explicación |
| 2:15–3:00 | Estimador (actualización incremental y mezcla w = n/(n+5)), planificador (CSP con CP-SAT), agente (percibir, actualizar, recalcular, decidir, explicar) |
| 3:00–3:35 | Gráfica `grafica_estimador.svg`: 21 % menos error medio, datos sintéticos. Planificador: en 150 escenarios, mejor que EDF en 124, igual en 26, peor en 0 |
| 3:35–4:00 | Dos o tres límites y siguiente paso |

## Preguntas que deben poder contestar los tres
- **¿Los datos son reales?** No. Los de Alex y los de la evaluación son generados.
- **¿Por qué no un promedio?** Con pocos datos un promedio sobreconfía; mezclamos según n y reportamos dispersión.
- **¿Es bayesiano de verdad?** Es una mezcla tipo contracción (shrinkage) con k fijo, más varianza de Welford; no calculamos una distribución posterior completa.
- **¿Por qué CP-SAT y no ordenar por fecha?** EDF es la línea base: no equilibra prioridad contra plazo.
- **¿Por qué no un LLM para planificar?** No garantiza que se cumplan las restricciones.
- **¿Qué pasa al reiniciar?** El estimador se reconstruye desde la tabla `registros`.
- **¿Qué significa "a tiempo" en la evaluación del estimador?** Predicción a ±20 % de lo real, no cumplir un plazo.
