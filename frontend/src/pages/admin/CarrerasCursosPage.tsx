import { useEffect, useState, type FormEvent } from 'react'
import AvisoExito from '../../components/common/AvisoExito'
import ConfirmarModal from '../../components/common/ConfirmarModal'
import EstadoBadge from '../../components/common/EstadoBadge'
import { AlertaError, Campo } from '../../components/common/FormField'
import Modal from '../../components/common/Modal'
import Paginacion from '../../components/common/Paginacion'
import { useDebounce } from '../../hooks/useDebounce'
import { carrerasService, cursosService, obtenerTodos } from '../../services/academic.service'
import { mensajeDeError } from '../../services/api'
import type { Carrera, Curso } from '../../types/academico.types'
import type { Pagina } from '../../types/common.types'
import { claseInput } from '../../utils/estilos'
import PageHeader from '../../components/ui/PageHeader'

const TAMANO_PAGINA = 10
const CODIGO_REGEX = /^[A-Za-z0-9][A-Za-z0-9._-]*$/

function validarCodigo(codigo: string): string | undefined {
  if (!codigo.trim()) return 'Ingresa el código.'
  if (!CODIGO_REGEX.test(codigo.trim())) return 'Solo letras, números, puntos o guiones (ej. CS101).'
  return undefined
}

type Eliminable = { tipo: 'carrera'; carrera: Carrera } | { tipo: 'curso'; curso: Curso }

export default function CarrerasCursosPage() {
  const [busqueda, setBusqueda] = useState('')
  const busquedaDebounced = useDebounce(busqueda)
  const [pagina, setPagina] = useState(1)
  const [recarga, setRecarga] = useState(0)
  const [datos, setDatos] = useState<Pagina<Carrera> | null>(null)
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [aviso, setAviso] = useState<string | null>(null)

  const [expandida, setExpandida] = useState<string | null>(null)
  const [carreraEnEdicion, setCarreraEnEdicion] = useState<Carrera | null | undefined>(undefined)
  // Curso: undefined = cerrado; { curso: null } = crear en `carreraId`; { curso } = editar
  const [cursoEnEdicion, setCursoEnEdicion] = useState<{ curso: Curso | null; carreraId: string } | undefined>()
  const [paraEliminar, setParaEliminar] = useState<Eliminable | null>(null)
  // Fuerza la recarga de los cursos de la carrera expandida
  const [versionCursos, setVersionCursos] = useState(0)

  useEffect(() => {
    let cancelado = false
    carrerasService
      .listar({ page: pagina, page_size: TAMANO_PAGINA, q: busquedaDebounced.trim() || undefined })
      .then((r) => {
        if (cancelado) return
        setDatos(r)
        setError(null)
      })
      .catch((e) => {
        if (!cancelado) setError(mensajeDeError(e, 'No se pudo cargar las carreras.'))
      })
      .finally(() => {
        if (!cancelado) setCargando(false)
      })
    return () => {
      cancelado = true
    }
  }, [pagina, busquedaDebounced, recarga])

  const recargar = () => {
    setCargando(true)
    setRecarga((n) => n + 1)
    setVersionCursos((n) => n + 1)
  }

  const eliminar = async () => {
    if (!paraEliminar) return
    if (paraEliminar.tipo === 'carrera') {
      await carrerasService.eliminar(paraEliminar.carrera.id)
      setAviso(`Carrera ${paraEliminar.carrera.nombre} eliminada.`)
    } else {
      await cursosService.eliminar(paraEliminar.curso.id)
      setAviso(`Curso ${paraEliminar.curso.codigo} eliminado.`)
    }
    setParaEliminar(null)
    recargar()
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        titulo="Carreras y cursos"
        descripcion="Oferta formativa de tu institución."
        acciones={
          <button type="button" className="btn-primary" onClick={() => setCarreraEnEdicion(null)}>
            Nueva carrera
          </button>
        }
      />

      <AvisoExito mensaje={aviso} onCerrar={() => setAviso(null)} />

      <label className="sr-only" htmlFor="buscar-carrera">Buscar carrera</label>
      <input
        id="buscar-carrera"
        type="search"
        value={busqueda}
        onChange={(e) => {
          setBusqueda(e.target.value)
          setPagina(1)
        }}
        placeholder="Buscar carrera por código o nombre…"
        className="w-full rounded-xl bg-surface border border-line px-3.5 py-2.5 text-sm text-ink placeholder-ink-subtle focus:outline-none focus:ring-2 focus:ring-primary-500"
      />

      <AlertaError mensaje={error} />

      <div className="overflow-hidden rounded-xl border border-line bg-surface shadow-card">
        {cargando && !datos ? (
          <p className="px-4 py-10 text-center text-ink-muted">Cargando…</p>
        ) : datos && datos.items.length === 0 ? (
          <p className="px-4 py-10 text-center text-ink-muted">No se encontraron carreras.</p>
        ) : (
          <ul className="divide-y divide-line">
            {datos?.items.map((c) => {
              const abierta = expandida === c.id
              return (
                <li key={c.id}>
                  <div className="flex flex-wrap items-center gap-3 px-4 py-3">
                    <button
                      type="button"
                      onClick={() => setExpandida(abierta ? null : c.id)}
                      aria-expanded={abierta}
                      aria-controls={`cursos-${c.id}`}
                      className="flex flex-1 min-w-0 items-center gap-3 text-left"
                    >
                      <svg
                        className={`w-4 h-4 shrink-0 text-ink-muted transition-transform ${abierta ? 'rotate-90' : ''}`}
                        fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true"
                      >
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                      </svg>
                      <span className="min-w-0">
                        <span className="block font-medium text-ink truncate">{c.nombre}</span>
                        <span className="block text-xs text-ink-muted">
                          {c.codigo} · {c.total_cursos} curso{c.total_cursos === 1 ? '' : 's'}
                        </span>
                      </span>
                    </button>
                    <EstadoBadge activo={c.esta_activa} etiquetas={['Activa', 'Inactiva']} />
                    <div className="flex gap-1">
                      <button
                        type="button"
                        onClick={() => setCarreraEnEdicion(c)}
                        className="btn-link text-primary-700 hover:bg-primary-50 hover:text-primary-800"
                        aria-label={`Editar carrera ${c.nombre}`}
                      >
                        Editar
                      </button>
                      <button
                        type="button"
                        onClick={() => setParaEliminar({ tipo: 'carrera', carrera: c })}
                        className="btn-link text-red-700 hover:bg-red-50 hover:text-red-800"
                        aria-label={`Eliminar carrera ${c.nombre}`}
                      >
                        Eliminar
                      </button>
                    </div>
                  </div>
                  {abierta && (
                    <div id={`cursos-${c.id}`} className="px-4 pb-4">
                      <CursosDeCarrera
                        key={versionCursos}
                        carrera={c}
                        onNuevo={() => setCursoEnEdicion({ curso: null, carreraId: c.id })}
                        onEditar={(curso) => setCursoEnEdicion({ curso, carreraId: c.id })}
                        onEliminar={(curso) => setParaEliminar({ tipo: 'curso', curso })}
                      />
                    </div>
                  )}
                </li>
              )
            })}
          </ul>
        )}
        {datos && (
          <Paginacion
            datos={datos}
            deshabilitado={cargando}
            onCambiar={(p) => {
              setCargando(true)
              setPagina(p)
            }}
          />
        )}
      </div>

      {carreraEnEdicion !== undefined && (
        <CarreraModal
          key={carreraEnEdicion?.id ?? 'nueva'}
          carrera={carreraEnEdicion}
          onCerrar={() => setCarreraEnEdicion(undefined)}
          onGuardado={(c) => {
            setAviso(carreraEnEdicion ? `Carrera ${c.nombre} actualizada.` : `Carrera ${c.nombre} creada.`)
            setCarreraEnEdicion(undefined)
            recargar()
          }}
        />
      )}

      {cursoEnEdicion && (
        <CursoModal
          key={cursoEnEdicion.curso?.id ?? `nuevo-${cursoEnEdicion.carreraId}`}
          curso={cursoEnEdicion.curso}
          carreraIdInicial={cursoEnEdicion.carreraId}
          onCerrar={() => setCursoEnEdicion(undefined)}
          onGuardado={(curso) => {
            setAviso(cursoEnEdicion.curso ? `Curso ${curso.codigo} actualizado.` : `Curso ${curso.codigo} creado.`)
            setCursoEnEdicion(undefined)
            recargar()
          }}
        />
      )}

      <ConfirmarModal
        abierto={paraEliminar !== null}
        titulo={paraEliminar?.tipo === 'curso' ? 'Eliminar curso' : 'Eliminar carrera'}
        textoConfirmar="Sí, eliminar"
        onCerrar={() => setParaEliminar(null)}
        onConfirmar={eliminar}
      >
        {paraEliminar?.tipo === 'curso' ? (
          <>¿Eliminar el curso <strong className="text-ink">{paraEliminar.curso.codigo} — {paraEliminar.curso.nombre}</strong>? Solo es posible si no tiene secciones.</>
        ) : (
          <>¿Eliminar la carrera <strong className="text-ink">{paraEliminar?.carrera.nombre}</strong>? Solo es posible si no tiene cursos; si los tiene, puedes desactivarla.</>
        )}
      </ConfirmarModal>
    </div>
  )
}

function CursosDeCarrera({
  carrera,
  onNuevo,
  onEditar,
  onEliminar,
}: {
  carrera: Carrera
  onNuevo: () => void
  onEditar: (curso: Curso) => void
  onEliminar: (curso: Curso) => void
}) {
  const [cursos, setCursos] = useState<Curso[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelado = false
    obtenerTodos(cursosService.listar, { carrera_id: carrera.id })
      .then((r) => {
        if (!cancelado) setCursos(r)
      })
      .catch((e) => {
        if (!cancelado) setError(mensajeDeError(e, 'No se pudo cargar los cursos.'))
      })
    return () => {
      cancelado = true
    }
  }, [carrera.id])

  return (
    <div className="rounded-xl border border-line bg-surface-muted">
      <div className="flex items-center justify-between gap-3 px-4 py-2.5 border-b border-line">
        <h3 className="text-sm font-semibold text-ink-secondary">Cursos de {carrera.codigo}</h3>
        <button type="button" className="btn-secondary px-3 py-1.5 text-xs" onClick={onNuevo}>
          Nuevo curso
        </button>
      </div>
      <AlertaError mensaje={error} />
      {cursos === null && !error ? (
        <p className="px-4 py-4 text-sm text-ink-muted">Cargando cursos…</p>
      ) : cursos && cursos.length === 0 ? (
        <p className="px-4 py-4 text-sm text-ink-muted">Esta carrera aún no tiene cursos.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="tabla">
            <thead className="text-left text-xs uppercase tracking-wide text-ink-muted">
              <tr>
                <th scope="col" className="px-4 py-2 font-medium">Código</th>
                <th scope="col" className="px-4 py-2 font-medium">Curso</th>
                <th scope="col" className="px-4 py-2 font-medium text-right">Créditos</th>
                <th scope="col" className="px-4 py-2 font-medium text-right">Secciones</th>
                <th scope="col" className="px-4 py-2 font-medium text-right">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {cursos?.map((curso) => (
                <tr key={curso.id}>
                  <td className="px-4 py-2 font-mono text-ink-secondary">{curso.codigo}</td>
                  <td className="px-4 py-2 text-ink">{curso.nombre}</td>
                  <td className="px-4 py-2 text-right text-ink-secondary tabular-nums">{curso.creditos}</td>
                  <td className="px-4 py-2 text-right text-ink-secondary tabular-nums">{curso.total_secciones}</td>
                  <td className="px-4 py-2">
                    <div className="flex justify-end gap-1 whitespace-nowrap">
                      <button type="button" onClick={() => onEditar(curso)} className="btn-link text-primary-700 hover:bg-primary-50 hover:text-primary-800" aria-label={`Editar curso ${curso.codigo}`}>
                        Editar
                      </button>
                      <button type="button" onClick={() => onEliminar(curso)} className="btn-link text-red-700 hover:bg-red-50 hover:text-red-800" aria-label={`Eliminar curso ${curso.codigo}`}>
                        Eliminar
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

function CarreraModal({
  carrera,
  onCerrar,
  onGuardado,
}: {
  carrera: Carrera | null
  onCerrar: () => void
  onGuardado: (c: Carrera) => void
}) {
  const [codigo, setCodigo] = useState(carrera?.codigo ?? '')
  const [nombre, setNombre] = useState(carrera?.nombre ?? '')
  const [descripcion, setDescripcion] = useState(carrera?.descripcion ?? '')
  const [activa, setActiva] = useState(carrera?.esta_activa ?? true)
  const [errores, setErrores] = useState<Record<string, string | undefined>>({})
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null)
  const [guardando, setGuardando] = useState(false)

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    const nuevos = {
      codigo: validarCodigo(codigo),
      nombre: nombre.trim() ? undefined : 'Ingresa el nombre.',
    }
    setErrores(nuevos)
    setErrorGeneral(null)
    if (Object.values(nuevos).some(Boolean)) return

    setGuardando(true)
    try {
      const payload = { codigo: codigo.trim(), nombre: nombre.trim(), descripcion: descripcion.trim() || null }
      onGuardado(
        carrera
          ? await carrerasService.actualizar(carrera.id, { ...payload, esta_activa: activa })
          : await carrerasService.crear(payload),
      )
    } catch (err) {
      setErrorGeneral(mensajeDeError(err, 'No se pudo guardar la carrera.'))
      setGuardando(false)
    }
  }

  return (
    <Modal abierto titulo={carrera ? `Editar ${carrera.nombre}` : 'Nueva carrera'} onCerrar={onCerrar}>
      <form onSubmit={onSubmit} noValidate className="space-y-5" aria-label="Formulario de carrera">
        <AlertaError mensaje={errorGeneral} />
        <div className="grid gap-4 sm:grid-cols-3">
          <Campo id="car-codigo" etiqueta="Código" error={errores.codigo}>
            <input id="car-codigo" value={codigo} onChange={(e) => setCodigo(e.target.value.toUpperCase())} className={claseInput(Boolean(errores.codigo))} placeholder="ING-SIS" autoFocus />
          </Campo>
          <div className="sm:col-span-2">
            <Campo id="car-nombre" etiqueta="Nombre" error={errores.nombre}>
              <input id="car-nombre" value={nombre} onChange={(e) => setNombre(e.target.value)} className={claseInput(Boolean(errores.nombre))} placeholder="Ingeniería de Sistemas" />
            </Campo>
          </div>
        </div>
        <Campo id="car-descripcion" etiqueta="Descripción (opcional)">
          <textarea id="car-descripcion" rows={3} value={descripcion} onChange={(e) => setDescripcion(e.target.value)} className={claseInput(false)} />
        </Campo>
        {carrera && (
          <label className="flex items-center gap-2 text-sm text-ink-secondary cursor-pointer">
            <input type="checkbox" checked={activa} onChange={(e) => setActiva(e.target.checked)} className="rounded border-line bg-surface text-primary-600 focus:ring-primary-500" />
            Carrera activa
          </label>
        )}
        <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-3">
          <button type="button" onClick={onCerrar} className="btn-secondary">Cancelar</button>
          <button type="submit" disabled={guardando} className="btn-primary">
            {guardando ? 'Guardando…' : carrera ? 'Guardar cambios' : 'Crear carrera'}
          </button>
        </div>
      </form>
    </Modal>
  )
}

function CursoModal({
  curso,
  carreraIdInicial,
  onCerrar,
  onGuardado,
}: {
  curso: Curso | null
  carreraIdInicial: string
  onCerrar: () => void
  onGuardado: (c: Curso) => void
}) {
  const [carreras, setCarreras] = useState<Carrera[]>([])
  const [carreraId, setCarreraId] = useState(curso?.carrera_id ?? carreraIdInicial)
  const [codigo, setCodigo] = useState(curso?.codigo ?? '')
  const [nombre, setNombre] = useState(curso?.nombre ?? '')
  const [creditos, setCreditos] = useState(String(curso?.creditos ?? 0))
  const [errores, setErrores] = useState<Record<string, string | undefined>>({})
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null)
  const [guardando, setGuardando] = useState(false)

  useEffect(() => {
    obtenerTodos(carrerasService.listar, {})
      .then(setCarreras)
      .catch((e) => setErrorGeneral(mensajeDeError(e, 'No se pudo cargar las carreras.')))
  }, [])

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    const n = Number(creditos)
    const nuevos = {
      codigo: validarCodigo(codigo),
      nombre: nombre.trim() ? undefined : 'Ingresa el nombre.',
      creditos: /^\d+$/.test(creditos.trim()) && n <= 30 ? undefined : 'Entre 0 y 30.',
    }
    setErrores(nuevos)
    setErrorGeneral(null)
    if (Object.values(nuevos).some(Boolean)) return

    setGuardando(true)
    try {
      const payload = { carrera_id: carreraId, codigo: codigo.trim(), nombre: nombre.trim(), creditos: n }
      onGuardado(curso ? await cursosService.actualizar(curso.id, payload) : await cursosService.crear(payload))
    } catch (err) {
      setErrorGeneral(mensajeDeError(err, 'No se pudo guardar el curso.'))
      setGuardando(false)
    }
  }

  return (
    <Modal abierto titulo={curso ? `Editar curso ${curso.codigo}` : 'Nuevo curso'} onCerrar={onCerrar}>
      <form onSubmit={onSubmit} noValidate className="space-y-5" aria-label="Formulario de curso">
        <AlertaError mensaje={errorGeneral} />
        <Campo id="cur-carrera" etiqueta="Carrera">
          <select id="cur-carrera" value={carreraId} onChange={(e) => setCarreraId(e.target.value)} className={claseInput(false)}>
            {carreras.length === 0 && <option value={carreraId}>Cargando…</option>}
            {carreras.map((c) => (
              <option key={c.id} value={c.id}>
                {c.codigo} — {c.nombre}
              </option>
            ))}
          </select>
        </Campo>
        <div className="grid gap-4 sm:grid-cols-3">
          <Campo id="cur-codigo" etiqueta="Código" error={errores.codigo}>
            <input id="cur-codigo" value={codigo} onChange={(e) => setCodigo(e.target.value.toUpperCase())} className={claseInput(Boolean(errores.codigo))} placeholder="CS101" autoFocus />
          </Campo>
          <div className="sm:col-span-2">
            <Campo id="cur-nombre" etiqueta="Nombre" error={errores.nombre}>
              <input id="cur-nombre" value={nombre} onChange={(e) => setNombre(e.target.value)} className={claseInput(Boolean(errores.nombre))} placeholder="Programación I" />
            </Campo>
          </div>
        </div>
        <div className="sm:w-1/3">
          <Campo id="cur-creditos" etiqueta="Créditos" error={errores.creditos}>
            <input id="cur-creditos" inputMode="numeric" value={creditos} onChange={(e) => setCreditos(e.target.value)} className={claseInput(Boolean(errores.creditos))} />
          </Campo>
        </div>
        <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-3">
          <button type="button" onClick={onCerrar} className="btn-secondary">Cancelar</button>
          <button type="submit" disabled={guardando} className="btn-primary">
            {guardando ? 'Guardando…' : curso ? 'Guardar cambios' : 'Crear curso'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
