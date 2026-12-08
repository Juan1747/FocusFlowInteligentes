"""
FocusFlow — Estimador adaptativo de duración de tareas (módulo de Alvaro).

Historias que implementa este archivo:
    US-A1  Mantener lo aprendido por tipo de tarea.
    US-A2  Actualizar la estimación de un tipo cada vez que termina una tarea.
    US-A3  Ponderar la estimación del usuario frente a la historia aprendida
           según cuántos datos hay.
    US-A7  Derivar un nivel de confianza (alta / media / baja) de la incertidumbre.

Idea central: aprender el SESGO del usuario, no la duración del tipo
--------------------------------------------------------------------
Por cada tipo de tarea el estimador aprende cuántas veces más (o menos) tarda el
usuario frente a lo que estima: la razón real / estimado. Esa razón se aplica a la
estimación de la tarea nueva, así que una tarea grande sigue siendo grande:

    d_hat = e * exp(w * r_tipo + (1 - w) * r_general)

    e          estimación del usuario para ESTA tarea (minutos)
    r_tipo     media de log(real / estimado) en las tareas terminadas de ese tipo
    r_general  lo mismo sobre TODOS los tipos, encogido hacia 0 si hay pocos datos:
               r_general = w_g * media_general,   w_g = N / (N + k)
    w          n / (n + k): peso del tipo, que crece con sus observaciones

    - Sin ningún dato           -> exp(0) = 1 -> la predicción ES lo que dijo el usuario.
    - Un tipo nuevo             -> se usa el sesgo general del usuario.
    - Un tipo con mucha historia -> se usa el sesgo propio de ese tipo.

Se usa el logaritmo de la razón para que pasarse al doble (x2) y quedarse en la
mitad (x0,5) se compensen, y para que el error sea relativo al tamaño de la tarea.

Por qué la razón y no la duración media del tipo (la versión anterior):
dentro de un mismo tipo hay tareas de 30 minutos y de 3 horas. La media del tipo
empuja todas hacia el mismo número y descarta lo que el usuario sabe del tamaño
de ESTA tarea. Lo que sí se repite es cómo se equivoca el usuario.

La duración media del tipo se sigue llevando (Welford) porque la reporta
`/estimador/actualizar`, pero ya no se usa para predecir.

No usa base de datos ni API: el estado vive en un diccionario en memoria. La
persistencia la añade el backend reproduciendo la tabla `registros` al arrancar.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from statistics import NormalDist
from typing import Dict, Literal

Confianza = Literal["alta", "media", "baja"]

# Constante de suavizado de la ponderación (US-A3).
# Interpretación: cuántas observaciones hacen falta para que la historia aprendida
# y la estimación del usuario pesen igual (w = 0.5 cuando n == K_SUAVIZADO).
K_SUAVIZADO = 5

# Reserva con margen (el planificador agenda esta duración, no la esperada).
# La esperada es la mediana: la mitad de las tareas duraría más. Reservar el
# percentil 80 deja que solo ~1 de cada 5 se pase de su espacio, a cambio de
# reservar algo de tiempo de más.
PERCENTIL_RESERVA = 0.80

# Dispersión supuesta del error (en log) cuando aún no hay datos: ~±30 %.
# Es un supuesto prudente, no medido; los datos del usuario lo van reemplazando.
DISPERSION_INICIAL = 0.30


@dataclass
class Acumulador:
    """Media y varianza incrementales de una serie de números (método de Welford).

        n   <- n + 1
        mu  <- mu + (x - mu) / n
        M2  <- M2 + (x - mu_viejo) * (x - mu_nuevo)

    Una sola pasada: no guarda el historial.
    """

    n: int = 0
    media: float = 0.0
    _m2: float = field(default=0.0, repr=False)

    def observar(self, x: float) -> None:
        self.n += 1
        delta = x - self.media
        self.media += delta / self.n
        self._m2 += delta * (x - self.media)

    @property
    def varianza(self) -> float:
        """Varianza muestral; 0.0 con menos de 2 observaciones."""
        return self._m2 / (self.n - 1) if self.n >= 2 else 0.0

    @property
    def desviacion(self) -> float:
        return math.sqrt(self.varianza)


@dataclass
class EstadoTipo:
    """Lo aprendido sobre UN tipo de tarea.

    Atributos:
        sesgo: acumulador de log(real / estimado). Su media es el sesgo del
               usuario en este tipo (0 = estima bien, log 1,5 = tarda 1,5 veces
               más); su desviación es cuánto varía ese sesgo de una tarea a otra.
        duracion: acumulador de las duraciones reales, en minutos. Solo informativo.
    """

    sesgo: Acumulador = field(default_factory=Acumulador)
    duracion: Acumulador = field(default_factory=Acumulador)

    # Compatibilidad con quien lee el estado como antes (reportes, logs).
    @property
    def n(self) -> int:
        return self.duracion.n

    @property
    def media(self) -> float:
        return self.duracion.media

    @property
    def desviacion(self) -> float:
        return self.duracion.desviacion

    @property
    def razon(self) -> float:
        """Cuántas veces lo estimado tarda de verdad, en este tipo (1 = acierta)."""
        return math.exp(self.sesgo.media)


@dataclass
class Prediccion:
    """Resultado de una predicción, con todo lo que el contrato de API necesita.

    Campos:
        duracion_esperada_min: la predicción `d_hat`.
        incertidumbre_min: desviación típica esperada del error, en minutos.
        confianza: "alta" / "media" / "baja" (US-A7).
        n_observaciones: cuántas tareas de este tipo respaldan la predicción.
        peso_historia: el `w` del tipo (0 = solo usuario/sesgo general, 1 = solo el tipo).
                       Útil para explicar y depurar; no forma parte del contrato.
        dispersion: desviación del error en logaritmo (0,3 ~ ±30 %), ya
                    suavizada hacia DISPERSION_INICIAL cuando hay pocos datos.
    """

    duracion_esperada_min: float
    incertidumbre_min: float
    confianza: Confianza
    n_observaciones: int
    peso_historia: float
    dispersion: float = DISPERSION_INICIAL

    def cuantil(self, q: float) -> float:
        """Duración que, según lo aprendido, no se supera con probabilidad `q`.
        El error se modela log-normal: log(real / esperada) ~ N(0, dispersion)."""
        return self.duracion_esperada_min * math.exp(NormalDist().inv_cdf(q) * self.dispersion)

    @property
    def duracion_reservada_min(self) -> float:
        """Lo que se agenda: el percentil PERCENTIL_RESERVA de la duración."""
        return self.cuantil(PERCENTIL_RESERVA)


class Estimador:
    """Estimador adaptativo de duraciones, que aprende el sesgo del usuario.

    Uso típico:
        est = Estimador()
        est.actualizar("programacion", 180, estimacion_usuario=90)  # terminó una tarea
        pred = est.predecir("programacion", 120)                    # la próxima
        print(pred.duracion_esperada_min, pred.confianza)
    """

    # Nombres antiguos de un tipo: se aprenden junto con el nombre actual.
    ALIAS = {"estudio": "estudio_parcial"}

    def __init__(self, k: int = K_SUAVIZADO) -> None:
        self.k = k
        self._tipos: Dict[str, EstadoTipo] = {}
        self._general = Acumulador()  # log(real / estimado) de todos los tipos

    # ---------- US-A1: estructura por tipo ----------

    def _estado(self, tipo: str) -> EstadoTipo:
        """Devuelve (creándolo si hace falta) el estado de un tipo de tarea."""
        tipo = self.ALIAS.get(tipo, tipo)
        if tipo not in self._tipos:
            self._tipos[tipo] = EstadoTipo()
        return self._tipos[tipo]

    def tipos_conocidos(self) -> list[str]:
        """Lista de tipos de tarea con al menos una observación registrada."""
        return [t for t, e in self._tipos.items() if e.n > 0]

    # ---------- US-A2: actualización con duración real ----------

    def actualizar(
        self, tipo: str, duracion_real: float, estimacion_usuario: float | None = None
    ) -> EstadoTipo:
        """Registra una tarea terminada. Aquí es donde el estimador "aprende".

        `estimacion_usuario` es lo que el usuario había dicho de ESA tarea. Sin
        ella no se puede saber el sesgo: solo se actualiza la duración media
        (informativa) y la predicción no cambia.
        """
        if duracion_real <= 0:
            raise ValueError("duracion_real debe ser mayor que 0")
        if estimacion_usuario is not None and estimacion_usuario <= 0:
            raise ValueError("estimacion_usuario debe ser mayor que 0")
        estado = self._estado(tipo)
        estado.duracion.observar(duracion_real)
        if estimacion_usuario is not None:
            log_razon = math.log(duracion_real / estimacion_usuario)
            estado.sesgo.observar(log_razon)
            self._general.observar(log_razon)
        return estado

    # ---------- US-A3 + US-A7: predicción ponderada con confianza ----------

    def _peso_historia(self, n: int) -> float:
        """w = n / (n + k). Crece de 0 hacia 1 a medida que llegan observaciones."""
        return n / (n + self.k)

    def _nivel_confianza(self, estado: EstadoTipo) -> Confianza:
        """Traduce la incertidumbre a una etiqueta legible (US-A7).

        La dispersión que importa es la del SESGO: si el usuario se equivoca
        siempre en la misma proporción, la predicción es fiable aunque las tareas
        sean de tamaños muy distintos. La desviación de log(real / estimado) se
        lee como un error relativo (0,25 ~ ±25 %).

        Umbrales (en este orden):
          - n < 3 tareas del tipo          -> "baja" (casi no sabemos nada).
          - desviación del sesgo > 0.5      -> "baja" (el error varía demasiado).
          - desviación > 0.25, o n < 8      -> "media".
          - resto                           -> "alta".
        """
        n = estado.sesgo.n
        if n < 3:
            return "baja"
        dispersion = estado.sesgo.desviacion
        if dispersion > 0.5:
            return "baja"
        if dispersion > 0.25 or n < 8:
            return "media"
        return "alta"

    def _dispersion(self, sesgo: Acumulador) -> float:
        """Varianzas combinadas por número de datos, como la media:
            var_general = (N * var_obs + k * D0^2) / (N + k)
            var_tipo    = (n * var_obs_tipo + k * var_general) / (n + k)
        (con menos de 2 datos la varianza observada no cuenta)."""
        def mezcla(acum: Acumulador, previa: float) -> float:
            n = acum.n if acum.n >= 2 else 0
            return (n * acum.varianza + self.k * previa) / (n + self.k)

        var_general = mezcla(self._general, DISPERSION_INICIAL ** 2)
        return math.sqrt(mezcla(sesgo, var_general))

    def predecir(self, tipo: str, estimacion_usuario: float) -> Prediccion:
        """Predice cuánto durará una tarea nueva de `tipo` aplicando a la
        estimación del usuario el sesgo aprendido (US-A3)."""
        if estimacion_usuario <= 0:
            raise ValueError("estimacion_usuario debe ser mayor que 0")

        estado = self._tipos.get(self.ALIAS.get(tipo, tipo), EstadoTipo())
        general = self._peso_historia(self._general.n) * self._general.media
        w = self._peso_historia(estado.sesgo.n)
        sesgo = w * estado.sesgo.media + (1 - w) * general
        duracion_esperada = estimacion_usuario * math.exp(sesgo)

        # Dispersión del error: la del tipo, suavizada hacia la general, que a su
        # vez se suaviza hacia DISPERSION_INICIAL. Con pocos datos manda el
        # supuesto prudente; con muchos, lo observado.
        dispersion = self._dispersion(estado.sesgo)

        return Prediccion(
            duracion_esperada_min=duracion_esperada,
            incertidumbre_min=duracion_esperada * dispersion,
            dispersion=dispersion,
            confianza=self._nivel_confianza(estado),
            n_observaciones=estado.sesgo.n,
            peso_historia=w,
        )


# =====================================================================
# Adaptador al contrato de API (US-C1)
# ---------------------------------------------------------------------
# El backend (módulo de Chacón) no habla con la clase Estimador directamente:
# habla con el contrato de `schemas.py`, donde todos los minutos son ENTEROS.
# Estas dos funciones traducen el estado interno (floats precisos) a los
# objetos Pydantic exactos que esperan `/estimar` y `/estimador/actualizar`,
# redondeando a int como exige el contrato.
#
# Cómo conectar esto en main.py (reemplaza los mocks):
#
#     from estimador import Estimador, estimar_contrato, actualizar_contrato
#     estimador = Estimador()   # estado global en memoria (o persistido)
#
#     @app.post("/estimar", response_model=schemas.EstimarResponse)
#     def estimar(payload: schemas.EstimarRequest):
#         return estimar_contrato(estimador, payload)
#
#     @app.post("/estimador/actualizar", response_model=schemas.ActualizarEstimadorResponse)
#     def actualizar_estimador(payload: schemas.ActualizarEstimadorRequest):
#         return actualizar_contrato(estimador, payload)
#
# `schemas` se importa de forma perezosa (dentro de las funciones) para que
# `estimador.py` siga ejecutándose solo, sin FastAPI/Pydantic instalados.
# =====================================================================


def estimar_contrato(estimador: "Estimador", payload):
    """Adapta `Estimador.predecir` a un `schemas.EstimarResponse` (enteros).

    Args:
        estimador: la instancia con el estado aprendido.
        payload: un `schemas.EstimarRequest` (tipo, estimacion_usuario_min).

    Returns:
        schemas.EstimarResponse con los minutos redondeados a int.
    """
    import schemas  # import perezoso: el núcleo no depende de Pydantic

    pred = estimador.predecir(payload.tipo, payload.estimacion_usuario_min)
    return schemas.EstimarResponse(
        duracion_esperada_min=round(pred.duracion_esperada_min),
        duracion_reservada_min=round(pred.duracion_reservada_min),
        incertidumbre_min=round(pred.incertidumbre_min),
        confianza=pred.confianza,
        n_observaciones=pred.n_observaciones,
    )


def actualizar_contrato(estimador: "Estimador", payload):
    """Adapta `Estimador.actualizar` a un `schemas.ActualizarEstimadorResponse`.

    Args:
        estimador: la instancia con el estado aprendido.
        payload: un `schemas.ActualizarEstimadorRequest` (tipo, duracion_real_min y,
                 opcional, estimacion_usuario_min: sin ella no se aprende el sesgo).

    Returns:
        schemas.ActualizarEstimadorResponse con los minutos redondeados a int.
    """
    import schemas  # import perezoso: el núcleo no depende de Pydantic

    estado = estimador.actualizar(
        payload.tipo,
        payload.duracion_real_min,
        getattr(payload, "estimacion_usuario_min", None),
    )
    return schemas.ActualizarEstimadorResponse(
        media_min=round(estado.media),
        incertidumbre_min=round(estado.desviacion),
        n_observaciones=estado.n,
    )
