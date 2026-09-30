import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import AvisoExito from '../../components/common/AvisoExito'
import ConfirmarModal from '../../components/common/ConfirmarModal'
import { AlertaError, Campo } from '../../components/common/FormField'
import Modal from '../../components/common/Modal'
import Paginacion from '../../components/common/Paginacion'
import { useDebounce } from '../../hooks/useDebounce'
import {
  carrerasService,
  cursosService,
  obtenerTodos,
  periodosService,
  seccionesService,
} from '../../services/academic.service'
import { mensajeDeError } from '../../services/api'
import type { Carrera, Curso, Periodo, Seccion } from '../../types/academico.types'
import type { Pagina } from '../../types/common.types'
import { claseInput } from '../../utils/estilos'
import PageHeader from '../../components/ui/PageHeader'

const TAMANO_PAGINA = 10
const CODIGO_REGEX = /^[A-Za-z0-9][A-Za-z0-9._-]*$/
const claseFiltro =
  'rounded-xl bg-surface border border-line px-3.5 py-2.5 text-sm text-ink placeholder-ink-subtle focus:outline-none focus:ring-2 focus:ring-primary-500'

/** Cursos de una carrera (todos), o [] si no hay carrera seleccionada. */
function useCursosDeCarrera(carreraId: string) {
  const [cursos, setCursos] = useState<Curso[]>([])
  useEffect(() => {
    if (!carreraId) return
    let cancelado = false
    obtenerTodos(cursosService.listar, { carrera_id: carreraId })
      .then((r) => {
        if (!cancelado) setCursos(r)
      })
      .catch(() => {
        if (!cancelado) setCursos([])
      })
    return () => {
      cancelado = true
    }
  }, [carreraId])
  return carreraId ? cursos : []
}

export default function SeccionesPage() {
  const [periodos, setPeriodos] = useState<Periodo[]>([])
  const [carreras, setCarreras] = useState<Carrera[]>([])
  const [catalogoListo, setCatalogoListo] = useState(false)

  const [periodoId, setPeriodoId] = useState('')
  const [carreraId, setCarreraId] = useState('')
  const [cursoId, setCursoId] = useState('')
  const [busqueda, setBusqueda] = useState('')
  const busquedaDebounced = useDebounce(busqueda)
  const [pagina, setPagina] = useState(1)
  const [recarga, setRecarga] = useState(0)
  const cursosFiltro = useCursosDeCarrera(carreraId)

  const [datos, setDatos] = useState<Pagina<Seccion> | null>(null)
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [aviso, setAviso] = useState<string | null>(null)
  const [enEdicion, setEnEdicion] = useState<Seccion | null | undefined>(undefined)
  const [paraEliminar, setParaEliminar] = useState<Seccion | null>(null)

  // Catálogos para filtros y formulario; el filtro de periodo arranca en el vigente
  useEffect(() => {
    Promise.all([obtenerTodos(periodosService.listar, {}), obtenerTodos(carrerasService.listar, {})])
      .then(([ps, cs]) => {
        setPeriodos(ps)
        setCarreras(cs)
        setPeriodoId(ps.find((p) => p.es_actual)?.id ?? '')
      })
      .catch((e) => setError(mensajeDeError(e, 'No se pudo cargar los periodos y carreras.')))
      .finally(() => setCatalogoListo(true))
  }, [])

  useEffect(() => {
    if (!catalogoListo) return
    let cancelado = false
    seccionesService
      .listar({
        page: pagina,
        page_size: TAMANO_PAGINA,
        periodo_id: periodoId || undefined,
        carrera_id: carreraId || undefined,
        curso_id: cursoId || undefined,
        q: busquedaDebounced.trim() || undefined,
      })
      .then((r) => {
        if (cancelado) return
        setDatos(r)
        setError(null)
      })
      .catch((e) => {
        if (!cancelado) setError(mensajeDeError(e, 'No se pudo cargar las secciones.'))
      })
      .finally(() => {
        if (!cancelado) setCargando(false)
      })
    return () => {
      cancelado = true
    }
  }, [catalogoListo, pagina, periodoId, carreraId, cursoId, busquedaDebounced, recarga])

  const filtrar = (cambio: () => void) => {
    setCargando(true)
    cambio()
    setPagina(1)
  }

  const recargar = () => {
    setCargando(true)
    setRecarga((n) => n + 1)
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        titulo="Secciones"
        descripcion="Grupos de clase de cada curso por periodo."
        acciones={
          <button type="button" className="btn-primary" onClick={() => setEnEdicion(null)} disabled={!catalogoListo}>
            Nueva sección
          </button>
        }
      />

      <AvisoExito mensaje={aviso} onCerrar={() => setAviso(null)} />

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <label className="sr-only" htmlFor="filtro-periodo">Periodo</label>
          <select id="filtro-periodo" value={periodoId} onChange={(e) => filtrar(() => setPeriodoId(e.target.value))} className={`w-full ${claseFiltro}`}>
            <option value="">Todos los periodos</option>
            {periodos.map((p) => (
              <option key={p.id} value={p.id}>
                {p.nombre}{p.es_actual ? ' (vigente)' : ''}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="sr-only" htmlFor="filtro-carrera">Carrera</label>
          <select
            id="filtro-carrera"
            value={carreraId}
            onChange={(e) =>
              filtrar(() => {
                setCarreraId(e.target.value)
                setCursoId('')
              })
            }
            className={`w-full ${claseFiltro}`}
          >
            <option value="">Todas las carreras</option>
            {carreras.map((c) => (
              <option key={c.id} value={c.id}>{c.codigo} — {c.nombre}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="sr-only" htmlFor="filtro-curso">Curso</label>
          <select id="filtro-curso" value={cursoId} onChange={(e) => filtrar(() => setCursoId(e.target.value))} disabled={!carreraId} className={`w-full ${claseFiltro} disabled:opacity-50`}>
            <option value="">{carreraId ? 'Todos los cursos' : 'Elige una carrera'}</option>
            {cursosFiltro.map((c) => (
              <option key={c.id} value={c.id}>{c.codigo} — {c.nombre}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="sr-only" htmlFor="buscar-seccion">Buscar sección</label>
          <input
            id="buscar-seccion"
            type="search"
            value={busqueda}
            onChange={(e) => {
              setBusqueda(e.target.value)
              setPagina(1)
            }}
            placeholder="Buscar curso o sección…"
            className={`w-full ${claseFiltro}`}
          />
        </div>
      </div>

      <AlertaError mensaje={error} />

      <div className="overflow-hidden rounded-xl border border-line bg-surface shadow-card">
        <div className="overflow-x-auto">
          <table className="tabla">
            <thead>
              <tr>
                <th scope="col" className="px-4 py-3 font-medium">Curso</th>
                <th scope="col" className="px-4 py-3 font-medium">Sección</th>
                <th scope="col" className="px-4 py-3 font-medium">Periodo</th>
                <th scope="col" className="px-4 py-3 font-medium text-right">Capacidad</th>
                <th scope="col" className="px-4 py-3 font-medium text-right">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {cargando && !datos ? (
                <tr><td colSpan={5} className="px-4 py-10 text-center text-ink-muted">Cargando…</td></tr>
              ) : datos && datos.items.length === 0 ? (
                <tr><td colSpan={5} className="px-4 py-10 text-center text-ink-muted">No se encontraron secciones.</td></tr>
              ) : (
                datos?.items.map((s) => (
                  <tr key={s.id}>
                    <td className="px-4 py-3">
                      <p className="text-ink">{s.curso.nombre}</p>
                      <p className="text-xs text-ink-muted font-mono">{s.curso.codigo}</p>
                    </td>
                    <td className="px-4 py-3 font-mono text-ink">{s.codigo}</td>
                    <td className="px-4 py-3 text-ink-secondary whitespace-nowrap">
                      {s.periodo.nombre}
                      {s.periodo.es_actual && <span className="ml-2 text-xs text-primary-700">vigente</span>}
                    </td>
                    <td className="px-4 py-3 text-right text-ink-secondary tabular-nums">{s.capacidad_maxima}</td>
                    <td className="px-4 py-3">
                      <div className="flex justify-end gap-1 whitespace-nowrap">
                        <Link
                          to={`/admin/secciones/${s.id}`}
                          className="btn-link text-emerald-700 hover:bg-emerald-50 hover:text-emerald-800"
                          aria-label={`Gestionar sección ${s.codigo} de ${s.curso.codigo}`}
                        >
                          Gestionar
                        </Link>
                        <Link
                          to={`/admin/secciones/${s.id}/reporte`}
                          className="btn-link"
                          aria-label={`Reporte de la sección ${s.codigo} de ${s.curso.codigo}`}
                        >
                          Reporte
                        </Link>
                        <button type="button" onClick={() => setEnEdicion(s)} className="btn-link text-primary-700 hover:bg-primary-50 hover:text-primary-800" aria-label={`Editar sección ${s.codigo} de ${s.curso.codigo}`}>
                          Editar
                        </button>
                        <button type="button" onClick={() => setParaEliminar(s)} className="btn-link text-red-700 hover:bg-red-50 hover:text-red-800" aria-label={`Eliminar sección ${s.codigo} de ${s.curso.codigo}`}>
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
        {datos && <Paginacion datos={datos} deshabilitado={cargando} onCambiar={(p) => { setCargando(true); setPagina(p) }} />}
      </div>

      {enEdicion !== undefined && (
        <SeccionModal
          key={enEdicion?.id ?? 'nueva'}
          seccion={enEdicion}
          periodos={periodos}
          carreras={carreras}
          periodoIdInicial={periodoId}
          carreraIdInicial={carreraId}
          onCerrar={() => setEnEdicion(undefined)}
          onGuardado={(s) => {
            setAviso(enEdicion ? `Sección ${s.codigo} actualizada.` : `Sección ${s.codigo} de ${s.curso.codigo} creada.`)
            setEnEdicion(undefined)
            recargar()
          }}
        />
      )}

      <ConfirmarModal
        abierto={paraEliminar !== null}
        titulo="Eliminar sección"
        textoConfirmar="Sí, eliminar"
        onCerrar={() => setParaEliminar(null)}
        onConfirmar={async () => {
          if (!paraEliminar) return
          await seccionesService.eliminar(paraEliminar.id)
          setAviso(`Sección ${paraEliminar.codigo} eliminada.`)
          setParaEliminar(null)
          recargar()
        }}
      >
        ¿Eliminar la sección <strong className="text-ink">{paraEliminar?.codigo}</strong> de{' '}
        {paraEliminar?.curso.nombre} ({paraEliminar?.periodo.nombre})?
      </ConfirmarModal>
    </div>
  )
}

function SeccionModal({
  seccion,
  periodos,
  carreras,
  periodoIdInicial,
  carreraIdInicial,
  onCerrar,
  onGuardado,
}: {
  seccion: Seccion | null
  periodos: Periodo[]
  carreras: Carrera[]
  periodoIdInicial: string
  carreraIdInicial: string
  onCerrar: () => void
  onGuardado: (s: Seccion) => void
}) {
  const [periodoId, setPeriodoId] = useState(seccion?.periodo_id ?? periodoIdInicial)
  const [carreraId, setCarreraId] = useState(seccion?.curso.carrera_id ?? carreraIdInicial)
  const [cursoId, setCursoId] = useState(seccion?.curso_id ?? '')
  const [codigo, setCodigo] = useState(seccion?.codigo ?? '')
  const [capacidad, setCapacidad] = useState(String(seccion?.capacidad_maxima ?? 40))
  const [errores, setErrores] = useState<Record<string, string | undefined>>({})
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null)
  const [guardando, setGuardando] = useState(false)
  const cursos = useCursosDeCarrera(carreraId)

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    const n = Number(capacidad)
    const nuevos = {
      periodo: periodoId ? undefined : 'Elige el periodo.',
      curso: cursoId ? undefined : 'Elige el curso.',
      codigo: !codigo.trim()
        ? 'Ingresa el código.'
        : CODIGO_REGEX.test(codigo.trim())
          ? undefined
          : 'Solo letras, números, puntos o guiones (ej. SEC-01).',
      capacidad: /^\d+$/.test(capacidad.trim()) && n >= 1 && n <= 1000 ? undefined : 'Entre 1 y 1000.',
    }
    setErrores(nuevos)
    setErrorGeneral(null)
    if (Object.values(nuevos).some(Boolean)) return

    setGuardando(true)
    try {
      const payload = { periodo_id: periodoId, curso_id: cursoId, codigo: codigo.trim(), capacidad_maxima: n }
      onGuardado(seccion ? await seccionesService.actualizar(seccion.id, payload) : await seccionesService.crear(payload))
    } catch (err) {
      setErrorGeneral(mensajeDeError(err, 'No se pudo guardar la sección.'))
      setGuardando(false)
    }
  }

  return (
    <Modal abierto titulo={seccion ? `Editar sección ${seccion.codigo}` : 'Nueva sección'} onCerrar={onCerrar}>
      <form onSubmit={onSubmit} noValidate className="space-y-5" aria-label="Formulario de sección">
        <AlertaError mensaje={errorGeneral} />
        <Campo id="sec-periodo" etiqueta="Periodo" error={errores.periodo}>
          <select id="sec-periodo" value={periodoId} onChange={(e) => setPeriodoId(e.target.value)} className={claseInput(Boolean(errores.periodo))}>
            <option value="">Elige un periodo…</option>
            {periodos.map((p) => (
              <option key={p.id} value={p.id}>{p.nombre}{p.es_actual ? ' (vigente)' : ''}</option>
            ))}
          </select>
        </Campo>
        <div className="grid gap-4 sm:grid-cols-2">
          <Campo id="sec-carrera" etiqueta="Carrera">
            <select
              id="sec-carrera"
              value={carreraId}
              onChange={(e) => {
                setCarreraId(e.target.value)
                setCursoId('')
              }}
              className={claseInput(false)}
            >
              <option value="">Elige una carrera…</option>
              {carreras.map((c) => (
                <option key={c.id} value={c.id}>{c.codigo} — {c.nombre}</option>
              ))}
            </select>
          </Campo>
          <Campo id="sec-curso" etiqueta="Curso" error={errores.curso}>
            <select id="sec-curso" value={cursoId} onChange={(e) => setCursoId(e.target.value)} disabled={!carreraId} className={`${claseInput(Boolean(errores.curso))} disabled:opacity-50`}>
              <option value="">{carreraId ? 'Elige un curso…' : 'Primero elige la carrera'}</option>
              {cursos.map((c) => (
                <option key={c.id} value={c.id}>{c.codigo} — {c.nombre}</option>
              ))}
            </select>
          </Campo>
          <Campo id="sec-codigo" etiqueta="Código de sección" error={errores.codigo}>
            <input id="sec-codigo" value={codigo} onChange={(e) => setCodigo(e.target.value.toUpperCase())} className={claseInput(Boolean(errores.codigo))} placeholder="SEC-01" />
          </Campo>
          <Campo id="sec-capacidad" etiqueta="Capacidad máxima" error={errores.capacidad}>
            <input id="sec-capacidad" inputMode="numeric" value={capacidad} onChange={(e) => setCapacidad(e.target.value)} className={claseInput(Boolean(errores.capacidad))} />
          </Campo>
        </div>
        <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-3">
          <button type="button" onClick={onCerrar} className="btn-secondary">Cancelar</button>
          <button type="submit" disabled={guardando} className="btn-primary">
            {guardando ? 'Guardando…' : seccion ? 'Guardar cambios' : 'Crear sección'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
