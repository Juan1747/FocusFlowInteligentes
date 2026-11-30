"""
FocusFlow — Evaluación del estimador contra la línea base (US-A5 y US-A6).

Qué demuestra
-------------
El criterio de Evidencia de la rúbrica exige mostrar, con números y sobre datos que
el modelo no vio, que APRENDER baja el error frente a NO aprender. Aquí se compara:

    Estimador (aprende)   usa estimador.py: mezcla la estimación del usuario con la
                          historia aprendida, ponderando por cantidad de datos.
    Línea base (no aprende)  usa la estimación cruda del usuario, tal cual. Es lo
                             que haría una app de tareas normal.

Ambos predicen sobre EL MISMO conjunto de prueba, para que la comparación sea justa.

Honestidad del experimento (US-A6)
----------------------------------
Los datos de cada perfil se parten en el tiempo: las primeras tareas son de
ENTRENAMIENTO (el estimador aprende de ellas con `actualizar`) y las últimas son de
PRUEBA (solo se predice, nunca se aprende de ellas). Es un split temporal, no
aleatorio, porque los registros son una serie en el tiempo y mezclar futuro con
pasado sería hacer trampa (semana 6, notebook 11 de series de tiempo).

La línea base no entrena: siempre devuelve la estimación del usuario. Por eso su
error es el mismo con o sin split; se calcula sobre el mismo conjunto de prueba.

Métricas
--------
    MAE   Error absoluto medio en minutos: promedio de |predicción - duración real|.
          Más bajo es mejor.
    % a tiempo  Porcentaje de tareas de prueba donde la predicción cae dentro de un
                margen (por defecto ±20 %) de la duración real. Más alto es mejor.
                Aproxima "la agenda se cumplió": si predije bien, el plan aguanta.

Uso
---
    python evaluacion_estimador.py            # imprime el reporte
    python evaluacion_estimador.py --guardar  # además escribe docs/evaluacion_estimador.md
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

from estimador import Estimador
from generador_sintetico import PERFILES, TareaSimulada

# Fracción de cada perfil que va a entrenamiento; el resto es prueba.
FRACCION_ENTRENAMIENTO = 0.7
# Una predicción cuenta como "a tiempo" si está dentro de este margen de lo real.
MARGEN_A_TIEMPO = 0.20
# Cuántas tareas genera cada perfil para el experimento.
N_POR_PERFIL = 200
SEMILLA = 42


@dataclass
class Metricas:
    mae: float
    por_ciento_a_tiempo: float
    n: int


def _split_temporal(tareas: Sequence[TareaSimulada]) -> Tuple[List[TareaSimulada], List[TareaSimulada]]:
    """Parte una serie de tareas en (entrenamiento, prueba) respetando el orden
    temporal: las primeras entrenan, las últimas se usan solo para medir."""
    corte = int(len(tareas) * FRACCION_ENTRENAMIENTO)
    return list(tareas[:corte]), list(tareas[corte:])


def _evaluar(predicciones: Sequence[Tuple[float, float]]) -> Metricas:
    """Dada una lista de (predicción, duración_real), calcula MAE y % a tiempo."""
    if not predicciones:
        return Metricas(mae=0.0, por_ciento_a_tiempo=0.0, n=0)
    errores = [abs(p - real) for p, real in predicciones]
    a_tiempo = [1 for p, real in predicciones if abs(p - real) <= MARGEN_A_TIEMPO * real]
    mae = sum(errores) / len(errores)
    pct = 100.0 * len(a_tiempo) / len(predicciones)
    return Metricas(mae=mae, por_ciento_a_tiempo=pct, n=len(predicciones))


def evaluar_perfil(tareas: Sequence[TareaSimulada]) -> Tuple[Metricas, Metricas]:
    """Entrena el estimador con el tramo de entrenamiento y evalúa estimador vs
    línea base sobre el MISMO tramo de prueba. Devuelve (estimador, linea_base)."""
    entrenamiento, prueba = _split_temporal(tareas)

    # El estimador aprende SOLO del tramo de entrenamiento.
    est = Estimador()
    for t in entrenamiento:
        est.actualizar(t.tipo, t.duracion_real)

    pred_estimador: List[Tuple[float, float]] = []
    pred_linea_base: List[Tuple[float, float]] = []
    for t in prueba:
        # Estimador: mezcla usuario + historia aprendida (no ve la duración real).
        p = est.predecir(t.tipo, t.estimacion_usuario)
        pred_estimador.append((p.duracion_esperada_min, t.duracion_real))
        # Línea base: la estimación cruda del usuario, sin aprender.
        pred_linea_base.append((float(t.estimacion_usuario), t.duracion_real))

    return _evaluar(pred_estimador), _evaluar(pred_linea_base)


def evaluar_por_tipo(tareas: Sequence[TareaSimulada]) -> Dict[str, Tuple[Metricas, Metricas]]:
    """Como evaluar_perfil, pero separando por tipo de tarea. Útil para mostrar
    dónde el aprendizaje ayuda más: en los tipos con sesgo fuerte el estimador
    corrige mucho; en los que el usuario ya acierta, poco (y eso también es honesto)."""
    tipos = sorted({t.tipo for t in tareas})
    salida: Dict[str, Tuple[Metricas, Metricas]] = {}
    for tipo in tipos:
        del_tipo = [t for t in tareas if t.tipo == tipo]
        salida[tipo] = evaluar_perfil(del_tipo)
    return salida


def correr() -> Dict[str, Tuple[Metricas, Metricas]]:
    """Corre la evaluación para los tres perfiles sintéticos."""
    resultados: Dict[str, Tuple[Metricas, Metricas]] = {}
    for i, (nombre, perfil) in enumerate(PERFILES.items()):
        tareas = perfil.generar(N_POR_PERFIL, SEMILLA + i)
        resultados[nombre] = evaluar_perfil(tareas)
    return resultados


def _formato_reporte(resultados: Dict[str, Tuple[Metricas, Metricas]]) -> str:
    lineas: List[str] = []
    lineas.append("# Evaluación del estimador contra la línea base\n")
    lineas.append(
        f"Generado con `python evaluacion_estimador.py --guardar`. "
        f"Split temporal {int(FRACCION_ENTRENAMIENTO*100)} % entrenamiento / "
        f"{int((1-FRACCION_ENTRENAMIENTO)*100)} % prueba, "
        f"{N_POR_PERFIL} tareas por perfil, margen \"a tiempo\" ±{int(MARGEN_A_TIEMPO*100)} %.\n"
    )
    lineas.append("| Perfil | MAE estimador (min) | MAE línea base (min) | Mejora | A tiempo estimador | A tiempo línea base |")
    lineas.append("|---|---:|---:|---:|---:|---:|")

    # Acumuladores para el promedio global (ponderado por nº de tareas de prueba).
    tot_err_est = tot_err_base = tot_n = 0.0
    tot_ok_est = tot_ok_base = 0.0
    for nombre, (est, base) in resultados.items():
        mejora = 100.0 * (base.mae - est.mae) / base.mae if base.mae else 0.0
        lineas.append(
            f"| {nombre} | {est.mae:.1f} | {base.mae:.1f} | {mejora:.0f} % menos | "
            f"{est.por_ciento_a_tiempo:.0f} % | {base.por_ciento_a_tiempo:.0f} % |"
        )
        tot_err_est += est.mae * est.n
        tot_err_base += base.mae * base.n
        tot_ok_est += est.por_ciento_a_tiempo * est.n / 100.0
        tot_ok_base += base.por_ciento_a_tiempo * base.n / 100.0
        tot_n += est.n

    mae_est = tot_err_est / tot_n
    mae_base = tot_err_base / tot_n
    mejora_glob = 100.0 * (mae_base - mae_est) / mae_base
    lineas.append(
        f"| **Global** | **{mae_est:.1f}** | **{mae_base:.1f}** | **{mejora_glob:.0f} % menos** | "
        f"**{100.0*tot_ok_est/tot_n:.0f} %** | **{100.0*tot_ok_base/tot_n:.0f} %** |"
    )

    lineas.append("")
    lineas.append(
        "- El estimador entrena solo con el tramo de entrenamiento y se mide sobre el "
        "de prueba, que no vio (US-A6). La línea base no entrena: usa la estimación "
        "cruda del usuario sobre el mismo tramo de prueba."
    )
    lineas.append(
        "- Los datos son sintéticos (US-A4), con sesgos de estimación conocidos. "
        "Complementan los registros reales (US-D2); no los reemplazan."
    )
    lineas.append(
        "- MAE = error absoluto medio en minutos (más bajo, mejor). "
        f"\"A tiempo\" = predicción dentro de ±{int(MARGEN_A_TIEMPO*100)} % de la duración real."
    )

    # Desglose por tipo del perfil que subestima programación: muestra que el
    # aprendizaje ayuda MUCHO donde hay sesgo fuerte y poco donde el usuario ya acierta.
    perfil_sesgado = PERFILES["subestima_programacion"].generar(N_POR_PERFIL, SEMILLA)
    por_tipo = evaluar_por_tipo(perfil_sesgado)
    lineas.append("")
    lineas.append("## Desglose por tipo — perfil que subestima programación")
    lineas.append("")
    lineas.append(
        "El promedio global diluye el efecto porque mezcla tipos con y sin sesgo. "
        "Separando por tipo se ve dónde el aprendizaje realmente corrige:"
    )
    lineas.append("")
    lineas.append("| Tipo | MAE estimador (min) | MAE línea base (min) | Mejora |")
    lineas.append("|---|---:|---:|---:|")
    for tipo, (est, base) in por_tipo.items():
        mejora = 100.0 * (base.mae - est.mae) / base.mae if base.mae else 0.0
        lineas.append(f"| {tipo} | {est.mae:.1f} | {base.mae:.1f} | {mejora:.0f} % menos |")
    lineas.append("")
    lineas.append(
        "En `programacion`, donde el usuario estima ~60 % de lo real, el estimador "
        "corrige el grueso del sesgo. En los tipos donde el usuario ya estima bien, "
        "apenas cambia, y en alguno puede quedar marginalmente por debajo: cuando no "
        "hay sesgo que corregir, mezclar la estimación del usuario con una media "
        "aprendida que aún tiene ruido de muestra no aporta y puede añadir algo de "
        "error. Es un límite conocido del método (ver US-D3), no un fallo: el "
        "estimador gana donde hay algo que aprender y es casi neutro donde no."
    )
    return "\n".join(lineas) + "\n"


def main() -> None:
    resultados = correr()
    reporte = _formato_reporte(resultados)
    print(reporte)

    # Chequeo de sanidad: aprender debe ayudar en el promedio global.
    tot_e = sum(est.mae * est.n for est, _ in resultados.values())
    tot_b = sum(base.mae * base.n for _, base in resultados.values())
    assert tot_e < tot_b, "El estimador debería tener menos error global que la línea base"

    if "--guardar" in sys.argv:
        ruta = "docs/evaluacion_estimador.md"
        with open(ruta, "w", encoding="utf-8") as f:
            f.write(reporte)
        print(f"Reporte guardado en {ruta}")


if __name__ == "__main__":
    main()
