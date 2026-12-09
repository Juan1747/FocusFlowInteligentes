# FocusFlow

**Planificador de tareas que aprende cuánto tardan de verdad, organiza tu tiempo libre y rehace la agenda cuando algo se demora, explicando qué cambió.**

Proyecto final de Introducción a los Sistemas Inteligentes · Universidad Nacional de Colombia (UNAL)

## Equipo

| Integrante | Responsabilidad |
|---|---|
| Alvaro Camilo Torres Rodriguez | Estimador y evaluación |
| Juan David Cardenas Galvis | Planificador e interfaz |
| Juan David Chacon Munoz | Agente y backend |

## Contenido

- [El problema](#el-problema)
- [Funcionalidades](#funcionalidades)
- [Arquitectura](#arquitectura)
- [Componentes inteligentes](#componentes-inteligentes)
- [Datos utilizados](#datos-utilizados)
- [Resultados](#resultados)
- [Instalación y ejecución](#instalación-y-ejecución)
- [Asistente en lenguaje natural](#asistente-en-lenguaje-natural)
- [API](#api)
- [Pruebas](#pruebas)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Limitaciones y trabajo futuro](#limitaciones-y-trabajo-futuro)

## El problema

Solemos subestimar cuánto tarda una tarea. Cuando una se alarga, el resto del plan deja de servir y hay que rehacerlo a mano. FocusFlow aprende el sesgo de estimación de cada persona, reserva un tiempo más realista y replanifica automáticamente.

## Funcionalidades

| Pantalla | Qué permite |
|---|---|
| **Hoy** | Ver el día, empezar y terminar tareas, e identificar las que están en riesgo |
| **Asistente** | Consultar tus datos por chat y confirmar los cambios que propone |
| **Nueva tarea** | Registrar una tarea con formulario o en lenguaje natural, viendo cuánto tiempo se reservará |
| **Bloques libres** | Declarar el tiempo disponible de cada día |
| **Agenda** | Ver el calendario propuesto por el planificador |
| **Replanificación** | Comparar la agenda anterior con la nueva y leer la explicación |

## Arquitectura

```mermaid
flowchart LR
    UI["Interfaz<br/>React + Vite"] --> API["API y agente<br/>FastAPI"]
    API --> EST["Estimador<br/>aprendizaje incremental"]
    API --> PLAN["Planificador<br/>OR-Tools CP-SAT"]
    API --> ASIS["Asistente<br/>modelo de lenguaje (opcional)"]
    API --> DB[("SQLite")]
```

**Principio de diseño:** el modelo de lenguaje propone, el sistema decide. El modelo solo traduce entre lenguaje y datos; las duraciones las calcula el estimador, las horas el planificador, y ningún cambio del chat se aplica sin confirmación.

## Componentes inteligentes

### Agente

Cada vez que termina una tarea (`POST /tareas/{id}/terminar`):

1. **Percibe** la duración real y la guarda.
2. **Actualiza** el estimador.
3. **Recalcula** las duraciones de las tareas pendientes.
4. **Decide** una agenda nueva desde la hora de finalización.
5. **Explica** los cambios mediante plantillas, sin modelo de lenguaje.

| PEAS | Descripción |
|---|---|
| Medida de desempeño | Tareas entregadas a tiempo y error de estimación |
| Entorno | Tareas y tiempo libre del usuario |
| Actuadores | Agenda y explicación |
| Sensores | Eventos de fin de tarea, tareas y bloques registrados |

### Estimador ([`estimador.py`](estimador.py))

Aprende, por tipo de tarea (`programacion`, `lectura`, `taller`, `estudio_parcial`), cuántas veces más o menos tarda el usuario frente a lo que estima:

```
duración prevista = estimación * exp(w * r_tipo + (1 - w) * r_general)      w = n / (n + 5)
```

- `r_tipo` es la media de `log(real / estimado)` en las tareas terminadas de ese tipo.
- `r_general` es lo mismo sobre todos los tipos, atenuado cuando hay pocos datos.
- Sin historial, la predicción es la estimación del usuario.
- El planificador **reserva el percentil 80** de la duración, para que haya margen.
- La confianza (baja, media, alta) depende del número de datos y de su variación.

Es una mezcla ponderada de inspiración bayesiana, no el cálculo de una distribución posterior. El estado vive en memoria y se reconstruye desde la base al arrancar. Detalle: [`docs/estimador.md`](docs/estimador.md).

### Planificador ([`planificador.py`](planificador.py))

Problema de satisfacción y optimización de restricciones resuelto con OR-Tools CP-SAT:

- Cada tarea va entera en un bloque libre, sin solapes y con 15 minutos de descanso.
- Los plazos son blandos: si no alcanza el tiempo, entrega la mejor agenda que encuentra y marca lo que queda en riesgo.
- Prioriza, en orden: dejar fuera la menor prioridad posible, reducir el atraso ponderado y dar margen a la tarea más justa.
- Un número mayor de prioridad significa mayor importancia.
- Una tarea está en riesgo si tiene menos de 30 minutos de margen, va tarde o no cabe.

Detalle: [`docs/planificador.md`](docs/planificador.md).

## Datos utilizados

El proyecto se llenó con **datos propios del equipo y datos inventados**:

| Origen | Qué incluye | Para qué se usó |
|---|---|---|
| Equipo | Tareas propias registradas en la aplicación | Probar la aplicación durante el desarrollo |
| Equipo | Frases escritas por nosotros ([`datos/frases_interpretar.json`](datos/frases_interpretar.json)) | Ajustar y evaluar el intérprete de lenguaje natural |
| Inventados | Perfil ficticio "Alex" ([`datos_demo.py`](datos_demo.py)) | Demostración |
| Inventados | Usuarios y escenarios sintéticos ([`generador_sintetico.py`](generador_sintetico.py)) | Evaluar el estimador y el planificador |

> **Alcance:** las cifras del estimador y del planificador provienen **solo de datos sintéticos**. El proyecto no se ha validado con usuarios externos. La base local con los datos del equipo no se incluye en el repositorio.

## Resultados

| Componente | Comparado contra | Resultado | Reporte |
|---|---|---|---|
| Estimador | La estimación del usuario sin aprender | Error absoluto medio **24 % menor** (17,3 frente a 22,7 min) | [Ver](docs/evaluacion_estimador.md) |
| Planificador | Ordenar por plazo (EDF) | En 150 escenarios: **mejor en 124, igual en 26, peor en 0** | [Ver](docs/evaluacion_planificador.md) |
| Intérprete por reglas | Respuesta esperada en 30 frases no usadas para ajustarlo | **73 %** de tareas interpretadas completamente bien | [Ver](docs/evaluacion_interpretar.md) |

La mejora del estimador depende de que exista un sesgo que corregir: es del 68 % en el perfil que subestima programación, pero en el perfil que ya estima bien resulta un 5 % peor.

Para reproducirlas:

```powershell
.\venv\Scripts\python.exe evaluacion_estimador.py
.\venv\Scripts\python.exe evaluacion_planificador.py
.\venv\Scripts\python.exe evaluacion_interpretar.py
```

## Instalación y ejecución

### Requisitos

- Python 3.9 o superior (probado con 3.13)
- Node.js 20.19 o superior en la rama 20, o 22.12 en adelante
- Git

### Instalación (Windows, PowerShell)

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

### Ejecución

Se necesitan dos terminales abiertas a la vez.

```powershell
# Terminal 1: backend, en la raíz del proyecto
.\venv\Scripts\python.exe -m uvicorn main:app
```

```powershell
# Terminal 2: interfaz
cd frontend
npm run dev
```

| Servicio | Dirección |
|---|---|
| Aplicación | http://localhost:5173 |
| Documentación interactiva de la API | http://127.0.0.1:8000/docs |

La base `focusflow.db` se crea sola. Para apagar, `Ctrl+C` en cada terminal. Si PowerShell bloquea `npm`, usa `npm.cmd`.

## Asistente en lenguaje natural

Es opcional. Define una de estas opciones en la terminal del backend antes de arrancarlo:

| Proveedor | Configuración |
|---|---|
| Gemini (tiene plan gratuito) | `$env:GEMINI_API_KEY="tu-clave"` |
| Claude | `$env:ANTHROPIC_API_KEY="tu-clave"` |
| Ollama (local) | Instalar Ollama y ejecutar `ollama pull qwen2.5:3b` |
| Ninguno | Las frases se interpretan con reglas; no hay chat |

`GET /asistente/estado` indica cuál se está usando.

> **Privacidad:** con un proveedor externo, lo que escribas y los datos consultados salen de tu computador. No guardes claves en el repositorio.

Detalle: [`docs/asistente.md`](docs/asistente.md).

## API

| Método y ruta | Función |
|---|---|
| `POST /tareas`, `GET /tareas` | Crear y listar tareas |
| `GET /tareas/{id}`, `PATCH /tareas/{id}` | Consultar y editar una tarea |
| `POST /tareas/{id}/terminar` | Registrar la duración real y replanificar |
| `POST /bloques-libres`, `GET /bloques-libres` | Guardar y listar el tiempo libre (guardar un día lo reemplaza) |
| `POST /estimar` | Predecir una duración |
| `POST /estimador/actualizar` | Enseñar una duración sin guardarla (se pierde al reiniciar) |
| `POST /planificar` | Calcular una agenda |
| `POST /interpretar` | Convertir una frase en una tarea |
| `POST /asistente`, `GET /asistente/estado` | Chat y estado del proveedor |

Los esquemas de entrada y salida están en [`schemas.py`](schemas.py).

## Pruebas

```powershell
.\venv\Scripts\python.exe prueba_estimador.py
.\venv\Scripts\python.exe prueba_persistencia.py
.\venv\Scripts\python.exe prueba_planificador.py
.\venv\Scripts\python.exe prueba_asistente.py
```

Las pruebas del asistente no llaman a ningún modelo real.

## Estructura del proyecto

| Archivo o carpeta | Contenido |
|---|---|
| `main.py` | API y ciclo del agente |
| `schemas.py`, `models.py`, `database.py` | Contrato, tablas (`tareas`, `bloques_libres`, `registros`) y conexión |
| `estimador.py` | Estimador de duraciones |
| `planificador.py`, `planificador_lineas_base.py` | Planificador y métodos de comparación |
| `explicacion.py` | Texto que explica la replanificación |
| `asistente.py` | Lenguaje natural y chat |
| `generador_sintetico.py`, `evaluacion_*.py` | Datos sintéticos y evaluaciones |
| `datos_demo.py`, `demo.py` | Demostraciones |
| `prueba_*.py` | Pruebas |
| `datos/` | Frases de evaluación del intérprete |
| `frontend/` | Interfaz en React y Vite |
| `docs/` | Documentación técnica, límites y riesgos |

## Limitaciones y trabajo futuro

- Sin validación con usuarios externos; falta repetir las evaluaciones con registros reales recogidos durante varias semanas.
- El estimador asume que el sesgo es proporcional y estable en el tiempo.
- Cuando no hay un sesgo que corregir, puede ser algo peor que la estimación del usuario.
- Una tarea no se divide entre bloques.
- No se modela la energía según la hora del día.
- No hay límite de replanificaciones.
- Un solo usuario y sin autenticación: es para uso local.

Lista de riesgos y mitigaciones: [`docs/limites-y-riesgos.md`](docs/limites-y-riesgos.md).
