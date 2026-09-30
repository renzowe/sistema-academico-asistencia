import type { RolUsuario } from './user.types'

/** Acciones de la bitácora (app/models/enums.py · AccionAuditoria). */
export type AccionAuditoria =
  | 'LOGIN_SUPERADMIN'
  | 'LOGIN_BLOQUEADO'
  | 'INSTITUCION_CREADA'
  | 'INSTITUCION_ACTUALIZADA'
  | 'INSTITUCION_SUSPENDIDA'
  | 'INSTITUCION_REACTIVADA'
  | 'CONFIGURACION_ACTUALIZADA'
  | 'USUARIO_CREADO'
  | 'USUARIO_ACTUALIZADO'
  | 'USUARIO_DESACTIVADO'
  | 'USUARIO_REACTIVADO'
  | 'PASSWORD_RESTABLECIDA'
  | 'ASISTENCIA_REGULARIZADA'
  | 'JUSTIFICACION_APROBADA'
  | 'JUSTIFICACION_RECHAZADA'
  | 'INVITACION_ENVIADA'
  | 'INVITACION_REENVIADA'
  | 'CUENTA_ACTIVADA'
  | 'RECUPERACION_SOLICITADA'

export type ValoresAuditoria = Record<string, unknown>

export interface EventoAuditoria {
  id: string
  created_at: string
  accion: AccionAuditoria
  entidad_afectada: string
  entidad_id: string | null
  valores_anteriores: ValoresAuditoria | null
  valores_nuevos: ValoresAuditoria | null
  ip_address: string | null
  user_agent: string | null
  /** Para un administrador institucional, el SUPERADMIN llega anonimizado (id y email nulos). */
  usuario: { id: string | null; nombre: string; email: string | null; rol: RolUsuario } | null
  institucion: { id: string; nombre: string } | null
}

export interface FiltrosAuditoria {
  desde?: string
  hasta?: string
  accion?: AccionAuditoria
  q?: string
  /** Solo SUPERADMIN */
  institucion_id?: string
  solo_plataforma?: boolean
}
