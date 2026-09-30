/** Contratos de la estructura académica (app/schemas/academico.py). */

interface Auditable {
  id: string
  created_at: string
  updated_at: string
}

export interface Carrera extends Auditable {
  codigo: string
  nombre: string
  descripcion: string | null
  esta_activa: boolean
  total_cursos: number
}

export interface CarreraPayload {
  codigo: string
  nombre: string
  descripcion: string | null
  esta_activa?: boolean
}

export interface Periodo extends Auditable {
  nombre: string
  /** Fecha ISO (YYYY-MM-DD) */
  fecha_inicio: string
  fecha_fin: string
  es_actual: boolean
  total_secciones: number
}

export interface PeriodoPayload {
  nombre: string
  fecha_inicio: string
  fecha_fin: string
}

export interface Curso extends Auditable {
  carrera_id: string
  codigo: string
  nombre: string
  creditos: number
  carrera: { id: string; codigo: string; nombre: string }
  total_secciones: number
}

export interface CursoPayload {
  carrera_id: string
  codigo: string
  nombre: string
  creditos: number
}

export interface Seccion extends Auditable {
  curso_id: string
  periodo_id: string
  codigo: string
  capacidad_maxima: number
  curso: { id: string; codigo: string; nombre: string; carrera_id: string }
  periodo: { id: string; nombre: string; es_actual: boolean }
}

export interface SeccionPayload {
  curso_id: string
  periodo_id: string
  codigo: string
  capacidad_maxima: number
}

export interface FiltrosPaginados {
  page: number
  page_size: number
  q?: string
}

export interface FiltrosCarreras extends FiltrosPaginados {
  esta_activa?: boolean
}

export interface FiltrosCursos extends FiltrosPaginados {
  carrera_id?: string
}

export interface FiltrosSecciones extends FiltrosPaginados {
  curso_id?: string
  periodo_id?: string
  carrera_id?: string
}
