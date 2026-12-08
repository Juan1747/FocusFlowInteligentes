"""Datos FICTICIOS para la demo. Perfil inventado: Alex, estudiante de economía.

Nada de esto son registros reales ni evidencia de uso: sirve para mostrar cómo
funciona la app con historial. La evaluación formal contra la línea base es la de
`evaluacion_estimador.py` (perfiles sintéticos).

Uso (con el backend apagado):
    python datos_demo.py                 # bloque de hoy desde la próxima media hora
    python datos_demo.py --desde 15:00   # bloque de hoy desde esa hora

Crea de cero `focusflow_demo.db`. Nunca toca `focusflow.db`.

Sesgo declarado de Alex (cuánto tarda de verdad frente a lo que estima):
    taller x1.6 · programacion x1.4 · estudio_parcial x1.2 · lectura x1.0
con ruido gaussiano del 12 % y semilla fija.
"""
import argparse
import random
import sys
from datetime import datetime, time, timedelta
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import models
from database import Base
from estimador import Estimador

RUTA = Path(__file__).with_name("focusflow_demo.db")
SEMILLA = 7
RUIDO = 0.12
SESGO = {"taller": 1.6, "programacion": 1.4, "estudio_parcial": 1.2, "lectura": 1.0}
# Tamaño habitual (minutos que Alex estima) de cada tipo de tarea.
ESTIMA = {"taller": 60, "programacion": 90, "estudio_parcial": 75, "lectura": 45}
NOMBRES = {
    "taller": "Taller de Microeconomía",
    "programacion": "Ejercicio de R para Econometría",
    "estudio_parcial": "Repaso de Macroeconomía",
    "lectura": "Lectura de Historia Económica",
}
DIAS_HISTORIAL = 20
REGISTROS_POR_TIPO = 9


def historial(hoy, rng):
    """(tipo, estimado, real, terminada_en), en orden cronológico."""
    tipos = [t for t in SESGO for _ in range(REGISTROS_POR_TIPO)]
    rng.shuffle(tipos)
    filas = []
    for i, tipo in enumerate(tipos):
        dia = hoy - timedelta(days=DIAS_HISTORIAL - i * DIAS_HISTORIAL // len(tipos))
        fin = datetime.combine(dia, time(18 + i % 2 * 2, 0))
        estimado = ESTIMA[tipo] + rng.choice((-15, 0, 0, 15))
        real = max(5, round(estimado * SESGO[tipo] * rng.gauss(1.0, RUIDO)))
        filas.append((tipo, estimado, real, fin))
    return filas


def comparar_linea_base(filas):
    """Predice cada registro ANTES de aprenderlo (nunca usa el dato que evalúa).
    Devuelve {tipo: (error medio del estimador, error medio de la línea base)}."""
    est = Estimador()
    errores = {}
    for tipo, estimado, real, _ in filas:
        prediccion = est.predecir(tipo, estimado).duracion_esperada_min
        for clave in (tipo, "TOTAL"):
            errores.setdefault(clave, []).append((abs(prediccion - real), abs(estimado - real)))
        est.actualizar(tipo, real, estimado)
    return {k: tuple(sum(c) / len(c) for c in zip(*v)) for k, v in errores.items()}


def sembrar(ruta, ahora, inicio_hoy):
    ruta = Path(ruta)
    if ruta.name == "focusflow.db":
        raise ValueError("este script no escribe sobre la base real")
    ruta.unlink(missing_ok=True)
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    Base.metadata.create_all(motor)
    hoy = ahora.date()
    filas = historial(hoy, random.Random(SEMILLA))
    fin_hoy = min(inicio_hoy + timedelta(hours=5), datetime.combine(hoy, time(23, 59)))

    def al_final(dias):
        return datetime.combine(hoy + timedelta(days=dias), time(23, 59))

    def hoy_tras(minutos):
        return inicio_hoy + timedelta(minutes=minutos)

    # (nombre, tipo, límite, prioridad, estimación)
    # Las dos primeras vencen hoy: una arranca justa (en riesgo) y la otra cae
    # en riesgo si la primera se demora.
    pendientes = [
        ("Taller de Elasticidades", "taller", hoy_tras(100), 3, 60),
        ("Lectura: Keynes, capítulo 3", "lectura", al_final(2), 1, 45),
        ("Regresión en R (Econometría)", "programacion", hoy_tras(270), 2, 90),
        ("Repaso para parcial de Macro", "estudio_parcial", al_final(3), 3, 75),
    ]

    with Session(motor) as db:
        for i, (tipo, estimado, real, fin) in enumerate(filas, start=1):
            tarea = models.Tarea(
                nombre=f"{NOMBRES[tipo]} ({i})", tipo=tipo, limite=fin + timedelta(days=1),
                prioridad=2, estimacion_usuario_min=estimado, estado="terminada",
            )
            db.add(tarea)
            db.flush()
            db.add(models.Registro(
                tarea_id=tarea.id, tipo=tipo, estimacion_min=estimado,
                duracion_real_min=real, terminada_en=fin,
            ))
        for nombre, tipo, limite, prioridad, estimado in pendientes:
            db.add(models.Tarea(
                nombre=nombre, tipo=tipo, limite=limite, prioridad=prioridad,
                estimacion_usuario_min=estimado, estado="pendiente",
            ))
        db.add(models.BloqueLibre(inicio=inicio_hoy, fin=fin_hoy))
        for dias in (1, 2, 3):
            dia = hoy + timedelta(days=dias)
            db.add(models.BloqueLibre(
                inicio=datetime.combine(dia, time(14, 0)),
                fin=datetime.combine(dia, time(18, 0)),
            ))
        db.commit()
    motor.dispose()
    return filas, fin_hoy


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--desde", help="hora de inicio del bloque de hoy, HH:MM")
    opciones = args.parse_args()
    ahora = datetime.now()
    if opciones.desde:
        inicio = datetime.combine(ahora.date(), time.fromisoformat(opciones.desde))
    else:
        base = ahora.replace(second=0, microsecond=0)
        inicio = base + timedelta(minutes=30 - base.minute % 30)
    if inicio.date() != ahora.date() or inicio.time() > time(20, 0):
        print("AVISO: queda poco día; para la demo usa --desde 15:00 (o una hora temprana).")
        inicio = min(inicio, datetime.combine(ahora.date(), time(23, 0)))

    filas, fin_hoy = sembrar(RUTA, ahora, inicio)
    print(f"Creada {RUTA.name} · perfil FICTICIO 'Alex'")
    print(f"  {len(filas)} registros de historial, 4 tareas pendientes")
    print(f"  bloque de hoy {inicio:%H:%M}-{fin_hoy:%H:%M} y tres días 14:00-18:00\n")
    print("Error medio en minutos sobre el historial ficticio (ilustrativo, no es evidencia real)")
    print(f"  {'tipo':<18}{'estimador':>10}{'línea base':>12}")
    for tipo, (estimador, base) in comparar_linea_base(filas).items():
        print(f"  {tipo:<18}{estimador:>10.1f}{base:>12.1f}")


if __name__ == "__main__":
    main()
