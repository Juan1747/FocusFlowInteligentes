import {
  ESTADOS,
  etiquetaPrioridad,
  etiquetaTipo,
  fmtDuracion,
  fmtFechaHora,
  fmtHora,
  minutosEntre,
  minutosReservados,
  textoHolgura,
} from './formato.js'

/** Texto del riesgo (US-B4): siempre con los minutos, no solo color. */
export function textoRiesgo(holgura, sinEspacio) {
  if (sinEspacio) return 'Sin espacio en la agenda'
  if (holgura === undefined || holgura === null) return null
  return `${holgura < 0 ? 'Atrasada' : 'Justa'}: ${textoHolgura(holgura)}`
}

/**
 * Cuánto tiempo reserva FocusFlow: la parte sólida es lo más probable y la
 * clara el margen por la incertidumbre. Una marca indica lo que dijo el
 * usuario y la confianza del estimador (US-A7) va dicha en palabras.
 */
export function Reserva({ tuya, estimacion }) {
  const reservada = minutosReservados(estimacion, tuya)
  if (!reservada) return null
  const probable = Math.min(estimacion?.duracion_esperada_min ?? reservada, reservada)
  const escala = Math.max(tuya || 0, reservada)
  const n = estimacion?.n_observaciones ?? 0
  const corrige = tuya && reservada !== tuya
  const conMargen = reservada > probable
  return (
    <div className="reserva">
      <div
        className="reserva-barra"
        role="img"
        aria-label={`FocusFlow reserva ${fmtDuracion(reservada)}${conMargen ? `, lo más probable es ${fmtDuracion(probable)}` : ''}${corrige ? `; tú dijiste ${fmtDuracion(tuya)}` : ''}`}
      >
        <span className="reserva-margen" style={{ width: `${(reservada / escala) * 100}%` }} />
        <span className="reserva-relleno" style={{ width: `${(probable / escala) * 100}%` }} />
        {corrige && <span className="reserva-tuya" style={{ left: `${(tuya / escala) * 100}%` }} />}
      </div>
      <p className="reserva-texto">
        <strong>{fmtDuracion(reservada)} reservados</strong>
        {conMargen && <> · lo más probable {fmtDuracion(probable)}</>}
        {corrige && <> · tú dijiste {fmtDuracion(tuya)}</>}
        {estimacion && (
          <span
            className={`reserva-confianza nivel-${estimacion.confianza}`}
            title={n === 0 ? 'Sin historial de este tipo: se usa tu estimación' : `Basado en ${n} tarea${n === 1 ? '' : 's'} de este tipo`}
          >
            {' '}
            · confianza {estimacion.confianza}
          </span>
        )}
      </p>
    </div>
  )
}

/**
 * Una tarea como fila de itinerario: hora a la izquierda, un nodo sobre la
 * línea del día y el contenido. El riesgo es lo único que se destaca.
 */
export default function TarjetaTarea({
  tarea,
  item,
  estimacion,
  holgura,
  sinEspacio = false,
  mostrarDia = false,
  children,
}) {
  const riesgo = textoRiesgo(holgura, sinEspacio)
  const duracion = item ? minutosEntre(item.inicioFecha, item.finFecha) : null

  return (
    <article className={`tarea ${riesgo ? 'en-riesgo' : ''} ${holgura < 0 || sinEspacio ? 'atrasada' : ''} estado-${tarea.estado}`}>
      <div className="tarea-hora">
        {item ? (
          <>
            {mostrarDia && <span className="hora-dia">{fmtFechaHora(item.inicioFecha).split(',')[0]}</span>}
            <span className="hora-inicio">{fmtHora(item.inicioFecha)}</span>
            <span className="hora-fin">
              {fmtHora(item.finFecha)}
              {duracion ? <span className="hora-duracion"> · {fmtDuracion(duracion)}</span> : null}
            </span>
          </>
        ) : (
          <span className="hora-inicio">Sin hora</span>
        )}
      </div>
      <span className="tarea-nodo" aria-hidden="true" />
      <div className="tarea-cuerpo">
        <h3 className="tarea-titulo">{tarea.nombre}</h3>
        {riesgo && <p className="tarea-riesgo">{riesgo}</p>}
        <p className="tarea-meta">
          {etiquetaTipo(tarea.tipo)} · prioridad {etiquetaPrioridad(tarea.prioridad).toLowerCase()} · vence{' '}
          {fmtFechaHora(tarea.limite).replace(/^Hoy/, 'hoy').replace(/^Mañana/, 'mañana')}
          {tarea.estado !== 'pendiente' && <> · {ESTADOS[tarea.estado].toLowerCase()}</>}
        </p>
        <Reserva tuya={tarea.estimacion_usuario_min} estimacion={estimacion} />
        {children}
      </div>
    </article>
  )
}
