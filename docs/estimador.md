# Estimador adaptativo — módulo de Alvaro

Documentación del módulo **Estimador** de FocusFlow (historias US-A1 a US-A8).
Pensada para que cualquiera del equipo pueda entenderlo, defenderlo ante el jurado
y conectarlo con el backend sin leer todo el código.

- **Archivos:** `estimador.py` (lógica) y `prueba_estimador.py` (evidencia).
- **Dependencias:** ninguna externa para la lógica. Solo la biblioteca estándar
  (`math`, `dataclasses`). Pydantic/FastAPI solo hacen falta si se usa el adaptador
  al contrato, y se importan de forma perezosa.

---

## 1. Qué hace y por qué

El estimador aprende **el sesgo del usuario**: cuántas veces más (o menos) le toman
de verdad las tareas de cada tipo frente a lo que estima. Luego aplica ese sesgo a
la estimación de cada tarea nueva. Así corrige a alguien que siempre subestima
programación sin olvidar que una tarea grande es grande y una pequeña es pequeña.

No devuelve un número aprendido pelado: mezcla **lo que el usuario estima** con
**lo que la historia ha enseñado**, dándole más peso a la historia a medida que hay
más datos, para no sobre-confiar en pocos registros.

### La fórmula de predicción (US-A3)

```
d_hat = e * exp(w * r_tipo + (1 - w) * r_general)

r_tipo    = media de log(real / estimado) en las tareas terminadas de ese tipo
r_general = w_g * (media de log(real / estimado) en TODAS las tareas)
w         = n / (n + k)        w_g = N / (N + k)
```

| Símbolo | Significado |
|---|---|
| `e` | estimación del usuario para esta tarea (minutos) |
| `r_tipo` | sesgo aprendido del tipo, en logaritmo (0 = acierta; log 1,5 = tarda 1,5 veces más) |
| `r_general` | sesgo general del usuario, encogido hacia 0 si hay pocos datos |
| `n`, `N` | tareas terminadas de ese tipo, y en total |
| `k` | constante de suavizado (por defecto `5`) |

- Sin ningún dato → `exp(0) = 1` → la predicción **es** la estimación del usuario.
- Tipo nuevo, pero el usuario ya tiene historia → se usa su sesgo general.
- Tipo con mucha historia → `w → 1` → se usa el sesgo propio de ese tipo.

Se usa el logaritmo para que pasarse al doble (×2) y quedarse en la mitad (×0,5) se
compensen, y para que el error se mida en proporción al tamaño de la tarea.

### Por qué el sesgo y no la duración media del tipo

La primera versión predecía `w * media_del_tipo + (1 - w) * e`. Funcionaba cuando
todas las tareas de un tipo duran parecido, pero un taller puede ser de 30 minutos y
otro de 3 horas: la media del tipo empuja todos hacia el mismo número y descarta lo
que el usuario sabe del tamaño de esa tarea.

### Actualización incremental (US-A2) — método de Welford

Al terminar una tarea con duración real `d` y estimación `e`, se actualizan media y
varianza de `x = log(d / e)` en una sola pasada, para el tipo y para el total:

```
n  <- n + 1
mu <- mu + (x - mu) / n
M2 <- M2 + (x - mu_viejo) * (x - mu_nuevo)
varianza = M2 / (n - 1)
```

También se lleva la duración media del tipo, solo porque la reporta
`/estimador/actualizar`; no se usa para predecir.

### Nivel de confianza (US-A7)

Lo que importa es cuánto varía el **sesgo** de una tarea a otra: si el usuario se
equivoca siempre en la misma proporción, la predicción es fiable aunque las tareas
sean de tamaños distintos. La desviación de `log(real / estimado)` se lee como un
error relativo (0,25 ≈ ±25 %).

| Condición | Confianza |
|---|---|
| `n < 3` tareas del tipo | `baja` |
| desviación del sesgo > 0.5 | `baja` |
| desviación > 0.25, **o** `n < 8` | `media` |
| resto (`n ≥ 8` y sesgo estable) | `alta` |

La incertidumbre en minutos es `d_hat × desviación del sesgo` (la del tipo, o la
general si el tipo tiene menos de 2 datos).

---


## 2. API del módulo

### Clase `Estimador`

```python
from estimador import Estimador

est = Estimador(k=5)                      # k opcional, por defecto 5

est.actualizar("programacion", 180, 90)    # real 180, había estimado 90 (US-A2)
pred = est.predecir("programacion", 90)    # predice la próxima (US-A3)

pred.duracion_esperada_min   # float, la predicción d_hat
pred.incertidumbre_min       # float, error típico esperado en minutos
pred.confianza               # "alta" | "media" | "baja" (US-A7)
pred.n_observaciones         # cuántos datos respaldan la predicción
pred.peso_historia           # el w usado (solo para depurar/explicar)

est.tipos_conocidos()        # tipos con al menos una observación
```

| Método | Para qué | Historia |
|---|---|---|
| `actualizar(tipo, duracion_real, estimacion_usuario)` | registra una tarea terminada y aprende el sesgo; sin `estimacion_usuario` solo actualiza la duración media | US-A2 |
| `predecir(tipo, estimacion_usuario)` | aplica el sesgo aprendido a la estimación del usuario | US-A3 |
| `tipos_conocidos()` | lista los tipos ya observados | US-A1 |

Ambos métodos validan que los minutos sean `> 0` y lanzan `ValueError` si no.

### Estructuras de datos

- **`Acumulador`** — media y varianza incrementales (Welford).
- **`EstadoTipo`** — lo aprendido de un tipo: `sesgo` (acumulador de
  `log(real / estimado)`) y `duracion` (acumulador de minutos reales). Expone `n`,
  `media`, `desviacion` (de la duración) y `razon` (`exp` del sesgo medio).
- **`Prediccion`** — resultado de `predecir`, con los campos de arriba.

---

## 3. Compatibilidad con el backend (contrato US-C1)

El backend **no** usa la clase directamente: habla con el contrato de `schemas.py`,
donde **todos los minutos son enteros**. `estimador.py` trae dos funciones adaptadoras
que devuelven exactamente los objetos Pydantic del contrato, redondeando a `int`.

> Importante: Pydantic v2 **rechaza** un `float` en un campo `int` (`142.7` da
> `ValidationError`). Por eso el redondeo va en el adaptador, no es opcional.

### Cómo reemplazar los mocks de `main.py`

`main.py` ya usa el estimador real así:

```python
from estimador import Estimador, estimar_contrato, actualizar_contrato

estimador = Estimador()   # estado en memoria; persistir si se requiere

@app.post("/estimar", response_model=schemas.EstimarResponse)
def estimar(payload: schemas.EstimarRequest):
    return estimar_contrato(estimador, payload)

@app.post("/estimador/actualizar", response_model=schemas.ActualizarEstimadorResponse)
def actualizar_estimador(payload: schemas.ActualizarEstimadorRequest):
    return actualizar_contrato(estimador, payload)
```

`/estimador/actualizar` acepta un campo opcional `estimacion_usuario_min`. El loop
del agente (`/tareas/{id}/terminar`) lo envía con la estimación original de la tarea,
y al arrancar el backend reconstruye lo aprendido desde la tabla `registros`, que
guarda ambos datos. Sin ese campo el estimador no puede aprender el sesgo.

### Mapa de nombres (interno → contrato)

| Interno (`Estimador`) | Contrato (`schemas.py`) |
|---|---|
| `Prediccion.duracion_esperada_min` (float) | `EstimarResponse.duracion_esperada_min` (int) |
| `Prediccion.incertidumbre_min` (float) | `EstimarResponse.incertidumbre_min` (int) |
| `EstadoTipo.media` (float, duración media) | `ActualizarEstimadorResponse.media_min` (int) |
| `EstadoTipo.desviacion` (float, de la duración) | `ActualizarEstimadorResponse.incertidumbre_min` (int) |
| `EstadoTipo.n` | `*.n_observaciones` |

---

## 4. Cómo correr la evidencia

```bash
python prueba_estimador.py
```

Simula un usuario que subestima "programación" (dice 90 min, real ~160) y mete 20
observaciones. Muestra en una tabla cómo la predicción migra de 90 hacia la duración
real, y al final compara el error del estimador contra la **línea base** (usar la
estimación cruda del usuario). Tiene `assert`s que fallan si el estimador deja de
aprender, así que sirve de prueba automática además de demo.

---

## 5. Preguntas del jurado

**¿Por qué bayesiano y no un promedio simple?**
Un promedio da un número; esto da un número **y su incertidumbre**. La incertidumbre
alimenta el indicador de confianza y permite al planificador reservar más holgura en
tipos que conoce poco. Arrancamos con el prior del usuario y lo corregimos con
evidencia, ponderando por cantidad de datos, en vez de confiar ciegamente en pocos
registros.

**¿Por qué aprender el sesgo y no la duración media del tipo?**
Porque las tareas de un mismo tipo no miden lo mismo. Si un taller es de 30 minutos
y otro de 3 horas, promediarlos da un número que no sirve para ninguno. Lo que sí se
repite es cómo se equivoca el usuario: "los talleres me toman 1,5 veces lo que creo".

**¿Por qué no una regresión sobre features de la tarea?**
Con los datos de tres personas en dos semanas y media no hay con qué ajustar una
regresión sin sobreajustar. El modelo por tipo es honesto con la cantidad de datos
que tenemos.

---

## 6. Evaluación y datos sintéticos (US-A4, US-A5, US-A6)

Dos archivos más completan el módulo:

- **`generador_sintetico.py` (US-A4)** — tres perfiles de usuario con sesgos de
  estimación conocidos: `subestima_programacion` (estima ~60 % de lo real en
  programación), `rinde_menos_de_noche` (no ajusta por la hora) y
  `estima_bien_con_ruido` (acierta en promedio, mucha varianza). Genera tareas con
  `tipo`, `estimacion_usuario` y `duracion_real`, reproducibles por semilla.
  Complementan los datos reales (US-D2), no los reemplazan.

- **`evaluacion_estimador.py` (US-A5, US-A6)** — compara el estimador contra la
  línea base (estimación cruda del usuario) con **split temporal** 70/30: el
  estimador aprende solo del tramo de entrenamiento y se mide sobre el de prueba,
  que no vio. Métricas: MAE (error absoluto medio en minutos) y % de tareas "a
  tiempo" (predicción dentro de ±20 % de lo real).

```bash
python generador_sintetico.py              # vistazo a los tres perfiles
python evaluacion_estimador.py             # reporte en consola
python evaluacion_estimador.py --guardar   # además escribe docs/evaluacion_estimador.md
```

Resultado actual (ver [`evaluacion_estimador.md`](evaluacion_estimador.md)): el
estimador reduce el MAE un **24 % global** frente a la línea base, y hasta **82 %**
en programación, donde el sesgo del usuario es fuerte. Donde el usuario ya estima
bien, el estimador es casi neutro (límite conocido, documentado en US-D3).

Estos perfiles tienen tareas de tamaño casi fijo por tipo, lo que facilita el
aprendizaje.

### Por qué el split es temporal y no aleatorio
Los registros son una serie en el tiempo (semana 6, notebook 11). Partir al azar
mezclaría futuro con pasado y daría una evaluación optimista irreal. El split
temporal imita cómo el estimador se usa de verdad: aprende del pasado, predice el
futuro.

---

## 7. Pendientes y límites

| Historia | Estado |
|---|---|
| US-A7 | nivel de confianza calculado y expuesto por el contrato; la interfaz lo muestra por tarea |
| US-A8 | gráficas comparativas estimador vs línea base (stretch, si alcanza) |

**Límites conocidos (para US-D3):**
- Con sesgo de estimación casi nulo no hay nada que corregir: el estimador queda
  neutro (empata con la línea base), no mejora.
- No olvida: si el usuario aprende a estimar mejor con el tiempo, el estimador
  arrastra su sesgo antiguo y tarda en ajustarse. Dar más peso a las tareas
  recientes lo resolvería.
- Solo corrige un sesgo proporcional por tipo. Si el error depende de otra cosa
  (la hora, el cansancio, la materia), no lo ve.
- La evaluación se apoya en datos sintéticos mientras los reales (US-D2) se acumulan;
  eso queda dicho en el reporte.
- **Margen de incertidumbre (resuelto).** El planificador ya no recibe la duración
  esperada sino `duracion_reservada_min`, el percentil 80 (`PERCENTIL_RESERVA`):
  `reservada = esperada * exp(z_0,8 * dispersion)`, con el error modelado log-normal.
  `dispersion` es la desviación del log(real/estimado) del tipo, suavizada hacia la
  general y esta hacia `DISPERSION_INICIAL = 0,30` (un supuesto, ±30 %) con el mismo
  `k`: sin datos se reserva la estimación +29 %; con datos estables el margen se
  encoge. Con la esperada, cerca de la mitad de las tareas se pasa de su bloque (es
  la mediana); con el p80, idealmente 1 de cada 5, a cambio de reservar algo de tiempo
  de más. El margen no cubre imprevistos grandes (x2 o más): para eso está replanificar.
