# Evaluación del estimador contra la línea base

Generado con `python evaluacion_estimador.py --guardar`. Split temporal 70 % entrenamiento / 30 % prueba, 200 tareas por perfil, margen "a tiempo" ±20 %.

| Perfil | MAE estimador (min) | MAE línea base (min) | Mejora | A tiempo estimador | A tiempo línea base |
|---|---:|---:|---:|---:|---:|
| subestima_programacion | 16.9 | 24.1 | 30 % menos | 65 % | 55 % |
| rinde_menos_de_noche | 19.3 | 22.7 | 15 % menos | 68 % | 60 % |
| estima_bien_con_ruido | 17.8 | 21.4 | 17 % menos | 70 % | 63 % |
| **Global** | **18.0** | **22.7** | **21 % menos** | **68 %** | **59 %** |

- El estimador entrena solo con el tramo de entrenamiento y se mide sobre el de prueba, que no vio (US-A6). La línea base no entrena: usa la estimación cruda del usuario sobre el mismo tramo de prueba.
- Los datos son sintéticos (US-A4), con sesgos de estimación conocidos. Complementan los registros reales (US-D2); no los reemplazan.
- MAE = error absoluto medio en minutos (más bajo, mejor). "A tiempo" = predicción dentro de ±20 % de la duración real.

## Desglose por tipo — perfil que subestima programación

El promedio global diluye el efecto porque mezcla tipos con y sin sesgo. Separando por tipo se ve dónde el aprendizaje realmente corrige:

| Tipo | MAE estimador (min) | MAE línea base (min) | Mejora |
|---|---:|---:|---:|
| estudio_parcial | 12.8 | 14.1 | 10 % menos |
| lectura | 7.2 | 8.2 | 12 % menos |
| programacion | 24.2 | 59.2 | 59 % menos |
| taller | 19.7 | 18.4 | -7 % menos |

En `programacion`, donde el usuario estima ~60 % de lo real, el estimador corrige el grueso del sesgo. En los tipos donde el usuario ya estima bien, apenas cambia, y en alguno puede quedar marginalmente por debajo: cuando no hay sesgo que corregir, mezclar la estimación del usuario con una media aprendida que aún tiene ruido de muestra no aporta y puede añadir algo de error. Es un límite conocido del método (ver US-D3), no un fallo: el estimador gana donde hay algo que aprender y es casi neutro donde no.
