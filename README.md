# FocusFlow

Planificador de tareas que aprende cuánto tardan de verdad las tareas, arma la agenda dentro del tiempo libre y la rehace cuando algo se demora, explicando qué cambió.

Proyecto final de Introducción a los Sistemas Inteligentes (UNAL).

**Equipo:** Alvaro Camilo Torres Rodriguez (estimador y evaluación), Juan David Cardenas Galvis (planificador e interfaz), Juan David Chacon Munoz (agente y backend).

> **Sobre los datos:** el proyecto no se ha validado con usuarios reales. Las evaluaciones usan datos sintéticos y el perfil de la demo, "Alex", es ficticio.

## Qué hace

1. Registras tus bloques de tiempo libre.
2. Registras tareas: nombre, tipo, plazo, prioridad y cuánto crees que tardarás.
3. El **estimador** predice la duración combinando tu estimación con tu historial de ese tipo.
4. El **planificador** ubica las tareas en tus bloques y marca las que están en riesgo.
5. Al terminar una tarea, el **agente** guarda lo que tardó, aprende, replanifica y explica.

La interfaz tiene seis pantallas: Hoy, Asistente, Nueva tarea, Bloques libres, Agenda y Replanificación.

## Cómo funciona

```
Interfaz (React) ──> API (FastAPI) ──┬── Estimador
                                     ├── Planificador (CP-SAT)
                                     ├── Asistente (opcional, con modelo de lenguaje)
                                     └── SQLite
```

### Estimador (`estimador.py`)

Mantiene por cada tipo (`programacion`, `lectura`, `taller`, `estudio_parcial`) la media, la dispersión (método de Welford) y el número de observaciones.

```
duración prevista = w * media_del_tipo + (1 - w) * tu_estimación      w = n / (n + 5)
```

Sin historial, la predicción es tu estimación; con más datos pesa más lo aprendido. Es una mezcla ponderada de inspiración bayesiana, no un cálculo de distribución posterior. La confianza (baja, media, alta) depende de la cantidad de datos y de su variación.

Vive en memoria y se reconstruye desde la tabla `registros` cada vez que arranca el backend.

### Planificador (`planificador.py`)

Problema de restricciones resuelto con OR-Tools CP-SAT:

- Cada tarea va entera en un bloque libre, sin solaparse, con 15 minutos de descanso.
- Los plazos son blandos: si no alcanza el tiempo, entrega la mejor agenda que encuentra y marca lo que queda en riesgo.
- Prioriza, en orden: dejar fuera la menor prioridad posible, reducir el atraso ponderado y dar margen a la tarea más justa.
- **Mayor número de prioridad significa más importante.**
- Una tarea está en riesgo si le quedan menos de 30 minutos de margen, va tarde o no cabe.

Detalle: [`docs/planificador.md`](docs/planificador.md).

### Agente (`main.py`, `explicacion.py`)

Al llamar `POST /tareas/{id}/terminar`:

1. **Percibe** la duración real y la guarda.
2. **Actualiza** el estimador.
3. **Recalcula** las duraciones de las tareas pendientes.
4. **Decide** una agenda nueva desde la hora en que terminaste.
5. **Explica** los cambios con plantillas, sin modelo de lenguaje.

Descripción PEAS: el **entorno** son las tareas y el tiempo libre; los **sensores**, los eventos de fin de tarea; los **actuadores**, la agenda y la explicación; la **medida de desempeño**, las tareas entregadas a tiempo y el error de estimación.

### Asistente (`asistente.py`)

Opcional. Convierte una frase en una tarea y ofrece un chat que consulta tus datos y propone cambios que tú confirmas. Las duraciones y horarios los siguen calculando el estimador y el planificador. Detalle: [`docs/asistente.md`](docs/asistente.md).

## Requisitos

- Python 3.9 o superior (probado con 3.13)
- Node.js 20.19 o superior en la rama 20, o 22.12 en adelante
- Git

## Instalación (Windows, PowerShell)

```powershell
git clone https://github.com/Juan1747/FocusFlowInteligentes.git
cd FocusFlowInteligentes
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
cd frontend
npm install
cd ..
```

En Linux o macOS usa `venv/bin/python` en lugar de `.\venv\Scripts\python.exe`.

## Ejecución

Se necesitan dos terminales abiertas a la vez.

**Terminal 1, backend** (en la raíz del proyecto):

```powershell
.\venv\Scripts\python.exe -m uvicorn main:app
```

**Terminal 2, interfaz:**

```powershell
cd frontend
npm run dev
```

| Qué | Dirección |
|---|---|
| Aplicación | http://localhost:5173 |
| Documentación de la API | http://127.0.0.1:8000/docs |

La base `focusflow.db` se crea sola. Para apagar, `Ctrl+C` en cada terminal. Si PowerShell bloquea `npm`, usa `npm.cmd`.

## Demo con datos ficticios

Crea `focusflow_demo.db` con historial, tareas y bloques de "Alex", sin tocar `focusflow.db`. Ejecútalo **con el backend apagado** y con una hora próxima y temprana, para que los plazos de hoy no crucen la medianoche.

Terminal 1:

```powershell
.\venv\Scripts\python.exe datos_demo.py --desde 14:00
$env:FOCUSFLOW_DB="focusflow_demo.db"
.\venv\Scripts\python.exe -m uvicorn main:app
```

Terminal 2:

```powershell
cd frontend
$env:VITE_PERFIL_DEMO="Alex"
npm run dev
```

Recorrido:

1. **Hoy:** el taller que Alex estima en 1 h aparece con 1 h 26 min previstos y poco margen.
2. **Terminar** el taller: inicio 14:00 (la hora de `--desde`) y fin 16:52.
3. **Replanificación:** muestra qué se movió y qué tarea entró en riesgo.

`$env:FOCUSFLOW_DB` dura mientras esa terminal siga abierta. Para volver a tu base: `Remove-Item Env:FOCUSFLOW_DB`.

Hay además una demo por consola, `demo.py`, que se ejecuta con el backend encendido. Crea tareas y registros en la base activa, así que no la uses sobre datos que quieras conservar.

## Configurar el asistente (opcional)

Define una opción en la terminal del backend antes de arrancarlo:

| Proveedor | Configuración |
|---|---|
| Gemini (tiene plan gratuito) | `$env:GEMINI_API_KEY="tu-clave"` |
| Claude | `$env:ANTHROPIC_API_KEY="tu-clave"` |
| Ollama (local) | instalar Ollama y ejecutar `ollama pull qwen2.5:3b` |
| Ninguno | las frases se interpretan con reglas; no hay chat |

`GET /asistente/estado` indica cuál se está usando. Con un proveedor externo, lo que escribas y los datos consultados salen de tu computador. No guardes claves en el repositorio.

## API

| Método y ruta | Para qué |
|---|---|
| `POST /tareas`, `GET /tareas` | Crear y listar tareas |
| `GET /tareas/{id}`, `PATCH /tareas/{id}` | Consultar y editar |
| `POST /tareas/{id}/terminar` | Registrar duración real y replanificar |
| `POST /bloques-libres`, `GET /bloques-libres` | Guardar y listar tiempo libre (guardar un día lo reemplaza) |
| `POST /estimar` | Predecir una duración |
| `POST /estimador/actualizar` | Enseñar una duración sin guardarla (se pierde al reiniciar) |
| `POST /planificar` | Calcular una agenda |
| `POST /interpretar`, `POST /asistente`, `GET /asistente/estado` | Asistente |

Los esquemas de entrada y salida están en [`schemas.py`](schemas.py).

## Pruebas

Desde la raíz:

```powershell
.\venv\Scripts\python.exe prueba_estimador.py
.\venv\Scripts\python.exe prueba_persistencia.py
.\venv\Scripts\python.exe prueba_planificador.py
.\venv\Scripts\python.exe prueba_asistente.py
```

Las pruebas del asistente no llaman a ningún modelo real.

## Evaluación

Ambas comparan contra una línea base y usan datos generados.

| Componente | Línea base | Resultado | Reporte |
|---|---|---|---|
| Estimador | La estimación del usuario sin aprender | Error absoluto medio 21 % menor (18,0 frente a 22,7 min) | [`docs/evaluacion_estimador.md`](docs/evaluacion_estimador.md) |
| Planificador | Ordenar por plazo (EDF) | En 150 escenarios: mejor en 124, igual en 26, peor en 0 | [`docs/evaluacion_planificador.md`](docs/evaluacion_planificador.md) |

```powershell
.\venv\Scripts\python.exe evaluacion_estimador.py
.\venv\Scripts\python.exe evaluacion_planificador.py
.\venv\Scripts\python.exe grafica_evaluacion.py   # docs/grafica_estimador.svg
```

En el estimador, "a tiempo" significa que la predicción queda a ±20 % de la duración real, no que se cumpla un plazo.

## Estructura

| Archivo o carpeta | Contenido |
|---|---|
| `main.py` | API y ciclo del agente |
| `schemas.py`, `models.py`, `database.py` | Contrato, tablas (`tareas`, `bloques_libres`, `registros`) y conexión |
| `estimador.py` | Estimador por tipo de tarea |
| `planificador.py`, `planificador_lineas_base.py` | Planificador y métodos de comparación |
| `explicacion.py` | Texto que explica la replanificación |
| `asistente.py` | Lenguaje natural y chat |
| `generador_sintetico.py`, `evaluacion_*.py` | Datos sintéticos y evaluaciones |
| `datos_demo.py`, `demo.py` | Demos |
| `prueba_*.py` | Pruebas |
| `frontend/` | Interfaz en React y Vite |
| `docs/` | Documentación técnica, límites y guion |

## Límites conocidos

- Sin validación con usuarios ni datos reales.
- El estimador aprende un promedio por tipo: predice mal tareas mucho más cortas o largas de lo habitual.
- El margen de incertidumbre no se suma a la duración planificada.
- Una tarea no se parte entre bloques.
- Un solo usuario y sin autenticación; es para uso local.
- No hay límite de replanificaciones ni modelado de la energía según la hora.

La lista completa, con mitigaciones, está en [`docs/limites-y-riesgos.md`](docs/limites-y-riesgos.md).
