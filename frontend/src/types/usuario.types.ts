/** Contratos de /api/v1/usuarios (app/schemas/usuario.py). */
import type { Pagina } from './common.types'
import type { RolUsuario, Usuario } from './user.types'

/** Roles que el ADMIN_INSTITUCION puede crear y gestionar. */
export type RolGestionable = Extract<RolUsuario, 'DOCENTE' | 'ESTUDIANTE'>

export interface UsuarioDatosPayload {
  email: string
  nombres: string
  apellidos: string
  tipo_documento: string | null
  numero_documento: string | null
}

/** Alta sin contraseña: el usuario la define con el enlace de invitación. */
export interface UsuarioCreatePayload extends UsuarioDatosPayload {
  rol: RolGestionable
}

export interface FiltrosUsuarios {
  page: number
  page_size: number
  rol?: RolGestionable
  q?: string
  esta_activo?: boolean
}

/** Datos de alta: solo datos personales (el rol lo fija quien crea; la contraseña, el propio usuario). */
export type UsuarioNuevoPayload = UsuarioDatosPayload

export type FiltrosGestionUsuarios = Omit<FiltrosUsuarios, 'rol'>

/**
 * Operaciones que usa la pantalla genérica de gestión de usuarios. La
 * implementan el ADMIN_INSTITUCION (docentes/estudiantes de su institución) y
 * el SUPERADMIN (administradores de una institución).
 */
export interface ServicioGestionUsuarios {
  listar(filtros: FiltrosGestionUsuarios): Promise<Pagina<Usuario>>
  crear(payload: UsuarioNuevoPayload): Promise<Usuario>
  /** Opcional: si no existe, la pantalla no ofrece "Editar". */
  actualizar?(id: string, payload: UsuarioDatosPayload): Promise<Usuario>
  cambiarEstado(id: string, esta_activo: boolean): Promise<Usuario>
  /** Cuentas pendientes: nueva invitación (anula la anterior). Devuelve el mensaje del servidor. */
  reenviarInvitacion(id: string): Promise<string>
  /** Cuentas activadas: enlace para que el usuario defina una nueva contraseña. */
  enviarRecuperacion(id: string): Promise<string>
}
