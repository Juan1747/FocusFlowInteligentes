# Evaluación del estimador contra la línea base

Generado con `python evaluacion_estimador.py --guardar`. Split temporal 70 % entrenamiento / 30 % prueba, 200 tareas por perfil, margen "a tiempo" ±20 %.

| Perfil | MAE estimador (min) | MAE línea base (min) | Mejora | A tiempo estimador | A tiempo línea base |
|---|---:|---:|---:|---:|---:|
| subestima_programacion | 7.7 | 24.1 | 68 % menos | 100 % | 55 % |
| rinde_menos_de_noche | 21.8 | 22.7 | 4 % menos | 63 % | 60 % |
| estima_bien_con_ruido | 22.5 | 21.4 | -5 % menos | 58 % | 63 % |
| **Global** | **17.3** | **22.7** | **24 % menos** | **74 %** | **59 %** |

- El estimador entrena solo con el tramo de entrenamiento y se mide sobre el de prueba, que no vio (US-A6). La línea base no entrena: usa la estimación cruda del usuario sobre el mismo tramo de prueba.
- Los datos son sintéticos (US-A4), con sesgos de estimación conocidos. Complementan los registros reales (US-D2); no los reemplazan.
- MAE = error absoluto medio en minutos (más bajo, mejor). "A tiempo" = predicción dentro de ±20 % de la duración real.

## Desglose por tipo — perfil que subestima programación

El promedio global diluye el efecto porque mezcla tipos con y sin sesgo. Separando por tipo se ve dónde el aprendizaje realmente corrige:

| Tipo | MAE estimador (min) | MAE línea base (min) | Mejora |
|---|---:|---:|---:|
| estudio_parcial | 7.8 | 14.1 | 45 % menos |
| lectura | 2.3 | 8.2 | 72 % menos |
| programacion | 10.6 | 59.2 | 82 % menos |
| taller | 7.5 | 18.4 | 59 % menos |

En `programacion`, donde el usuario estima ~60 % de lo real, el estimador corrige el grueso del sesgo. En los tipos donde el usuario ya estima bien, la corrección es pequeña: el estimador aplica el sesgo general del usuario hasta que el tipo acumula datos propios. Cuando no hay sesgo que corregir, el estimador queda casi neutro (ver US-D3).
