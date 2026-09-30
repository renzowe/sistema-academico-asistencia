/** Contratos de /api/v1/instituciones (app/schemas/institucion.py). */
import type { ConfiguracionInstitucion, Institucion } from './user.types'

export interface InstitucionDetalle extends Institucion {
  total_usuarios: number
}

export interface AdminInicialPayload {
  email: string
  nombres: string
  apellidos: string
  tipo_documento?: string | null
  numero_documento?: string | null
}

/** Cuerpo de PUT /instituciones/{id} */
export interface InstitucionPayload {
  nombre: string
  slug: string
  dominio: string | null
  logo_url: string | null
  configuracion: ConfiguracionInstitucion
}

/** Cuerpo de POST /instituciones */
export interface InstitucionCreatePayload extends InstitucionPayload {
  admin_inicial?: AdminInicialPayload | null
}

export interface FiltrosInstituciones {
  page: number
  page_size: number
  q?: string
  esta_activa?: boolean
}

export interface InstitucionesEstadisticas {
  total: number
  activas: number
  suspendidas: number
  total_usuarios: number
  administradores: number
  docentes: number
  estudiantes: number
  /** Instituciones activas sin ningún administrador activo */
  activas_sin_administrador: number
  sesiones_ultimos_7_dias: number
  instituciones_con_actividad: number
}

/** Panel del administrador institucional (GET /institucion/resumen). */
export interface ResumenInstitucional {
  periodo: { id: string; nombre: string; fecha_inicio: string; fecha_fin: string } | null
  estudiantes_activos: number
  docentes_activos: number
  carreras_activas: number
  cursos: number
  secciones: number
  matriculas: number
  justificaciones_pendientes: number
}
