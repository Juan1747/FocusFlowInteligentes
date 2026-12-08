"""
FocusFlow — Generador de usuarios sintéticos (US-A4).

Por qué existe
--------------
Para demostrar que el estimador aprende (US-A5) hay que compararlo contra una
línea base sobre muchos escenarios de atraso. La vida real de tres personas en
dos semanas y media no da suficientes casos, y además cada persona tiene un solo
sesgo. Este generador produce usuarios con sesgos de estimación *distintos y
conocidos*, para probar el estimador en más situaciones de las que da el registro
real, y con la ventaja de que sabemos la "verdad" (la duración real la fijamos
nosotros con ruido controlado).

Esto NO reemplaza los datos reales (US-D2): los complementa. En el reporte se dice
explícitamente qué parte de la evaluación viene de datos reales y qué parte de
perfiles sintéticos.

Qué produce
-----------
Cada perfil genera una lista de `TareaSimulada` con:
    tipo                  el tipo de tarea (programacion, lectura, taller, estudio_parcial)
    estimacion_usuario    lo que ESE usuario cree que va a tardar (con su sesgo)
    duracion_real         lo que tardó de verdad (lo que el estimador debe aprender)

El estimador solo ve `tipo` y `estimacion_usuario` al predecir, y `duracion_real`
al actualizar. Nunca ve el sesgo: lo tiene que descubrir de los datos.

Los tres perfiles (sesgos pedidos por el backlog)
-------------------------------------------------
    1. subestima_programacion  Cree que todo tarda poco, sobre todo programar.
                               Su estimación es ~60 % de lo real en programación.
    2. rinde_menos_de_noche    Estima razonable, pero las tareas que caen de noche
                               le toman más (se cansa). El sesgo depende de la hora.
    3. estima_bien_con_ruido   Sus estimaciones son acertadas en promedio, pero con
                               mucha varianza: un día acierta, otro se pasa.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Callable, Dict, List

# Duración "verdadera" media por tipo de tarea, en minutos. Es el valor alrededor
# del cual se genera la duración real; el usuario no lo conoce.
DURACION_REAL_BASE: Dict[str, float] = {
    "programacion": 150.0,
    "lectura": 60.0,
    "taller": 120.0,
    "estudio_parcial": 90.0,
}

TIPOS = list(DURACION_REAL_BASE.keys())


@dataclass
class TareaSimulada:
    """Una tarea generada: lo que el usuario estimó y lo que tardó de verdad."""

    tipo: str
    estimacion_usuario: int
    duracion_real: int
    hora_inicio: int  # hora del día (0-23) en que se hizo; usado por el sesgo nocturno


@dataclass
class Perfil:
    """Un usuario sintético con un sesgo de estimación conocido.

    Atributos:
        nombre: etiqueta legible del perfil.
        descripcion: el sesgo en una frase (para el reporte y el pitch).
        _sesgo: función que, dada la duración real, el tipo y la hora, devuelve la
                estimación que ESTE usuario habría dado. Encapsula el sesgo.
    """

    nombre: str
    descripcion: str
    _sesgo: Callable[[float, str, int, random.Random], float]

    def generar(self, n: int, semilla: int) -> List[TareaSimulada]:
        """Genera `n` tareas de este perfil, de forma reproducible con `semilla`."""
        rng = random.Random(semilla)
        tareas: List[TareaSimulada] = []
        for _ in range(n):
            tipo = rng.choice(TIPOS)
            hora = rng.randint(7, 23)  # las tareas se hacen entre las 7:00 y las 23:00
            base = DURACION_REAL_BASE[tipo]

            # Duración real: la base del tipo con ruido multiplicativo (±20 %),
            # más el efecto del perfil sobre la realidad (p. ej. rendir menos de noche).
            ruido_real = rng.gauss(1.0, 0.20)
            duracion_real = max(5.0, base * max(0.3, ruido_real))

            estimacion = self._sesgo(duracion_real, tipo, hora, rng)
            estimacion = max(5.0, estimacion)

            tareas.append(
                TareaSimulada(
                    tipo=tipo,
                    estimacion_usuario=round(estimacion),
                    duracion_real=round(duracion_real),
                    hora_inicio=hora,
                )
            )
        return tareas


# ---------- Definición de los sesgos ----------

def _sesgo_subestima_programacion(real: float, tipo: str, hora: int, rng: random.Random) -> float:
    """Subestima todo un poco, y la programación mucho: estima ~60 % de lo real."""
    factor = 0.60 if tipo == "programacion" else 0.85
    return real * factor * rng.gauss(1.0, 0.08)


def _sesgo_rinde_menos_de_noche(real: float, tipo: str, hora: int, rng: random.Random) -> float:
    """Estima como si siempre rindiera igual, pero de noche la realidad es peor.

    El sesgo está en que el usuario NO ajusta su estimación por la hora: estima
    cerca de la base del tipo, mientras que la duración real (que ya viene dada)
    es mayor cuando la tarea cae de noche. Aquí modelamos que su estimación ignora
    la hora, así que de noche se queda corto de forma sistemática.
    """
    # Estima cerca de la duración base del tipo, sin corregir por la hora.
    base = DURACION_REAL_BASE[tipo]
    estimacion = base * rng.gauss(1.0, 0.10)
    # Si la tarea es nocturna (>= 21:00), la realidad habrá sido peor: recortamos la
    # estimación relativa para que el error nocturno sea notorio.
    if hora >= 21:
        estimacion *= 0.80
    return estimacion


def _sesgo_estima_bien_con_ruido(real: float, tipo: str, hora: int, rng: random.Random) -> float:
    """Acierta en promedio, pero con mucha varianza: un día corto, otro largo."""
    return real * rng.gauss(1.0, 0.30)


PERFILES: Dict[str, Perfil] = {
    "subestima_programacion": Perfil(
        nombre="subestima_programacion",
        descripcion="Subestima casi todo y la programación en especial (estima ~60 % de lo real).",
        _sesgo=_sesgo_subestima_programacion,
    ),
    "rinde_menos_de_noche": Perfil(
        nombre="rinde_menos_de_noche",
        descripcion="Estima sin tener en cuenta la hora; de noche rinde menos y se queda corto.",
        _sesgo=_sesgo_rinde_menos_de_noche,
    ),
    "estima_bien_con_ruido": Perfil(
        nombre="estima_bien_con_ruido",
        descripcion="Acierta en promedio pero con mucha varianza: un día se pasa, otro se queda corto.",
        _sesgo=_sesgo_estima_bien_con_ruido,
    ),
}


def generar_todos(n_por_perfil: int = 60, semilla: int = 0) -> Dict[str, List[TareaSimulada]]:
    """Genera tareas para los tres perfiles. Cada perfil usa una semilla distinta
    derivada de `semilla` para que sean independientes pero reproducibles."""
    return {
        nombre: perfil.generar(n_por_perfil, semilla + i)
        for i, (nombre, perfil) in enumerate(PERFILES.items())
    }


if __name__ == "__main__":
    # Vistazo rápido: muestra unas tareas de cada perfil y su error medio de estimación.
    datos = generar_todos(n_por_perfil=200, semilla=42)
    print("Generador de usuarios sintéticos (US-A4)\n")
    for nombre, tareas in datos.items():
        perfil = PERFILES[nombre]
        errores = [abs(t.estimacion_usuario - t.duracion_real) for t in tareas]
        err_medio = sum(errores) / len(errores)
        print(f"- {nombre}: {perfil.descripcion}")
        print(f"    {len(tareas)} tareas | error medio de estimación del usuario: {err_medio:.1f} min")
        ejemplo = tareas[0]
        print(f"    ejemplo: tipo={ejemplo.tipo}, estimó={ejemplo.estimacion_usuario}, "
              f"real={ejemplo.duracion_real}, hora={ejemplo.hora_inicio}:00\n")
