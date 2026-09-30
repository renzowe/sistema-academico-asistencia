import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { useParams } from 'react-router-dom'
import AvisoExito from '../../components/common/AvisoExito'
import ConfirmarModal from '../../components/common/ConfirmarModal'
import { AlertaError, Campo } from '../../components/common/FormField'
import Modal from '../../components/common/Modal'
import PageHeader from '../../components/ui/PageHeader'
import Tabs from '../../components/ui/Tabs'
import BuscadorUsuario from '../../components/usuarios/BuscadorUsuario'
import { seccionesService } from '../../services/academic.service'
import { mensajeDeError } from '../../services/api'
import { vinculosService } from '../../services/vinculos.service'
import type { Seccion } from '../../types/academico.types'
import type { AsignacionDocente, Horario, HorarioPayload, Matricula } from '../../types/vinculos.types'
import { claseInput } from '../../utils/estilos'
import { formatearHora, nombreDia, ordenarHorarios, rangoHorario, DIAS_SEMANA } from '../../utils/horario'

type Pestana = 'estudiantes' | 'docentes' | 'horarios'

const PESTANAS: { id: Pestana; etiqueta: string }[] = [
  { id: 'estudiantes', etiqueta: 'Estudiantes matriculados' },
  { id: 'docentes', etiqueta: 'Docentes asignados' },
  { id: 'horarios', etiqueta: 'Horarios semanales' },
]

const botonAccion = 'btn-link'

/** Gestión de los vínculos de una sección: matrículas, docentes y horarios. */
export default function DetalleSeccionPage() {
  const { seccionId = '' } = useParams()
  const [seccion, setSeccion] = useState<Seccion | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [aviso, setAviso] = useState<string | null>(null)
  const [pestana, setPestana] = useState<Pestana>('estudiantes')
  // Número de matriculados, para mostrar el cupo ocupado en la cabecera
  const [matriculados, setMatriculados] = useState<number | null>(null)

  useEffect(() => {
    let cancelado = false
    seccionesService
      .obtener(seccionId)
      .then((s) => {
        if (!cancelado) setSeccion(s)
      })
      .catch((e) => {
        if (!cancelado) setError(mensajeDeError(e, 'No se pudo cargar la sección.'))
      })
    return () => {
      cancelado = true
    }
  }, [seccionId])

  return (
    <div className="space-y-6 animate-fade-in">
      {seccion ? (
        <PageHeader
          volver={{ to: '/admin/secciones', etiqueta: 'Secciones' }}
          titulo={`${seccion.curso.nombre} · Sección ${seccion.codigo}`}
          descripcion={
            <>
              {seccion.curso.codigo} · Periodo {seccion.periodo.nombre}
              {seccion.periodo.es_actual && ' (vigente)'} · Cupo{' '}
              {matriculados === null ? '…' : matriculados}/{seccion.capacidad_maxima}
            </>
          }
        />
      ) : (
        <PageHeader volver={{ to: '/admin/secciones', etiqueta: 'Secciones' }} titulo="Sección" />
      )}

      <AlertaError mensaje={error} />
      <AvisoExito mensaje={aviso} onCerrar={() => setAviso(null)} />

      {seccion && (
        <>
          <Tabs
            etiqueta="Vínculos de la sección"
            pestanas={PESTANAS.map((p) => ({ valor: p.id, etiqueta: p.etiqueta }))}
            activa={pestana}
            onCambiar={setPestana}
          />

          <div role="tabpanel" aria-label={PESTANAS.find((p) => p.id === pestana)!.etiqueta}>
            {pestana === 'estudiantes' && (
              <PestanaEstudiantes seccion={seccion} onAviso={setAviso} onTotal={setMatriculados} />
            )}
            {pestana === 'docentes' && <PestanaDocentes seccion={seccion} onAviso={setAviso} />}
            {pestana === 'horarios' && <PestanaHorarios seccion={seccion} onAviso={setAviso} />}
          </div>
        </>
      )}
    </div>
  )
}

/** Carga una lista al montar y permite recargarla. */
function useLista<T>(cargar: () => Promise<T[]>, mensaje: string) {
  const [items, setItems] = useState<T[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [version, setVersion] = useState(0)

  useEffect(() => {
    let cancelado = false
    cargar()
      .then((r) => {
        if (cancelado) return
        setItems(r)
        setError(null)
      })
      .catch((e) => {
        if (!cancelado) setError(mensajeDeError(e, mensaje))
      })
    return () => {
      cancelado = true
    }
  }, [cargar, mensaje, version])

  const recargar = useCallback(() => setVersion((v) => v + 1), [])
  return { items, error, recargar }
}

// --- Estudiantes -------------------------------------------------------------

function PestanaEstudiantes({
  seccion,
  onAviso,
  onTotal,
}: {
  seccion: Seccion
  onAviso: (m: string) => void
  onTotal: (n: number) => void
}) {
  const [incluirRetirados, setIncluirRetirados] = useState(false)
  const cargar = useCallback(
    () => vinculosService.estudiantes(seccion.id, incluirRetirados),
    [seccion.id, incluirRetirados],
  )
  const { items, error, recargar } = useLista(cargar, 'No se pudo cargar los estudiantes.')
  const [errorAccion, setErrorAccion] = useState<string | null>(null)
  const [paraRetirar, setParaRetirar] = useState<Matricula | null>(null)

  const activos = items?.filter((m) => m.estado === 'MATRICULADO') ?? []
  useEffect(() => {
    if (items) onTotal(items.filter((m) => m.estado === 'MATRICULADO').length)
  }, [items, onTotal])

  const matricular = async (estudianteId: string, nombre: string) => {
    setErrorAccion(null)
    try {
      await vinculosService.matricular(seccion.id, estudianteId)
      onAviso(`${nombre} fue matriculado(a).`)
      recargar()
    } catch (e) {
      setErrorAccion(mensajeDeError(e, 'No se pudo matricular al estudiante.'))
    }
  }

  const lleno = activos.length >= seccion.capacidad_maxima

  return (
    <div className="space-y-5 pt-4">
      <div className="card space-y-3">
        {lleno ? (
          <p className="text-sm text-amber-700">La sección alcanzó su capacidad máxima ({seccion.capacidad_maxima}).</p>
        ) : (
          <BuscadorUsuario
            rol="ESTUDIANTE"
            etiqueta="Matricular estudiante"
            excluirIds={activos.map((m) => m.estudiante.id)}
            onSeleccionar={(u) => matricular(u.id, `${u.nombres} ${u.apellidos}`)}
          />
        )}
        <AlertaError mensaje={errorAccion} />
      </div>

      <label className="flex items-center gap-2 text-sm text-ink-secondary cursor-pointer">
        <input
          type="checkbox"
          checked={incluirRetirados}
          onChange={(e) => setIncluirRetirados(e.target.checked)}
          className="rounded border-line bg-surface text-primary-600 focus:ring-primary-500"
        />
        Mostrar también retirados
      </label>

      <AlertaError mensaje={error} />
      <div className="overflow-hidden rounded-xl border border-line bg-surface shadow-card">
        <div className="overflow-x-auto">
          <table className="tabla">
            <thead>
              <tr>
                <th scope="col" className="px-4 py-3 font-medium">Estudiante</th>
                <th scope="col" className="px-4 py-3 font-medium">Correo</th>
                <th scope="col" className="px-4 py-3 font-medium">Documento</th>
                <th scope="col" className="px-4 py-3 font-medium">Estado</th>
                <th scope="col" className="px-4 py-3 font-medium text-right">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {items === null ? (
                <tr><td colSpan={5} className="px-4 py-8 text-center text-ink-muted">Cargando…</td></tr>
              ) : items.length === 0 ? (
                <tr><td colSpan={5} className="px-4 py-8 text-center text-ink-muted">No hay estudiantes matriculados.</td></tr>
              ) : (
                items.map((m) => (
                  <tr key={m.id}>
                    <td className="px-4 py-3 text-ink whitespace-nowrap">{m.estudiante.apellidos}, {m.estudiante.nombres}</td>
                    <td className="px-4 py-3 text-ink-secondary">{m.estudiante.email}</td>
                    <td className="px-4 py-3 text-ink-muted">{m.estudiante.numero_documento ?? '—'}</td>
                    <td className="px-4 py-3">
                      {m.estado === 'MATRICULADO' ? (
                        <span className="text-xs text-emerald-700">Matriculado</span>
                      ) : (
                        <span className="text-xs text-ink-muted">Retirado</span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      {m.estado === 'MATRICULADO' && (
                        <button
                          type="button"
                          onClick={() => setParaRetirar(m)}
                          className={`${botonAccion} text-amber-700 hover:bg-amber-50`}
                          aria-label={`Retirar a ${m.estudiante.nombres} ${m.estudiante.apellidos}`}
                        >
                          Retirar
                        </button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <ConfirmarModal
        abierto={paraRetirar !== null}
        titulo="Retirar estudiante"
        textoConfirmar="Sí, retirar"
        onCerrar={() => setParaRetirar(null)}
        onConfirmar={async () => {
          if (!paraRetirar) return
          await vinculosService.retirar(paraRetirar.id)
          onAviso(`${paraRetirar.estudiante.nombres} ${paraRetirar.estudiante.apellidos} fue retirado(a) de la sección.`)
          setParaRetirar(null)
          recargar()
        }}
      >
        <strong className="text-ink">
          {paraRetirar?.estudiante.nombres} {paraRetirar?.estudiante.apellidos}
        </strong>{' '}
        dejará de figurar en la sección. La matrícula se conserva como retirada y puede volver a matricularse.
      </ConfirmarModal>
    </div>
  )
}

// --- Docentes ----------------------------------------------------------------

function PestanaDocentes({ seccion, onAviso }: { seccion: Seccion; onAviso: (m: string) => void }) {
  const cargar = useCallback(() => vinculosService.docentes(seccion.id), [seccion.id])
  const { items, error, recargar } = useLista<AsignacionDocente>(cargar, 'No se pudo cargar los docentes.')
  const [comoTitular, setComoTitular] = useState(false)
  const [errorAccion, setErrorAccion] = useState<string | null>(null)
  const [paraQuitar, setParaQuitar] = useState<AsignacionDocente | null>(null)

  const hayTitular = items?.some((a) => a.es_titular) ?? false

  const asignar = async (docenteId: string, nombre: string) => {
    setErrorAccion(null)
    try {
      await vinculosService.asignarDocente(seccion.id, docenteId, comoTitular && !hayTitular)
      onAviso(`${nombre} fue asignado(a) como ${comoTitular && !hayTitular ? 'titular' : 'auxiliar'}.`)
      setComoTitular(false)
      recargar()
    } catch (e) {
      setErrorAccion(mensajeDeError(e, 'No se pudo asignar al docente.'))
    }
  }

  return (
    <div className="space-y-5 pt-4">
      <div className="card space-y-3">
        <BuscadorUsuario
          rol="DOCENTE"
          etiqueta="Asignar docente"
          excluirIds={items?.map((a) => a.docente.id) ?? []}
          onSeleccionar={(u) => asignar(u.id, `${u.nombres} ${u.apellidos}`)}
        />
        <label className={`flex items-center gap-2 text-sm cursor-pointer ${hayTitular ? 'text-ink-muted' : 'text-ink-secondary'}`}>
          <input
            type="checkbox"
            checked={comoTitular && !hayTitular}
            disabled={hayTitular}
            onChange={(e) => setComoTitular(e.target.checked)}
            className="rounded border-line bg-surface text-primary-600 focus:ring-primary-500"
          />
          Asignar como titular{hayTitular && ' (la sección ya tiene titular)'}
        </label>
        <AlertaError mensaje={errorAccion} />
      </div>

      <AlertaError mensaje={error} />
      <div className="overflow-hidden rounded-xl border border-line bg-surface shadow-card">
        {items === null ? (
          <p className="px-4 py-8 text-center text-ink-muted">Cargando…</p>
        ) : items.length === 0 ? (
          <p className="px-4 py-8 text-center text-ink-muted">La sección aún no tiene docentes asignados.</p>
        ) : (
          <ul className="divide-y divide-line">
            {items.map((a) => (
              <li key={a.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
                <span className="flex-1 min-w-0">
                  <span className="block text-ink truncate">{a.docente.apellidos}, {a.docente.nombres}</span>
                  <span className="block text-xs text-ink-muted truncate">{a.docente.email}</span>
                </span>
                <span
                  className={`badge border ${
                    a.es_titular
                      ? 'bg-primary-50 text-primary-700 border-primary-200'
                      : 'bg-surface-subtle text-ink-secondary border-line'
                  }`}
                >
                  {a.es_titular ? 'Titular' : 'Auxiliar'}
                </span>
                <button
                  type="button"
                  onClick={() => setParaQuitar(a)}
                  className={`${botonAccion} text-red-700 hover:bg-red-50`}
                  aria-label={`Quitar a ${a.docente.nombres} ${a.docente.apellidos}`}
                >
                  Quitar
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      <ConfirmarModal
        abierto={paraQuitar !== null}
        titulo="Quitar docente"
        textoConfirmar="Sí, quitar"
        onCerrar={() => setParaQuitar(null)}
        onConfirmar={async () => {
          if (!paraQuitar) return
          await vinculosService.quitarDocente(seccion.id, paraQuitar.docente.id)
          onAviso(`${paraQuitar.docente.nombres} ${paraQuitar.docente.apellidos} ya no está asignado(a).`)
          setParaQuitar(null)
          recargar()
        }}
      >
        ¿Quitar a <strong className="text-ink">{paraQuitar?.docente.nombres} {paraQuitar?.docente.apellidos}</strong> de
        esta sección?
      </ConfirmarModal>
    </div>
  )
}

// --- Horarios ----------------------------------------------------------------

function PestanaHorarios({ seccion, onAviso }: { seccion: Seccion; onAviso: (m: string) => void }) {
  const cargar = useCallback(() => vinculosService.horarios(seccion.id), [seccion.id])
  const { items, error, recargar } = useLista<Horario>(cargar, 'No se pudo cargar los horarios.')
  const [enEdicion, setEnEdicion] = useState<Horario | null | undefined>(undefined)
  const [paraEliminar, setParaEliminar] = useState<Horario | null>(null)

  return (
    <div className="space-y-5 pt-4">
      <div className="flex justify-end">
        <button type="button" className="btn-primary" onClick={() => setEnEdicion(null)}>
          Nuevo horario
        </button>
      </div>

      <AlertaError mensaje={error} />
      <div className="overflow-hidden rounded-xl border border-line bg-surface shadow-card">
        <div className="overflow-x-auto">
          <table className="tabla">
            <thead>
              <tr>
                <th scope="col" className="px-4 py-3 font-medium">Día</th>
                <th scope="col" className="px-4 py-3 font-medium">Horario</th>
                <th scope="col" className="px-4 py-3 font-medium">Aula</th>
                <th scope="col" className="px-4 py-3 font-medium">Ubicación de referencia</th>
                <th scope="col" className="px-4 py-3 font-medium text-right">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {items === null ? (
                <tr><td colSpan={5} className="px-4 py-8 text-center text-ink-muted">Cargando…</td></tr>
              ) : items.length === 0 ? (
                <tr><td colSpan={5} className="px-4 py-8 text-center text-ink-muted">No hay horarios registrados.</td></tr>
              ) : (
                ordenarHorarios(items).map((h) => (
                  <tr key={h.id}>
                    <td className="px-4 py-3 text-ink">{nombreDia(h.dia_semana)}</td>
                    <td className="px-4 py-3 text-ink-secondary tabular-nums">{rangoHorario(h)}</td>
                    <td className="px-4 py-3 text-ink-secondary">{h.aula ?? '—'}</td>
                    <td className="px-4 py-3 text-ink-muted text-xs">
                      {h.latitud !== null && h.longitud !== null
                        ? `${h.latitud.toFixed(5)}, ${h.longitud.toFixed(5)}${h.radio_metros ? ` · radio ${h.radio_metros} m` : ''}`
                        : 'Sin coordenadas'}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex justify-end gap-1 whitespace-nowrap">
                        <button
                          type="button"
                          onClick={() => setEnEdicion(h)}
                          className={`${botonAccion} text-primary-700 hover:bg-primary-50`}
                          aria-label={`Editar horario del ${nombreDia(h.dia_semana)} ${rangoHorario(h)}`}
                        >
                          Editar
                        </button>
                        <button
                          type="button"
                          onClick={() => setParaEliminar(h)}
                          className={`${botonAccion} text-red-700 hover:bg-red-50`}
                          aria-label={`Eliminar horario del ${nombreDia(h.dia_semana)} ${rangoHorario(h)}`}
                        >
                          Eliminar
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {enEdicion !== undefined && (
        <HorarioModal
          key={enEdicion?.id ?? 'nuevo'}
          seccionId={seccion.id}
          horario={enEdicion}
          onCerrar={() => setEnEdicion(undefined)}
          onGuardado={(h) => {
            onAviso(`Horario del ${nombreDia(h.dia_semana).toLowerCase()} ${rangoHorario(h)} guardado.`)
            setEnEdicion(undefined)
            recargar()
          }}
        />
      )}

      <ConfirmarModal
        abierto={paraEliminar !== null}
        titulo="Eliminar horario"
        textoConfirmar="Sí, eliminar"
        onCerrar={() => setParaEliminar(null)}
        onConfirmar={async () => {
          if (!paraEliminar) return
          await vinculosService.eliminarHorario(paraEliminar.id)
          onAviso('Horario eliminado.')
          setParaEliminar(null)
          recargar()
        }}
      >
        ¿Eliminar el bloque del{' '}
        <strong className="text-ink">
          {paraEliminar && `${nombreDia(paraEliminar.dia_semana).toLowerCase()} ${rangoHorario(paraEliminar)}`}
        </strong>
        ?
      </ConfirmarModal>
    </div>
  )
}

function HorarioModal({
  seccionId,
  horario,
  onCerrar,
  onGuardado,
}: {
  seccionId: string
  horario: Horario | null
  onCerrar: () => void
  onGuardado: (h: Horario) => void
}) {
  const [dia, setDia] = useState(String(horario?.dia_semana ?? 1))
  const [inicio, setInicio] = useState(horario ? formatearHora(horario.hora_inicio) : '08:00')
  const [fin, setFin] = useState(horario ? formatearHora(horario.hora_fin) : '10:00')
  const [aula, setAula] = useState(horario?.aula ?? '')
  const [latitud, setLatitud] = useState(horario?.latitud?.toString() ?? '')
  const [longitud, setLongitud] = useState(horario?.longitud?.toString() ?? '')
  const [radio, setRadio] = useState(horario?.radio_metros?.toString() ?? '')
  const [errores, setErrores] = useState<Record<string, string | undefined>>({})
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null)
  const [guardando, setGuardando] = useState(false)

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    const lat = latitud.trim() === '' ? null : Number(latitud)
    const lon = longitud.trim() === '' ? null : Number(longitud)
    const rad = radio.trim() === '' ? null : Number(radio)
    const nuevos = {
      horas: !inicio || !fin ? 'Indica las horas.' : fin <= inicio ? 'La hora de fin debe ser posterior al inicio.' : undefined,
      latitud: lat !== null && (Number.isNaN(lat) || lat < -90 || lat > 90) ? 'Entre -90 y 90.' : undefined,
      longitud: lon !== null && (Number.isNaN(lon) || lon < -180 || lon > 180) ? 'Entre -180 y 180.' : undefined,
      coordenadas: (lat === null) !== (lon === null) ? 'Indica latitud y longitud juntas, o ninguna.' : undefined,
      radio:
        rad !== null && (!Number.isInteger(rad) || rad < 1 || rad > 5000)
          ? 'Entero entre 1 y 5000.'
          : rad !== null && (lat === null || lon === null)
            ? 'El radio requiere coordenadas.'
            : undefined,
    }
    setErrores(nuevos)
    setErrorGeneral(null)
    if (Object.values(nuevos).some(Boolean)) return

    const payload: HorarioPayload = {
      dia_semana: Number(dia),
      hora_inicio: inicio,
      hora_fin: fin,
      aula: aula.trim() || null,
      latitud: lat,
      longitud: lon,
      radio_metros: rad,
    }
    setGuardando(true)
    try {
      onGuardado(
        horario
          ? await vinculosService.actualizarHorario(horario.id, payload)
          : await vinculosService.crearHorario(seccionId, payload),
      )
    } catch (err) {
      setErrorGeneral(mensajeDeError(err, 'No se pudo guardar el horario.'))
      setGuardando(false)
    }
  }

  return (
    <Modal abierto titulo={horario ? 'Editar horario' : 'Nuevo horario'} onCerrar={onCerrar}>
      <form onSubmit={onSubmit} noValidate className="space-y-5" aria-label="Formulario de horario">
        <AlertaError mensaje={errorGeneral} />
        <div className="grid gap-4 sm:grid-cols-3">
          <Campo id="hor-dia" etiqueta="Día">
            <select id="hor-dia" value={dia} onChange={(e) => setDia(e.target.value)} className={claseInput(false)}>
              {DIAS_SEMANA.map((d, i) => (
                <option key={d} value={i + 1}>{d}</option>
              ))}
            </select>
          </Campo>
          <Campo id="hor-inicio" etiqueta="Hora de inicio" error={errores.horas}>
            <input id="hor-inicio" type="time" value={inicio} onChange={(e) => setInicio(e.target.value)} className={claseInput(Boolean(errores.horas))} />
          </Campo>
          <Campo id="hor-fin" etiqueta="Hora de fin">
            <input id="hor-fin" type="time" value={fin} onChange={(e) => setFin(e.target.value)} className={claseInput(Boolean(errores.horas))} />
          </Campo>
        </div>
        <Campo id="hor-aula" etiqueta="Aula (opcional)">
          <input id="hor-aula" value={aula} onChange={(e) => setAula(e.target.value)} className={claseInput(false)} placeholder="A-101" />
        </Campo>
        <fieldset className="space-y-3">
          <legend className="text-sm font-semibold text-ink-secondary">Geolocalización de referencia (opcional)</legend>
          <p className="text-xs text-ink-muted">Se usa para validar la asistencia por GPS.</p>
          <div className="grid gap-4 sm:grid-cols-3">
            <Campo id="hor-lat" etiqueta="Latitud" error={errores.latitud ?? errores.coordenadas}>
              <input id="hor-lat" inputMode="decimal" value={latitud} onChange={(e) => setLatitud(e.target.value)} className={claseInput(Boolean(errores.latitud ?? errores.coordenadas))} placeholder="-12.05610" />
            </Campo>
            <Campo id="hor-lon" etiqueta="Longitud" error={errores.longitud}>
              <input id="hor-lon" inputMode="decimal" value={longitud} onChange={(e) => setLongitud(e.target.value)} className={claseInput(Boolean(errores.longitud))} placeholder="-77.08440" />
            </Campo>
            <Campo id="hor-radio" etiqueta="Radio (m)" error={errores.radio}>
              <input id="hor-radio" inputMode="numeric" value={radio} onChange={(e) => setRadio(e.target.value)} className={claseInput(Boolean(errores.radio))} placeholder="50" />
            </Campo>
          </div>
        </fieldset>
        <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-3">
          <button type="button" onClick={onCerrar} className="btn-secondary">Cancelar</button>
          <button type="submit" disabled={guardando} className="btn-primary">
            {guardando ? 'Guardando…' : horario ? 'Guardar cambios' : 'Crear horario'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
