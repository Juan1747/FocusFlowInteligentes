import { esMismoDia, fmtHora } from './formato.js'

const minutosDelDia = (fecha) => fecha.getHours() * 60 + fecha.getMinutes()

/**
 * Un día como columna de agenda: horas a la izquierda, tiempo libre rayado y
 * tareas en su hora. Sirve para la agenda (tareas elegibles) y para ver los
 * bloques libres mientras se editan.
 *
 * libres: [{ inicio: Date, fin: Date }]
 * tareas: [{ id, nombre, inicio: Date, fin: Date, riesgo, enCurso, detalle }]
 */
export default function LineaDia({ dia, libres = [], tareas = [], elegida, alElegir, ahora = new Date() }) {
  const esHoy = esMismoDia(dia, ahora)
  const extremos = [
    ...libres.flatMap((b) => [b.inicio, b.fin]),
    ...tareas.flatMap((t) => [t.inicio, t.fin]),
  ]
  // Solo las horas que importan: una hora antes del primer bloque y una después
  // del último. Sin nada ese día, una jornada de 7:00 a 22:00.
  const desde = extremos.length ? Math.max(0, Math.min(...extremos.map((f) => f.getHours())) - 1) : 7
  const hasta = extremos.length
    ? Math.min(24, Math.max(...extremos.map((f) => f.getHours() + (f.getMinutes() ? 1 : 0))) + 1)
    : 22
  const horas = hasta - desde
  const arriba = (fecha) => `calc(${(minutosDelDia(fecha) - desde * 60) / 60} * var(--hora))`
  const alto = (a, b) => `calc(${Math.max(20, (b - a) / 60000) / 60} * var(--hora))`
  const marcas = Array.from({ length: horas + 1 }, (_, i) => desde + i)
  const ahoraVisible = esHoy && ahora.getHours() >= desde && ahora.getHours() < hasta

  return (
    <div className="linea-dia" style={{ '--horas': horas }}>
      <div className="linea-horas" aria-hidden="true">
        {marcas.slice(0, -1).map((h) => (
          <span key={h} style={{ top: `calc(${h - desde} * var(--hora))` }}>
            {h}:00
          </span>
        ))}
      </div>
      <div className="linea-pista">
        {libres.map((b, i) => (
          <div
            key={i}
            className="linea-libre"
            style={{ top: arriba(b.inicio), height: alto(b.inicio, b.fin) }}
            title={`Libre ${fmtHora(b.inicio)} – ${fmtHora(b.fin)}`}
          />
        ))}
        {tareas.map((t) => {
          const clase = `linea-tarea ${t.riesgo ? 'en-riesgo' : ''} ${t.enCurso ? 'en-curso' : ''} ${
            elegida === t.id ? 'elegida' : ''
          }`
          const estilo = { top: arriba(t.inicio), height: alto(t.inicio, t.fin) }
          const contenido = (
            <>
              <span className="linea-tarea-nombre">{t.nombre}</span>
              <span className="linea-tarea-hora">
                {fmtHora(t.inicio)} – {fmtHora(t.fin)}
                {t.detalle && <> · {t.detalle}</>}
              </span>
            </>
          )
          return alElegir ? (
            <button
              key={t.id}
              type="button"
              className={clase}
              style={estilo}
              aria-pressed={elegida === t.id}
              onClick={() => alElegir(t.id)}
            >
              {contenido}
            </button>
          ) : (
            <div key={t.id} className={clase} style={estilo}>
              {contenido}
            </div>
          )
        })}
        {ahoraVisible && (
          <div className="linea-ahora" style={{ top: arriba(ahora) }}>
            <span>Ahora</span>
          </div>
        )}
      </div>
    </div>
  )
}
