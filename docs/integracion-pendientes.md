# Pendientes de integración — para el cross-review

Lista de puntos de fricción encontrados al integrar los tres módulos en `main`.
Ninguno tumba el sistema hoy, pero conviene decidirlos entre los tres (US-D4) antes
del cierre. Ordenados por impacto.

## 1. Catálogo de tipos de tarea inconsistente (resuelto el 5 dic)

Se usa `estudio_parcial` en todo el proyecto; el estimador acepta `estudio` como alias. Lo que sigue describe el problema original.

Los módulos no usan el mismo conjunto de tipos:

| Módulo | Tipos que usa | Dónde |
|---|---|---|
| Estimador / generador (Alvaro) | `programacion`, `lectura`, `taller`, **`estudio`** | `generador_sintetico.py` (`DURACION_REAL_BASE`) |
| Asistente (Cárdenas) | `programacion`, `lectura`, `taller`, **`estudio_parcial`** | `asistente.py` (`TIPOS`) |
| Planificador (Cárdenas) | no valida el tipo: solo usa duración y prioridad | `planificador.py` |

**Qué pasa hoy:** no hay crash. El estimador trata cualquier string como un tipo
válido. Pero una tarea de estudio creada por el asistente llega como `estudio_parcial`
y el estimador la aprende en un cubo **separado** de las tareas `estudio`. Resultado:
el historial de estudio queda partido en dos y ninguno de los dos acumula suficientes
observaciones. Es un error de datos silencioso, no una excepción.

**Qué decidir:** un único catálogo de tipos, acordado por los tres, y que los tres
módulos lo importen del mismo sitio (por ejemplo, una constante en `schemas.py`).
Hay que elegir el nombre (`estudio` o `estudio_parcial`) y cambiar el otro módulo.
El backlog original los nombra "estudio para parcial"; el nombre corto es decisión
de estilo, lo importante es que sea uno solo.

## 2. No había `requirements.txt` (resuelto aquí)

Las dependencias estaban solo en el README. Se agregaron:
- `requirements.txt` — núcleo del backend (fastapi, uvicorn, sqlalchemy, pydantic,
  requests, ortools).
- `requirements-dev.txt` — extras para correr todas las pruebas (`httpx`) y el
  proveedor Claude (`anthropic`).

Nota: `prueba_asistente.py` importa `anthropic` para probar ese proveedor, así que
sin él falla una de las 17 pruebas aunque el equipo use Gemini. Con
`requirements-dev.txt` instalado, pasan las 17. Alternativa a futuro: hacer ese
import opcional dentro de la prueba.

## 3. El chat del asistente depende de una API key en la demo

`POST /asistente` (el chat) devuelve 503 si no hay proveedor de LLM configurado.
Solo la interpretación por reglas (`POST /interpretar`) funciona sin clave.

**Para la demo del 2 de diciembre:**
- Configurar `GEMINI_API_KEY` en la terminal del backend (plan gratuito, ver
  `docs/asistente.md`). `GET /asistente/estado` debe decir `"fuente": "gemini"`.
- Tener **Ollama como respaldo** por si falla internet en la sustentación.
- Recordar: en el plan gratuito de Gemini, Google puede usar lo que se le envía.
  Usar tareas de ejemplo, no datos personales.

## 4. El asistente está fuera del backlog original

Es trabajo valioso, pero el jurado evalúa "Uso del curso" preguntando de qué semana
del curso sale cada técnica. El asistente debe poder justificarse como **loop de
agente con herramientas (semana 10)** y declararse como alcance añadido a conciencia,
no como relleno. Conviene que los tres puedan explicar por qué se añadió y qué
decisión de diseño sostiene ("el LLM propone, el sistema decide").

## 5. Falta un endpoint `GET /agenda`

El frontend (`api.js`, `calcularAgenda`) y el chat reconstruyen la agenda llamando a
`/estimar` + `/planificar` por su cuenta, porque el backend no expone la agenda
vigente. Funciona, pero duplica la lógica del loop del agente en el cliente. Si sobra
tiempo, un `GET /agenda` en el backend lo simplificaría. No es bloqueante.
