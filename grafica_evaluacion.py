"""US-A8: gráfica del estimador contra la línea base (datos SINTÉTICOS).

Uso:  python grafica_evaluacion.py   ->  docs/grafica_estimador.svg
Solo biblioteca estándar; las cifras salen de evaluacion_estimador.correr().
"""
from pathlib import Path

from evaluacion_estimador import correr

ETIQUETAS = {
    "subestima_programacion": "Subestima programación",
    "rinde_menos_de_noche": "Rinde menos de noche",
    "estima_bien_con_ruido": "Estima bien, con ruido",
}


def main():
    filas = [(ETIQUETAS.get(n, n), base.mae, est.mae) for n, (est, base) in correr().items()]
    escala = 520 / max(max(b, e) for _, b, e in filas)
    s = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540" '
        'viewBox="0 0 960 540" font-family="Arial, sans-serif" fill="#1f2933">',
        '<rect width="960" height="540" fill="#fff"/>',
        '<text x="40" y="52" font-size="30" font-weight="bold">Aprender reduce el error de estimación</text>',
        '<text x="40" y="82" font-size="17">Error medio en minutos (menos es mejor) · perfiles sintéticos, tramo de prueba</text>',
        '<rect x="40" y="102" width="18" height="18" fill="#9aa5b1"/><text x="66" y="117" font-size="17">Sin aprender (línea base)</text>',
        '<rect x="320" y="102" width="18" height="18" fill="#2563eb"/><text x="346" y="117" font-size="17">FocusFlow</text>',
    ]
    for i, (nombre, base, est) in enumerate(filas):
        y = 150 + i * 125
        s.append(f'<text x="40" y="{y + 12}" font-size="19" font-weight="bold">{nombre}</text>')
        for j, (valor, color) in enumerate(((base, "#9aa5b1"), (est, "#2563eb"))):
            yy = y + 24 + j * 38
            s.append(f'<rect x="260" y="{yy}" width="{valor * escala:.0f}" height="32" fill="{color}"/>')
            s.append(f'<text x="{268 + valor * escala:.0f}" y="{yy + 23}" font-size="20">{valor:.1f} min</text>')
    s.append("</svg>")
    destino = Path(__file__).with_name("docs") / "grafica_estimador.svg"
    destino.write_text("\n".join(s), encoding="utf-8")
    print(f"Gráfica guardada en {destino}")


if __name__ == "__main__":
    main()
