"""El estimador recuerda lo aprendido después de reiniciar el backend.

Uso:  python prueba_persistencia.py
Usa una base en memoria: no toca focusflow.db.
"""
from datetime import datetime, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import models
from database import Base
from estimador import Estimador
from main import cargar_historial


def test_reconstruye_lo_aprendido():
    motor = create_engine("sqlite://")
    Base.metadata.create_all(motor)
    original = Estimador()
    inicio = datetime(2026, 11, 16, 8, 0)
    datos = [("taller", 90, 180), ("lectura", 60, 50), ("taller", 90, 150), ("taller", 60, 100)]

    with Session(motor) as db:
        for i, (tipo, estimado, real) in enumerate(datos):
            original.actualizar(tipo, real, estimado)
            db.add(models.Registro(
                tarea_id=i + 1, tipo=tipo, estimacion_min=estimado,
                duracion_real_min=real, terminada_en=inicio + timedelta(days=i),
            ))
        db.commit()

        reiniciado = Estimador()
        assert cargar_historial(reiniciado, db) == len(datos)

    for tipo in ("taller", "lectura", "programacion"):
        assert reiniciado.predecir(tipo, 90) == original.predecir(tipo, 90), tipo


def test_nombre_antiguo_de_estudio():
    est = Estimador()
    est.actualizar("estudio", 100, 80)
    est.actualizar("estudio_parcial", 100, 80)
    assert est.predecir("estudio_parcial", 60).n_observaciones == 2
    assert est.predecir("estudio", 60) == est.predecir("estudio_parcial", 60)


if __name__ == "__main__":
    test_reconstruye_lo_aprendido()
    test_nombre_antiguo_de_estudio()
    print("OK: tras reiniciar, el estimador predice igual que antes.")
