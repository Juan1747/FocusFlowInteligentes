import { useEffect, useState } from 'react'
import { editarTarea, terminarTarea } from '../api.js'
import { CajaError, Cargando, Encabezado, ReglaDia, Vacio } from '../componentes.jsx'
import TarjetaTarea, { textoRiesgo } from '../TarjetaTarea.jsx'
import {
  aIsoLocal,
  desdeIso,
  esMismoDia,
  etiquetaTipo,
  fmtDuracion,
  fmtFechaHora,
  fmtHora,
  minutosEntre,
  minutosReservados,
} from '../formato.js'
import { useAgenda } from '../useAgenda.js'

// Hora real de inicio, guardada al pulsar "Empezar" (el backend solo recibe
// inicio y fin juntos, al terminar).
const claveInicio = (id) => `focusflow:inicio:${id}`

/** US-B5: el día del usuario, con el estado de cada tarea. */
export default function Hoy({ ir, avisar, setReplanificacion }) {
  const { datos, indices, error, cargando, recargar } = useAgenda()
  const [terminando, setTerminando] = useState(null) // id de la tarea con el formulario abierto
  const [errorAccion, setErrorAccion] = useState(null)

  if (cargando && !datos) return <Cargando texto="Armando tu agenda…" />
  if (error) return <CajaError error={error} alReintentar={recargar} />

  const hoy = new Date()
  const { tareaPorId, riesgoPorId, sinEspacio, agendaOrdenada } = indices
  const deHoy = agendaOrdenada.filter((a) => esMismoDia(a.inicioFecha, hoy))
  const enCurso = datos.tareas.filter((t) => t.estado === 'en_progreso')
  const enRiesgo = datos.plan.en_riesgo.length
  const despues = agendaOrdenada.length - deHoy.length
  const proximas = agendaOrdenada.filter((a) => a.inicioFecha > hoy && !esMismoDia(a.inicioFecha, hoy)).slice(0, 6)
  const minutosHoy = deHoy.reduce((s, a) => s + minutosEntre(a.inicioFecha, a.finFecha), 0)

  async function empezar(tarea) {
    setErrorAccion(null)
    try {
      localStorage.setItem(claveInicio(tarea.id), aIsoLocal(new Date()))
      await editarTarea(tarea.id, { estado: 'en_progreso' })
      avisar(`Empezaste "${tarea.nombre}".`)
      recargar()
    } catch (e) {
      setErrorAccion(e)
    }
  }

  async function terminar(tarea, inicio, fin) {
    setErrorAccion(null)
    const nombres = Object.fromEntries(datos.tareas.map((t) => [t.id, t.nombre]))
    try {
      const resultado = await terminarTarea(tarea.id, inicio, fin)
      localStorage.removeItem(claveInicio(tarea.id))
      setReplanificacion({
        momento: aIsoLocal(new Date()),
        tarea: { id: tarea.id, nombre: tarea.nombre, tipo: tarea.tipo },
        estimadoMin: tarea.estimacion_usuario_min,
        realMin: minutosEntre(inicio, fin),
        antes: datos.plan,
        despues: resultado,
        nombres,
      })
      ir('replanificacion')
    } catch (e) {
      setErrorAccion(e)
    }
  }

  const acciones = (tarea, item) => (
    <>
      <div className="acciones">
        <button
          type="button"
          className="boton"
          aria-expanded={terminando === tarea.id}
          onClick={() => setTerminando(terminando === tarea.id ? null : tarea.id)}
        >
          Terminar
        </button>
        {tarea.estado === 'pendiente' && (
          <button type="button" className="boton secundario" onClick={() => empezar(tarea)}>
            Empezar ahora
          </button>
        )}
      </div>
      {terminando === tarea.id && (
        <FormularioTerminar
          tarea={tarea}
          item={item}
          alCancelar={() => setTerminando(null)}
          alTerminar={terminar}
        />
      )}
    </>
  )

  const tarjeta = (tarea, item) => (
    <TarjetaTarea
      key={tarea.id}
      tarea={tarea}
      item={item}
      estimacion={datos.estimaciones.get(tarea.id)}
      holgura={riesgoPorId.get(tarea.id)}
      sinEspacio={!item && tarea.estado !== 'terminada'}
    >
      {acciones(tarea, item)}
    </TarjetaTarea>
  )

  return (
    <section>
      <Encabezado
        titulo="Hoy"
        acciones={
          <button type="button" className="boton secundario" onClick={recargar} disabled={cargando}>
            {cargando ? 'Actualizando…' : 'Actualizar'}
          </button>
        }
      >
        {hoy.toLocaleDateString('es-CO', { weekday: 'long', day: 'numeric', month: 'long' })}
      </Encabezado>

      <div className="con-lateral">
      <div>
      <ReglaDia
        items={deHoy.map((a) => ({ ...a, nombre: tareaPorId.get(a.tarea_id)?.nombre }))}
        bloques={datos.bloques
          .map((b) => ({ inicio: desdeIso(b.inicio), fin: desdeIso(b.fin) }))
          .filter((b) => esMismoDia(b.inicio, hoy))}
        enCurso={new Set(enCurso.map((t) => t.id))}
        enRiesgo={riesgoPorId}
        ahora={hoy}
      />

      <p className="resumen-dia">
        {deHoy.length ? (
          <>
            Hoy tienes <strong>{deHoy.length} tarea{deHoy.length === 1 ? '' : 's'}</strong> agendada
            {deHoy.length === 1 ? '' : 's'} y <strong>{fmtDuracion(minutosHoy)}</strong> de trabajo.
          </>
        ) : (
          <>Hoy no tienes trabajo agendado.</>
        )}{' '}
        {enRiesgo ? (
          <strong className="riesgo-texto">
            {enRiesgo === 1 ? 'Una tarea está' : `${enRiesgo} tareas están`} en riesgo de no llegar a su plazo.
          </strong>
        ) : (
          deHoy.length > 0 && 'Todo llega a tiempo.'
        )}
      </p>

      <CajaError error={errorAccion} />

      {enCurso.length > 0 && (
        <>
          <h2>En curso</h2>
          {enCurso.map((t) => (
            <EnCurso
              key={t.id}
              tarea={t}
              item={indices.itemPorId.get(t.id)}
              estimacion={datos.estimaciones.get(t.id)}
              holgura={riesgoPorId.get(t.id)}
            >
              {acciones(t, indices.itemPorId.get(t.id))}
            </EnCurso>
          ))}
        </>
      )}

      <h2>Tu agenda de hoy</h2>
      {deHoy.filter((a) => !enCurso.some((t) => t.id === a.tarea_id)).length ? (
        <div className="itinerario">
          {deHoy
            .filter((a) => !enCurso.some((t) => t.id === a.tarea_id))
            .map((a) => tarjeta(tareaPorId.get(a.tarea_id), a))}
        </div>
      ) : (
        <Vacio
          titulo={datos.pendientes.length ? 'No queda nada agendado para hoy.' : 'No tienes tareas pendientes.'}
          accion={
            <div className="acciones">
              <button type="button" className="boton" onClick={() => ir('nueva')}>
                Registrar una tarea
              </button>
              <button type="button" className="boton secundario" onClick={() => ir('bloques')}>
                Declarar tiempo libre
              </button>
            </div>
          }
        >
          {datos.pendientes.length
            ? 'Si quieres avanzar hoy, declara un bloque libre para lo que queda del día.'
            : 'Registra lo que tienes que hacer y FocusFlow arma la agenda.'}
        </Vacio>
      )}

      </div>

      <aside className="lateral" aria-label="Lo que viene">
        <div className="lateral-seccion">
          <h3>Lo que viene</h3>
          {proximas.length ? (
            <ul className="filas">
              {proximas.map((a) => (
                <li key={a.tarea_id}>
                  <button type="button" className="fila" onClick={() => ir('agenda')}>
                    <span className="fila-nombre">{tareaPorId.get(a.tarea_id)?.nombre}</span>
                    <span className={`fila-meta ${riesgoPorId.has(a.tarea_id) ? 'texto-riesgo' : ''}`}>
                      {fmtFechaHora(a.inicioFecha)} · {fmtDuracion(minutosEntre(a.inicioFecha, a.finFecha))}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="ayuda">Nada agendado para los próximos días.</p>
          )}
          {despues > proximas.length && (
            <p className="ayuda">y {despues - proximas.length} más.</p>
          )}
        </div>

        {sinEspacio.length > 0 && (
          <div className="lateral-seccion">
            <h3>No caben en tu tiempo libre</h3>
            <ul className="filas">
              {sinEspacio.map((t) => (
                <li key={t.id} className="fila fila-quieta">
                  <span className="fila-nombre">{t.nombre}</span>
                  <span className="fila-meta">vence {fmtFechaHora(t.limite)}</span>
                </li>
              ))}
            </ul>
            <button type="button" className="boton secundario" onClick={() => ir('bloques')}>
              Declarar tiempo libre
            </button>
          </div>
        )}

        <button type="button" className="boton" onClick={() => ir('agenda')}>
          Ver la agenda completa
        </button>
      </aside>
      </div>
    </section>
  )
}

/** Horas reales de inicio y fin (US-C4). Editables, para registrar lo que pasó
 * de verdad o para simular un atraso en la demo. */
function FormularioTerminar({ tarea, item, alCancelar, alTerminar }) {
  const guardado = localStorage.getItem(claveInicio(tarea.id))
  const ahora = new Date()
  const inicioSugerido = guardado
    ? desdeIso(guardado)
    : item && item.inicioFecha < ahora
      ? item.inicioFecha
      : new Date(ahora.getTime() - tarea.estimacion_usuario_min * 60000)

  const [inicio, setInicio] = useState(aIsoLocal(inicioSugerido))
  const [fin, setFin] = useState(aIsoLocal(ahora))
  const [enviando, setEnviando] = useState(false)

  const duracion = minutosEntre(inicio, fin)
  const valido = duracion > 0

  async function enviar(evento) {
    evento.preventDefault()
    if (!valido) return
    setEnviando(true)
    await alTerminar(tarea, desdeIso(inicio), desdeIso(fin))
    setEnviando(false)
  }

  return (
    <form className="formulario-terminar" onSubmit={enviar}>
      <div className="fila-campos">
        <label>
          Empezaste
          <input type="datetime-local" value={inicio} onChange={(e) => setInicio(e.target.value)} required />
        </label>
        <label>
          Terminaste
          <input type="datetime-local" value={fin} onChange={(e) => setFin(e.target.value)} required />
        </label>
      </div>
      <p className={`ayuda ${valido ? '' : 'texto-error'}`}>
        {valido
          ? `Duración real: ${fmtDuracion(duracion)} (estimaste ${fmtDuracion(tarea.estimacion_usuario_min)}).`
          : 'La hora de fin debe ser posterior a la de inicio.'}
      </p>
      <div className="acciones">
        <button type="submit" className="boton" disabled={!valido || enviando}>
          {enviando ? 'Replanificando…' : 'Registrar y replanificar'}
        </button>
        <button type="button" className="boton fantasma" onClick={alCancelar}>
          Cancelar
        </button>
      </div>
    </form>
  )
}

/**
 * La tarea que el usuario tiene entre manos: cuánto lleva contra lo que
 * FocusFlow reservó y dónde queda el plazo, sobre una misma escala.
 */
function EnCurso({ tarea, item, estimacion, holgura, children }) {
  const [ahora, setAhora] = useState(() => new Date())
  useEffect(() => {
    const t = setInterval(() => setAhora(new Date()), 30000)
    return () => clearInterval(t)
  }, [])

  const guardado = localStorage.getItem(claveInicio(tarea.id))
  const inicio = guardado ? desdeIso(guardado) : item?.inicioFecha ?? ahora
  const reservada = minutosReservados(estimacion, tarea.estimacion_usuario_min)
  const llevas = Math.max(0, minutosEntre(inicio, ahora))
  const hastaPlazo = minutosEntre(inicio, desdeIso(tarea.limite))
  const plazoCerca = hastaPlazo > 0 && hastaPlazo <= reservada * 2
  const escala = Math.max(reservada, llevas, plazoCerca ? hastaPlazo : 0) * 1.05
  const pct = (m) => `${Math.min(100, (m / escala) * 100)}%`
  const pasado = llevas > reservada
  const riesgo = textoRiesgo(holgura, false)

  return (
    <article className={`foco ${riesgo ? 'en-riesgo' : ''}`}>
      <p className="foco-desde">
        Empezaste a las {fmtHora(inicio)} · {etiquetaTipo(tarea.tipo).toLowerCase()} · vence{' '}
        {fmtFechaHora(tarea.limite).replace(/^Hoy/, 'hoy').replace(/^Mañana/, 'mañana')}
      </p>
      <h3 className="foco-titulo">{tarea.nombre}</h3>

      <div className="foco-escala" role="img" aria-label={`Llevas ${fmtDuracion(llevas)} de ${fmtDuracion(reservada)} reservados`}>
        <span className="foco-reservado" style={{ width: pct(reservada) }} />
        <span className={`foco-llevas ${pasado ? 'pasado' : ''}`} style={{ width: pct(llevas) }} />
        {plazoCerca && (
          <span className="foco-plazo" style={{ left: pct(hastaPlazo) }}>
            <span>Plazo {fmtHora(desdeIso(tarea.limite))}</span>
          </span>
        )}
      </div>

      <p className="foco-cifras">
        <span className="foco-llevas-texto">{fmtDuracion(llevas)}</span>
        {pasado ? (
          <> llevas, {fmtDuracion(llevas - reservada)} más de los {fmtDuracion(reservada)} reservados.</>
        ) : (
          <> de {fmtDuracion(reservada)} reservados. Te quedan {fmtDuracion(reservada - llevas)}.</>
        )}
      </p>
      {riesgo && <p className="tarea-riesgo">{riesgo}</p>}
      {children}
    </article>
  )
}
