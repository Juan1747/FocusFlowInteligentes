# Límites y riesgos (US-D3)

| Límite o riesgo | Mitigación actual o propuesta |
|---|---|
| No se identificó un usuario real (US-D1) ni se recogieron registros reales (US-D2). "Alex" es ficticio | Se declara. Siguiente paso: entrevista y varias semanas de registro con consentimiento |
| La evaluación usa solo datos sintéticos con sesgos que definimos nosotros | Muestra que el método corrige sesgos conocidos, no que los usuarios los tengan. Repetir con datos reales |
| Con pocos datos la predicción casi no aprende | Pesa más la estimación del usuario (w = n/(n+5)) y se muestra la confianza |
| Aprende un promedio por tipo, sin considerar el tamaño de la tarea | Usar la historia solo como corrección proporcional (real/estimado): propuesta, no implementada |
| Donde no hay sesgo puede ser peor que la estimación del usuario (taller en un perfil: 7 % peor) | Se reporta por tipo, no solo el promedio |
| Comportamiento irregular o que cambia con el tiempo: la media pondera igual lo viejo y lo nuevo | Ventana u olvido exponencial: propuesta |
| El margen de incertidumbre no se suma a la duración que se planifica | Se muestra la confianza y se marca riesgo con menos de 30 min de margen |
| Replanificación excesiva puede molestar | Solo ocurre al terminar una tarea. Límite diario (US-B7) no implementado |
| Una tarea no se parte entre bloques | El usuario la divide |
| No modela la energía según la hora | Trabajo futuro |
| Un solo usuario y sin autenticación | Uso local; no desplegar así |
| Podría usarse para vigilar los tiempos de otra persona | Pensado para autogestión, datos locales; no añadir vistas para terceros |
| El chat usa un modelo externo que puede recibir tus datos | Es opcional; la app funciona sin él o con un modelo local |
