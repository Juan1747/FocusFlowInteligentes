import { useState } from 'react'
import { CajaError, Cargando, Encabezado, Vacio } from '../componentes.jsx'
import LineaDia from '../LineaDia.jsx'
import TarjetaTarea from '../TarjetaTarea.jsx'
import {
  claveDia,
  desdeIso,
  diaDesdeClave,
  esMismoDia,
  fmtDuracion,
  fmtFechaHora,
  fmtHora,
  minutosEntre,
  minutosReservados,
  sumarDias,
  textoHolgura,
} from '../formato.js'
import { useAgenda } from '../useAgenda.js'

/** Lunes de la semana que contiene `fecha`. */
function lunesDe(fecha) {
  const d = new Date(fecha)
  d.setHours(0, 0, 0, 0)
  return sumarDias(d, -((d.getDay() + 6) % 7))
}

function agrupar(lista, clave) {
  const mapa = new Map()
  for (const x of lista) {
    const k = clave(x)
    if (!mapa.has(k)) mapa.set(k, [])
    mapa.get(k).push(x)
  }
  return mapa
}

const fechaLarga = (fecha) => {
  const t = fecha.toLocaleDateString('es-CO', { weekday: 'long', day: 'numeric', month: 'long' })
  return t.charAt(0).toUpperCase() + t.slice(1)
}

/**
 * US-B6 + US-B4: la agenda que propone el planificador, como calendario. Se
 * elige un día de la semana (por defecto hoy) y se ve hora a hora; al tocar
 * una tarea, su detalle aparece en la columna lateral.
 */
export default function AgendaPropuesta({ ir }) {
  const { datos, indices, error, cargando, recargar } = useAgenda()
  const [dia, setDia] = useState(() => claveDia(new Date()))
  const [elegida, setElegida] = useState(null)

  if (cargando && !datos) return <Cargando texto="El planificador está armando tu agenda…" />
  if (error) return <CajaError error={error} alReintentar={recargar} />

  const ahora = new Date()
  const { tareaPorId, itemPorId, riesgoPorId, sinEspacio, agendaOrdenada } = indices
  const tareasPorDia = agrupar(agendaOrdenada, (a) => claveDia(a.inicioFecha))
  const libresPorDia = agrupar(
    datos.bloques.map((b) => ({ inicio: desdeIso(b.inicio), fin: desdeIso(b.fin) })),
    (b) => claveDia(b.inicio),
  )

  const fecha = diaDesdeClave(dia)
  const lunes = lunesDe(fecha)
  const semana = Array.from({ length: 7 }, (_, i) => sumarDias(lunes, i))
  const itemsDia = tareasPorDia.get(dia) ?? []
  const libresDia = libresPorDia.get(dia) ?? []
  const minutosTareas = itemsDia.reduce((s, a) => s + minutosEntre(a.inicioFecha, a.finFecha), 0)
  const minutosLibres = libresDia.reduce((s, b) => s + minutosEntre(b.inicio, b.fin), 0)
  const enRiesgo = datos.plan.en_riesgo
  const atrasadas = enRiesgo.filter((r) => r.holgura_min < 0).length
  const proximo = agendaOrdenada.find((a) => a.inicioFecha >= sumarDias(lunes, 7))
  const tareaElegida = elegida ? tareaPorId.get(elegida) : null

  const irA = (clave) => {
    setDia(clave)
    setElegida(null)
  }

  return (
    <section>
      <Encabezado
        titulo="Agenda"
        acciones={
          <button type="button" className="boton secundario" onClick={recargar} disabled={cargando}>
            {cargando ? 'Recalculando…' : 'Recalcular'}
          </button>
        }
      >
        Propuesta a las {fmtHora(datos.calculadaEn)} con tus bloques libres. Cada tarea va entera en un
        bloque, con 15 min de descanso entre tareas.
      </Encabezado>

      <div className="semana-nav">
        <button
          type="button"
          className="boton secundario"
          onClick={() => irA(claveDia(sumarDias(lunes, -7)))}
          aria-label="Semana anterior"
        >
          ‹
        </button>
        <div className="semana semana-7" role="tablist" aria-label="Día de la semana">
          {semana.map((d) => {
            const clave = claveDia(d)
            const items = tareasPorDia.get(clave) ?? []
            const conRiesgo = items.some((a) => riesgoPorId.has(a.tarea_id))
            return (
              <button
                key={clave}
                type="button"
                role="tab"
                aria-selected={clave === dia}
                className={`dia ${clave === dia ? 'elegido' : ''} ${esMismoDia(d, ahora) ? 'es-hoy' : ''}`}
                onClick={() => irA(clave)}
              >
                <span className="dia-nombre">
                  {d.toLocaleDateString('es-CO', { weekday: 'short' }).replace('.', '')}
                  {esMismoDia(d, ahora) && <span className="dia-hoy"> · hoy</span>}
                </span>
                <span className="dia-numero">{d.getDate()}</span>
                <span className={`dia-total ${conRiesgo ? 'texto-riesgo' : ''}`}>
                  {items.length ? `${items.length} tarea${items.length === 1 ? '' : 's'}` : '—'}
                </span>
              </button>
            )
          })}
        </div>
        <button
          type="button"
          className="boton secundario"
          onClick={() => irA(claveDia(sumarDias(lunes, 7)))}
          aria-label="Semana siguiente"
        >
          ›
        </button>
      </div>

      <div className="con-lateral">
        <div>
          <div className="dia-cabecera">
            <h2>{fechaLarga(fecha)}</h2>
            <p className="ayuda">
              {itemsDia.length
                ? `${itemsDia.length} tarea${itemsDia.length === 1 ? '' : 's'}, ${fmtDuracion(minutosTareas)} de trabajo`
                : 'Sin tareas'}
              {' · '}
              {minutosLibres ? `${fmtDuracion(minutosLibres)} libres` : 'sin tiempo libre declarado'}
            </p>
            {!esMismoDia(fecha, ahora) && (
              <button type="button" className="enlace" onClick={() => irA(claveDia(ahora))}>
                Volver a hoy
              </button>
            )}
          </div>

          {itemsDia.length || libresDia.length ? (
            <LineaDia
              dia={fecha}
              libres={libresDia}
              tareas={itemsDia.map((a) => {
                const t = tareaPorId.get(a.tarea_id)
                return {
                  id: a.tarea_id,
                  nombre: t?.nombre,
                  inicio: a.inicioFecha,
                  fin: a.finFecha,
                  riesgo: riesgoPorId.has(a.tarea_id),
                  enCurso: t?.estado === 'en_progreso',
                  detalle: riesgoPorId.has(a.tarea_id) ? textoHolgura(riesgoPorId.get(a.tarea_id)) : null,
                }
              })}
              elegida={elegida}
              alElegir={(id) => setElegida(id === elegida ? null : id)}
              ahora={ahora}
            />
          ) : (
            <Vacio
              titulo="Nada planeado este día."
              accion={
                <div className="acciones">
                  <button type="button" className="boton" onClick={() => ir('bloques')}>
                    Declarar tiempo libre
                  </button>
                  {proximo && (
                    <button type="button" className="boton secundario" onClick={() => irA(claveDia(proximo.inicioFecha))}>
                      Ir a la próxima tarea
                    </button>
                  )}
                </div>
              }
            >
              Sin tiempo libre declarado no hay dónde ubicar tareas.
            </Vacio>
          )}
        </div>

        <aside className="lateral" aria-label="Detalle">
          <div
            className={`caja ${datos.plan.factible && !enRiesgo.length ? 'caja-ok' : 'caja-alerta'}`}
            role="status"
          >
            {datos.pendientes.length === 0 ? (
              <p>No tienes tareas pendientes.</p>
            ) : datos.plan.factible ? (
              enRiesgo.length ? (
                <p>
                  Todo cabe, pero <strong>{enRiesgo.length}</strong> tarea{enRiesgo.length === 1 ? '' : 's'} en
                  riesgo{atrasadas ? ` (${atrasadas} no llega${atrasadas === 1 ? '' : 'n'} a su plazo)` : ''}.
                </p>
              ) : (
                <p>Todas tus tareas caben y llegan a tiempo.</p>
              )
            ) : (
              <p>
                <strong>{sinEspacio.length}</strong> tarea{sinEspacio.length === 1 ? '' : 's'} no cabe
                {sinEspacio.length === 1 ? '' : 'n'} en tu tiempo libre.{' '}
                <button type="button" className="enlace" onClick={() => ir('bloques')}>
                  Agregar tiempo libre
                </button>
              </p>
            )}
          </div>

          {tareaElegida ? (
            <div className="lateral-seccion">
              <div className="lateral-titulo">
                <h3>Tarea elegida</h3>
                <button type="button" className="boton fantasma" onClick={() => setElegida(null)}>
                  Cerrar
                </button>
              </div>
              <TarjetaTarea
                tarea={tareaElegida}
                item={itemPorId.get(elegida)}
                estimacion={datos.estimaciones.get(elegida)}
                holgura={riesgoPorId.get(elegida)}
                sinEspacio={!itemPorId.has(elegida)}
              />
            </div>
          ) : (
            itemsDia.length > 0 && <p className="ayuda">Toca una tarea del día para ver su detalle.</p>
          )}

          {sinEspacio.length > 0 && (
            <div className="lateral-seccion">
              <h3>Sin espacio en la agenda</h3>
              <p className="ayuda">
                Ningún bloque es lo bastante largo (una tarea no se parte) o el tiempo ya lo ocupan tareas más
                urgentes.
              </p>
              <ul className="filas">
                {sinEspacio.map((t) => (
                  <li key={t.id}>
                    <button type="button" className="fila" onClick={() => setElegida(t.id)} aria-pressed={elegida === t.id}>
                      <span className="fila-nombre">{t.nombre}</span>
                      <span className="fila-meta">
                        {fmtDuracion(minutosReservados(datos.estimaciones.get(t.id), t.estimacion_usuario_min))} ·
                        vence {fmtFechaHora(t.limite)}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </aside>
      </div>
    </section>
  )
}
