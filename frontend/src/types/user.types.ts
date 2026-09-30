/**
 * Tipos de dominio para Institución y Usuario.
 * Reflejan los modelos del backend (app/models/institucion.py y usuario.py).
 * Los UUID y fechas llegan serializados como string desde la API.
 */

// Se usan uniones de literales en lugar de `enum` (tsconfig: erasableSyntaxOnly)
export const ROLES_USUARIO = [
  'SUPERADMIN',
  'ADMIN_INSTITUCION',
  'DOCENTE',
  'ESTUDIANTE',
] as const

export type RolUsuario = (typeof ROLES_USUARIO)[number]

export type ModoGeo = 'DESACTIVADO' | 'OPCIONAL' | 'OBLIGATORIO'

export interface ConfiguracionInstitucion {
  tolerancia_tardanza_minutos: number
  /** Porcentaje de inasistencia para alerta/inhabilitación (configurable por institución) */
  umbral_inasistencia: number
  modo_geo_por_defecto: ModoGeo
  radio_geo_por_defecto_metros: number
  /** Días desde la fecha de la clase para solicitar una justificación */
  plazo_justificacion_dias: number
  /** Si los docentes pueden aprobar/rechazar justificaciones de sus secciones */
  docente_resuelve_justificaciones: boolean
  /** Tardanzas que equivalen a una falta en el cómputo de inasistencias (0 = ninguna) */
  tardanzas_por_falta: number
}

export interface Institucion {
  id: string
  nombre: string
  slug: string
  dominio: string | null
  logo_url: string | null
  esta_activa: boolean
  configuracion: ConfiguracionInstitucion
  created_at: string
  updated_at: string
}

export interface Usuario {
  id: string
  /** null únicamente para el rol SUPERADMIN */
  institucion_id: string | null
  /** Único en toda la plataforma, siempre en minúsculas */
  email: string
  nombres: string
  apellidos: string
  tipo_documento: string | null
  numero_documento: string | null
  rol: RolUsuario
  esta_activo: boolean
  /** La cuenta se activa con el enlace de invitación que recibe por correo */
  estado_cuenta: EstadoCuenta
  activado_at: string | null
  /** Vencimiento de la invitación pendiente; null si no hay (usada, anulada o nunca enviada) */
  invitacion_expira_en: string | null
  created_at: string
  updated_at: string
}

export type EstadoCuenta = 'PENDIENTE_ACTIVACION' | 'ACTIVADA'
