import { Plus, Search, UserRoundX, Users } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useDebounce } from '../../hooks/useDebounce'
import { mensajeDeError } from '../../services/api'
import type { Pagina } from '../../types/common.types'
import type { Usuario } from '../../types/user.types'
import type { ServicioGestionUsuarios } from '../../types/usuario.types'
import { claseInput } from '../../utils/estilos'
import AvisoExito from '../common/AvisoExito'
import ConfirmarModal from '../common/ConfirmarModal'
import EstadoBadge from '../common/EstadoBadge'
import { AlertaError } from '../common/FormField'
import Paginacion from '../common/Paginacion'
import DataTable, { FilaCompleta } from '../ui/DataTable'
import { EmptyState, LoadingState } from '../ui/States'
import EstadoCuentaBadge from './EstadoCuentaBadge'
import UsuarioModal from './UsuarioModal'

const TAMANO_PAGINA = 10
const COLUMNAS = 5
type FiltroEstado = 'todos' | 'activos' | 'inactivos'

const FILTRO_A_PARAMETRO: Record<FiltroEstado, boolean | undefined> = {
  todos: undefined,
  activos: true,
  inactivos: false,
}

interface Props {
  /** Debe ser estable entre renders (useMemo), porque dispara la carga del listado */
  servicio: ServicioGestionUsuarios
  /** Tipo de usuario en minúscula: "docente", "administrador"… */
  etiqueta: string
  etiquetaPlural: string
}

/**
 * Listado paginado con búsqueda, filtro por estado y acciones (crear, editar
 * si el servicio lo permite, enviar enlaces por correo, activar/desactivar).
 * Nadie define ni ve contraseñas ajenas: las cuentas nuevas reciben una
 * invitación y el restablecimiento se hace con un enlace al propio usuario.
 * El alcance (institución y roles) lo decide el backend según el servicio.
 */
export default function GestionUsuarios({ servicio, etiqueta, etiquetaPlural }: Props) {
  const [busqueda, setBusqueda] = useState('')
  const busquedaDebounced = useDebounce(busqueda)
  const [filtroEstado, setFiltroEstado] = useState<FiltroEstado>('todos')
  const [pagina, setPagina] = useState(1)
  const [recarga, setRecarga] = useState(0)

  const [datos, setDatos] = useState<Pagina<Usuario> | null>(null)
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [aviso, setAviso] = useState<string | null>(null)

  // undefined = cerrado, null = crear, objeto = editar
  const [enEdicion, setEnEdicion] = useState<Usuario | null | undefined>(undefined)
  const [paraEnlace, setParaEnlace] = useState<Usuario | null>(null)
  const [porCambiarEstado, setPorCambiarEstado] = useState<Usuario | null>(null)

  useEffect(() => {
    let cancelado = false // descarta respuestas de consultas ya superadas
    servicio
      .listar({
        page: pagina,
        page_size: TAMANO_PAGINA,
        q: busquedaDebounced.trim() || undefined,
        esta_activo: FILTRO_A_PARAMETRO[filtroEstado],
      })
      .then((resultado) => {
        if (cancelado) return
        setDatos(resultado)
        setError(null)
      })
      .catch((e) => {
        if (!cancelado) setError(mensajeDeError(e, `No se pudo cargar el listado de ${etiquetaPlural}.`))
      })
      .finally(() => {
        if (!cancelado) setCargando(false)
      })
    return () => {
      cancelado = true
    }
  }, [servicio, etiquetaPlural, pagina, busquedaDebounced, filtroEstado, recarga])

  const recargar = () => {
    setCargando(true)
    setRecarga((n) => n + 1)
  }

  const onBusqueda = (valor: string) => {
    setBusqueda(valor)
    setPagina(1)
  }

  const onFiltroEstado = (valor: FiltroEstado) => {
    setCargando(true)
    setFiltroEstado(valor)
    setPagina(1)
  }

  const irAPagina = (nueva: number) => {
    setCargando(true)
    setPagina(nueva)
  }

  const nombreCompleto = (u: Usuario) => `${u.nombres} ${u.apellidos}`
  const pendiente = (u: Usuario) => u.estado_cuenta === 'PENDIENTE_ACTIVACION'

  const onGuardado = (usuario: Usuario) => {
    const esNuevo = enEdicion === null
    setEnEdicion(undefined)
    setAviso(
      esNuevo
        ? `Usuario ${nombreCompleto(usuario)} creado. Se envió una invitación a ${usuario.email} para que active su cuenta.`
        : `Cambios guardados en ${nombreCompleto(usuario)}.`,
    )
    recargar()
  }

  const confirmarCambioEstado = async () => {
    if (!porCambiarEstado) return
    const actualizado = await servicio.cambiarEstado(porCambiarEstado.id, !porCambiarEstado.esta_activo)
    setPorCambiarEstado(null)
    setAviso(`${nombreCompleto(actualizado)} ${actualizado.esta_activo ? 'activado' : 'desactivado'}.`)
    recargar()
  }

  const confirmarEnlace = async () => {
    if (!paraEnlace) return
    const mensaje = pendiente(paraEnlace)
      ? await servicio.reenviarInvitacion(paraEnlace.id)
      : await servicio.enviarRecuperacion(paraEnlace.id)
    setParaEnlace(null)
    setAviso(`${mensaje}.`)
    recargar()
  }

  const hayFiltros = Boolean(busquedaDebounced.trim()) || filtroEstado !== 'todos'

  return (
    <div className="space-y-4">
      <AvisoExito mensaje={aviso} onCerrar={() => setAviso(null)} />
      <AlertaError mensaje={error} />

      <DataTable
        caption={`Listado de ${etiquetaPlural}`}
        barra={
          // Filtros y acción principal en una sola fila
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <div className="relative flex-1">
              <label className="sr-only" htmlFor="buscar-usuario">Buscar usuario</label>
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-subtle" aria-hidden="true" />
              <input
                id="buscar-usuario"
                type="search"
                value={busqueda}
                onChange={(e) => onBusqueda(e.target.value)}
                placeholder="Buscar por nombre, documento o correo…"
                className={`${claseInput(false)} pl-9`}
              />
            </div>
            <label className="sr-only" htmlFor="filtro-estado-usuario">Filtrar por estado</label>
            <select
              id="filtro-estado-usuario"
              value={filtroEstado}
              onChange={(e) => onFiltroEstado(e.target.value as FiltroEstado)}
              className={`${claseInput(false)} sm:w-40`}
            >
              <option value="todos">Todos</option>
              <option value="activos">Activos</option>
              <option value="inactivos">Inactivos</option>
            </select>
            <button type="button" className="btn-primary" onClick={() => setEnEdicion(null)}>
              <Plus className="h-4 w-4" aria-hidden="true" />
              Nuevo {etiqueta}
            </button>
          </div>
        }
        pie={datos && <Paginacion datos={datos} deshabilitado={cargando} onCambiar={irAPagina} />}
      >
        <thead>
          <tr>
            <th scope="col">Nombre</th>
            <th scope="col">Correo</th>
            <th scope="col">Documento</th>
            <th scope="col">Estado</th>
            <th scope="col" className="text-right">Acciones</th>
          </tr>
        </thead>
        <tbody>
          {cargando && !datos ? (
            <FilaCompleta columnas={COLUMNAS}>
              <LoadingState />
            </FilaCompleta>
          ) : datos && datos.items.length === 0 ? (
            <FilaCompleta columnas={COLUMNAS}>
              <EmptyState
                icono={hayFiltros ? UserRoundX : Users}
                titulo={`No se encontraron ${etiquetaPlural}.`}
                descripcion={hayFiltros ? 'Prueba con otra búsqueda o cambia el filtro de estado.' : undefined}
              />
            </FilaCompleta>
          ) : (
            datos?.items.map((u) => (
              <tr key={u.id}>
                <td className="whitespace-nowrap font-medium text-ink">
                  {u.apellidos}, {u.nombres}
                </td>
                <td className="text-ink-secondary">{u.email}</td>
                <td className="whitespace-nowrap text-ink-muted">
                  {u.numero_documento ? `${u.tipo_documento ?? ''} ${u.numero_documento}`.trim() : '—'}
                </td>
                <td>
                  <div className="flex flex-wrap gap-1.5">
                    <EstadoBadge activo={u.esta_activo} etiquetas={['Activo', 'Inactivo']} />
                    <EstadoCuentaBadge usuario={u} />
                  </div>
                </td>
                <td>
                  <div className="flex justify-end gap-0.5 whitespace-nowrap">
                    {servicio.actualizar && (
                      <button type="button" onClick={() => setEnEdicion(u)} className="btn-link" aria-label={`Editar ${nombreCompleto(u)}`}>
                        Editar
                      </button>
                    )}
                    {u.esta_activo && (
                      <button
                        type="button"
                        onClick={() => setParaEnlace(u)}
                        className="btn-link"
                        aria-label={
                          pendiente(u)
                            ? `Reenviar invitación a ${nombreCompleto(u)}`
                            : `Enviar enlace de restablecimiento a ${nombreCompleto(u)}`
                        }
                      >
                        {pendiente(u) ? 'Reenviar invitación' : 'Enviar enlace'}
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => setPorCambiarEstado(u)}
                      className={`btn-link ${u.esta_activo ? 'text-amber-700 hover:bg-amber-50 hover:text-amber-800' : 'text-emerald-700 hover:bg-emerald-50 hover:text-emerald-800'}`}
                      aria-label={`${u.esta_activo ? 'Desactivar' : 'Activar'} ${nombreCompleto(u)}`}
                    >
                      {u.esta_activo ? 'Desactivar' : 'Activar'}
                    </button>
                  </div>
                </td>
              </tr>
            ))
          )}
        </tbody>
      </DataTable>

      <UsuarioModal
        abierto={enEdicion !== undefined}
        etiqueta={etiqueta}
        usuario={enEdicion ?? null}
        servicio={servicio}
        onCerrar={() => setEnEdicion(undefined)}
        onGuardado={onGuardado}
      />

      <ConfirmarModal
        abierto={paraEnlace !== null}
        titulo={paraEnlace && pendiente(paraEnlace) ? 'Reenviar invitación' : 'Enviar enlace de restablecimiento'}
        textoConfirmar="Sí, enviar"
        onConfirmar={confirmarEnlace}
        onCerrar={() => setParaEnlace(null)}
      >
        {paraEnlace &&
          (pendiente(paraEnlace) ? (
            <>
              Se enviará una nueva invitación a <strong className="text-ink">{paraEnlace.email}</strong> para que active
              su cuenta. El enlace enviado antes dejará de funcionar.
            </>
          ) : (
            <>
              Se enviará a <strong className="text-ink">{paraEnlace.email}</strong> un enlace para que{' '}
              {nombreCompleto(paraEnlace)} defina una nueva contraseña. El enlace vence pronto y, al usarlo, se cierran
              sus sesiones abiertas. Tú no verás la contraseña.
            </>
          ))}
      </ConfirmarModal>

      <ConfirmarModal
        abierto={porCambiarEstado !== null}
        titulo={porCambiarEstado?.esta_activo ? 'Desactivar usuario' : 'Activar usuario'}
        textoConfirmar={porCambiarEstado?.esta_activo ? 'Sí, desactivar' : 'Sí, activar'}
        peligro={porCambiarEstado?.esta_activo}
        onConfirmar={confirmarCambioEstado}
        onCerrar={() => setPorCambiarEstado(null)}
      >
        {porCambiarEstado &&
          (porCambiarEstado.esta_activo ? (
            <>
              <strong className="text-ink">{nombreCompleto(porCambiarEstado)}</strong> no podrá iniciar sesión y se
              cerrarán sus sesiones abiertas.
            </>
          ) : (
            <>
              <strong className="text-ink">{nombreCompleto(porCambiarEstado)}</strong> podrá volver a iniciar sesión.
            </>
          ))}
      </ConfirmarModal>
    </div>
  )
}
