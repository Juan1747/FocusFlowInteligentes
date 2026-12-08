// Piezas de interfaz compartidas por las cinco pantallas.

import { UMBRAL_RIESGO_MIN } from './constantes.js'
import { etiquetaPrioridad, etiquetaTipo, textoHolgura } from './formato.js'

export function Encabezado({ titulo, children, acciones }) {
  return (
    <div className="encabezado">
      <div>
        <h1>{titulo}</h1>
        {children && <p className="subtitulo">{children}</p>}
      </div>
      {acciones && <div className="encabezado-acciones">{acciones}</div>}
    </div>
  )
}

export function Cargando({ texto = 'Cargando…' }) {
  return (
    <div className="cargando" role="status">
      <span className="spinner" aria-hidden="true" />
      {texto}
    </div>
  )
}

export function CajaError({ error, alReintentar }) {
  if (!error) return null
  return (
    <div className="caja caja-error" role="alert">
      <strong>No se pudo completar la acción.</strong>
      <p>{error.message ?? String(error)}</p>
      {alReintentar && (
        <button type="button" className="boton secundario" onClick={alReintentar}>
          Reintentar
        </button>
      )}
    </div>
  )
}

export function Vacio({ titulo, children, accion }) {
  return (
    <div className="vacio">
      <p className="vacio-titulo">{titulo}</p>
      {children && <p>{children}</p>}
      {accion}
    </div>
  )
}

/** Nivel de confianza del estimador (US-A7), visible por tarea (US-B5). */
export function Confianza({ estimacion }) {
  if (!estimacion) return null
  const { confianza, n_observaciones: n } = estimacion
  const titulo =
    n === 0
      ? 'Sin historial de este tipo: se usa tu estimación'
      : `Basado en ${n} tarea${n === 1 ? '' : 's'} de este tipo`
  return (
    <span className={`insignia confianza-${confianza}`} title={titulo}>
      Confianza {confianza}
    </span>
  )
}

/** Marca de tarea en riesgo (US-B4): siempre con los minutos, no solo color. */
export function Riesgo({ holgura, sinEspacio = false }) {
  if (sinEspacio) {
    return <span className="insignia riesgo-alto">Sin espacio en la agenda</span>
  }
  if (holgura === undefined || holgura === null) return null
  const clase = holgura < 0 ? 'riesgo-alto' : 'riesgo-medio'
  return (
    <span
      className={`insignia ${clase}`}
      title={`En riesgo: menos de ${UMBRAL_RIESGO_MIN} min de margen sobre el plazo`}
    >
      {holgura < 0 ? 'Atrasada · ' : 'Justa · '}
      {textoHolgura(holgura)}
    </span>
  )
}

export function Tipo({ tipo }) {
  return <span className="insignia neutra">{etiquetaTipo(tipo)}</span>
}

export function Prioridad({ prioridad }) {
  return (
    <span className={`insignia prioridad-${Math.min(prioridad, 3)}`}>
      Prioridad {etiquetaPrioridad(prioridad).toLowerCase()}
    </span>
  )
}

/**
 * El día como una regla horizontal: tiempo libre rayado, tareas agendadas en
 * tinta (rojo si están en riesgo, amarillo si están en curso) y la línea de
 * "ahora". La lista de abajo dice lo mismo en texto; esto es la vista rápida.
 */
export function ReglaDia({ items, bloques, enCurso = new Set(), enRiesgo = new Map(), ahora = new Date() }) {
  const horas = [
    ahora.getHours(),
    ...items.flatMap((a) => [a.inicioFecha.getHours(), a.finFecha.getHours() + 1]),
    ...bloques.flatMap((b) => [b.inicio.getHours(), b.fin.getHours() + (b.fin.getMinutes() ? 1 : 0)]),
  ]
  const desde = Math.max(0, Math.min(7, ...horas))
  const hasta = Math.min(24, Math.max(22, ...horas))
  const base = new Date(ahora)
  base.setHours(desde, 0, 0, 0)
  const total = (hasta - desde) * 60
  const pos = (fecha) => Math.min(100, Math.max(0, ((fecha - base) / 60000 / total) * 100))
  const tramo = (a, b) => ({ left: `${pos(a)}%`, width: `${pos(b) - pos(a)}%` })
  const marcas = []
  for (let h = desde; h <= hasta; h += 1) marcas.push(h)

  return (
    <figure className="regla-dia" aria-label="Tu día, de hora en hora">
      <div className="regla-pista">
        {marcas.map((h) => (
          <span key={h} className="regla-hora" style={{ left: `${((h - desde) / (hasta - desde)) * 100}%` }} />
        ))}
        {bloques.map((b, i) => (
          <span key={i} className="regla-libre" style={tramo(b.inicio, b.fin)} />
        ))}
        {items.map((a) => (
          <span
            key={a.tarea_id}
            className={`regla-tarea ${enRiesgo.has(a.tarea_id) ? 'en-riesgo' : ''} ${enCurso.has(a.tarea_id) ? 'en-curso' : ''}`}
            style={tramo(a.inicioFecha, a.finFecha)}
            title={a.nombre}
          >
            {a.nombre}
          </span>
        ))}
        <span className="regla-ahora" style={{ left: `${pos(ahora)}%` }} title="Ahora" />
      </div>
      <div className="regla-escala" aria-hidden="true">
        {marcas
          .filter((h) => (h - desde) % 3 === 0)
          .map((h) => (
            <span key={h} style={{ left: `${((h - desde) / (hasta - desde)) * 100}%` }}>
              {h}:00
            </span>
          ))}
      </div>
      <figcaption className="regla-leyenda">
        <span><i className="muestra muestra-tarea" /> Tarea agendada</span>
        <span><i className="muestra muestra-libre" /> Tiempo libre</span>
        <span><i className="muestra muestra-ahora" /> Ahora</span>
      </figcaption>
    </figure>
  )
}
