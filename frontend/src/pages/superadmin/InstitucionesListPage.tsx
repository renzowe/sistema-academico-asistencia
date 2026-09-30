import { Building2, Plus, Search, SearchX } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import AvisoExito from '../../components/common/AvisoExito'
import ConfirmarModal from '../../components/common/ConfirmarModal'
import EstadoBadge from '../../components/common/EstadoBadge'
import { AlertaError } from '../../components/common/FormField'
import Paginacion from '../../components/common/Paginacion'
import DataTable, { FilaCompleta } from '../../components/ui/DataTable'
import PageHeader from '../../components/ui/PageHeader'
import { EmptyState, LoadingState } from '../../components/ui/States'
import { useDebounce } from '../../hooks/useDebounce'
import { claseInput } from '../../utils/estilos'
import { mensajeDeError } from '../../services/api'
import { institucionesService } from '../../services/instituciones.service'
import type { Pagina } from '../../types/common.types'
import type { InstitucionDetalle } from '../../types/institucion.types'
import InstitucionModal from './InstitucionModal'

const TAMANO_PAGINA = 10
type FiltroEstado = 'todas' | 'activas' | 'suspendidas'

const FILTRO_A_PARAMETRO: Record<FiltroEstado, boolean | undefined> = {
  todas: undefined,
  activas: true,
  suspendidas: false,
}

const formatoFecha = new Intl.DateTimeFormat('es-PE', { dateStyle: 'medium' })

export default function InstitucionesListPage() {
  const [busqueda, setBusqueda] = useState('')
  const busquedaDebounced = useDebounce(busqueda)
  const [filtroEstado, setFiltroEstado] = useState<FiltroEstado>('todas')
  const [pagina, setPagina] = useState(1)

  const [datos, setDatos] = useState<Pagina<InstitucionDetalle> | null>(null)
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [aviso, setAviso] = useState<string | null>(null)

  // Modal de formulario: undefined = cerrado, null = crear, objeto = editar
  const [enEdicion, setEnEdicion] = useState<InstitucionDetalle | null | undefined>(undefined)
  const [porCambiarEstado, setPorCambiarEstado] = useState<InstitucionDetalle | null>(null)

  // Incrementarlo fuerza una recarga con los mismos filtros (tras crear/editar)
  const [recarga, setRecarga] = useState(0)

  useEffect(() => {
    let cancelado = false // descarta respuestas de consultas ya superadas
    institucionesService
      .listar({
        page: pagina,
        page_size: TAMANO_PAGINA,
        q: busquedaDebounced.trim() || undefined,
        esta_activa: FILTRO_A_PARAMETRO[filtroEstado],
      })
      .then((resultado) => {
        if (cancelado) return
        setDatos(resultado)
        setError(null)
      })
      .catch((e) => {
        if (!cancelado) setError(mensajeDeError(e, 'No se pudo cargar el listado de instituciones.'))
      })
      .finally(() => {
        if (!cancelado) setCargando(false)
      })
    return () => {
      cancelado = true
    }
  }, [pagina, busquedaDebounced, filtroEstado, recarga])

  const cargar = () => {
    setCargando(true)
    setRecarga((n) => n + 1)
  }

  const irAPagina = (nueva: number) => {
    setCargando(true)
    setPagina(nueva)
  }

  // Al cambiar búsqueda o filtro se vuelve a la primera página
  const onBusqueda = (valor: string) => {
    setBusqueda(valor)
    setPagina(1)
  }

  const onFiltroEstado = (valor: FiltroEstado) => {
    setCargando(true)
    setFiltroEstado(valor)
    setPagina(1)
  }

  const onGuardado = (institucion: InstitucionDetalle) => {
    const esNueva = enEdicion === null
    setEnEdicion(undefined)
    setAviso(esNueva ? `Institución "${institucion.nombre}" creada.` : `Cambios guardados en "${institucion.nombre}".`)
    cargar()
  }

  // Si falla, ConfirmarModal muestra el error dentro del diálogo
  const confirmarCambioEstado = async () => {
    if (!porCambiarEstado) return
    const actualizada = await institucionesService.cambiarEstado(porCambiarEstado.id, !porCambiarEstado.esta_activa)
    setAviso(`Institución "${actualizada.nombre}" ${actualizada.esta_activa ? 'activada' : 'suspendida'}.`)
    setPorCambiarEstado(null)
    cargar()
  }

  const hayFiltros = Boolean(busquedaDebounced.trim()) || filtroEstado !== 'todas'

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        titulo="Instituciones"
        descripcion="Registra, edita y suspende instituciones de la plataforma."
        acciones={
          <button type="button" className="btn-primary" onClick={() => setEnEdicion(null)}>
            <Plus className="h-4 w-4" aria-hidden="true" />
            Nueva institución
          </button>
        }
      />

      <AvisoExito mensaje={aviso} onCerrar={() => setAviso(null)} />
      <AlertaError mensaje={error} />

      <DataTable
        caption="Instituciones de la plataforma"
        barra={
          // Filtros en una sola fila
          <div className="flex flex-col gap-2 sm:flex-row">
            <div className="relative flex-1">
              <label className="sr-only" htmlFor="buscar-institucion">Buscar institución</label>
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-subtle" aria-hidden="true" />
              <input
                id="buscar-institucion"
                type="search"
                value={busqueda}
                onChange={(e) => onBusqueda(e.target.value)}
                placeholder="Buscar por nombre o slug…"
                className={`${claseInput(false)} pl-9`}
              />
            </div>
            <label className="sr-only" htmlFor="filtro-estado">Filtrar por estado</label>
            <select
              id="filtro-estado"
              value={filtroEstado}
              onChange={(e) => onFiltroEstado(e.target.value as FiltroEstado)}
              className={`${claseInput(false)} sm:w-44`}
            >
              <option value="todas">Todas</option>
              <option value="activas">Activas</option>
              <option value="suspendidas">Suspendidas</option>
            </select>
          </div>
        }
        pie={datos && <Paginacion datos={datos} deshabilitado={cargando} onCambiar={irAPagina} />}
      >
        <thead>
          <tr>
            <th scope="col">Institución</th>
            <th scope="col" className="text-right">Usuarios</th>
            <th scope="col">Estado</th>
            <th scope="col">Registro</th>
            <th scope="col" className="text-right">Acciones</th>
          </tr>
        </thead>
        <tbody>
          {cargando && !datos ? (
            <FilaCompleta columnas={5}>
              <LoadingState />
            </FilaCompleta>
          ) : datos && datos.items.length === 0 ? (
            <FilaCompleta columnas={5}>
              <EmptyState
                icono={hayFiltros ? SearchX : Building2}
                titulo="No se encontraron instituciones."
                descripcion={hayFiltros ? 'Prueba con otra búsqueda o cambia el filtro de estado.' : undefined}
              />
            </FilaCompleta>
          ) : (
            datos?.items.map((inst) => (
              <tr key={inst.id}>
                <td>
                  <div className="flex items-center gap-3">
                    <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-surface-subtle text-ink-muted" aria-hidden="true">
                      <Building2 className="h-4 w-4" />
                    </span>
                    <div className="min-w-0">
                      <p className="font-medium text-ink">{inst.nombre}</p>
                      <p className="text-xs text-ink-muted">
                        {inst.slug}
                        {inst.dominio && ` · ${inst.dominio}`}
                      </p>
                    </div>
                  </div>
                </td>
                <td className="text-right tabular-nums text-ink-secondary">{inst.total_usuarios}</td>
                <td>
                  <EstadoBadge activo={inst.esta_activa} />
                </td>
                <td className="whitespace-nowrap text-ink-muted">{formatoFecha.format(new Date(inst.created_at))}</td>
                <td>
                  <div className="flex justify-end gap-0.5 whitespace-nowrap">
                    <button type="button" onClick={() => setEnEdicion(inst)} className="btn-link" aria-label={`Editar ${inst.nombre}`}>
                      Editar
                    </button>
                    <Link
                      to={`/superadmin/instituciones/${inst.id}/administradores`}
                      className="btn-link"
                      aria-label={`Administradores de ${inst.nombre}`}
                    >
                      Administradores
                    </Link>
                    <button
                      type="button"
                      onClick={() => setPorCambiarEstado(inst)}
                      className={`btn-link ${inst.esta_activa ? 'text-amber-700 hover:bg-amber-50 hover:text-amber-800' : 'text-emerald-700 hover:bg-emerald-50 hover:text-emerald-800'}`}
                      aria-label={`${inst.esta_activa ? 'Suspender' : 'Activar'} ${inst.nombre}`}
                    >
                      {inst.esta_activa ? 'Suspender' : 'Activar'}
                    </button>
                  </div>
                </td>
              </tr>
            ))
          )}
        </tbody>
      </DataTable>

      <InstitucionModal
        abierto={enEdicion !== undefined}
        institucion={enEdicion ?? null}
        onCerrar={() => setEnEdicion(undefined)}
        onGuardado={onGuardado}
      />

      <ConfirmarModal
        abierto={porCambiarEstado !== null}
        titulo={porCambiarEstado?.esta_activa ? 'Suspender institución' : 'Activar institución'}
        textoConfirmar={porCambiarEstado?.esta_activa ? 'Sí, suspender' : 'Sí, activar'}
        peligro={porCambiarEstado?.esta_activa}
        onConfirmar={confirmarCambioEstado}
        onCerrar={() => setPorCambiarEstado(null)}
      >
        {porCambiarEstado &&
          (porCambiarEstado.esta_activa ? (
            <>
              Al suspender <strong className="text-ink">{porCambiarEstado.nombre}</strong> se cerrarán las sesiones de sus{' '}
              {porCambiarEstado.total_usuarios} usuario(s) y ninguno podrá iniciar sesión hasta que la reactives.
            </>
          ) : (
            <>
              Los usuarios de <strong className="text-ink">{porCambiarEstado.nombre}</strong> podrán volver a iniciar sesión.
            </>
          ))}
      </ConfirmarModal>
    </div>
  )
}
