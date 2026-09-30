/** Contratos de la Fase 12 (app/schemas/justificacion.py). */
import type { EstadoAsistencia, MetodoAsistencia } from './asistencia.types'
import type { UsuarioResumen } from './vinculos.types'

export type EstadoJustificacion = 'PENDIENTE' | 'APROBADA' | 'RECHAZADA'

interface CursoResumen {
  id: string
  codigo: string
  nombre: string
  carrera_id: string
}

export interface Justificacion {
  id: string
  asistencia_id: string
  motivo: string
  estado_original: EstadoAsistencia
  estado: EstadoJustificacion
  tiene_documento: boolean
  documento_nombre: string | null
  fecha_solicitud: string
  fecha_resolucion: string | null
  comentario_resolucion: string | null
  revisado_por_nombre: string | null
  sesion_id: string
  fecha_clase: string
  curso: CursoResumen
  seccion_codigo: string
  estudiante: UsuarioResumen
  /** Si quien consulta puede aprobar o rechazar */
  puede_resolver: boolean
}

export interface MiAsistencia {
  registro_id: string
  sesion_id: string
  fecha_clase: string
  curso: CursoResumen
  seccion_codigo: string
  estado: EstadoAsistencia
  metodo: MetodoAsistencia | null
  justificacion: { id: string; estado: EstadoJustificacion } | null
  puede_justificar: boolean
  plazo_hasta: string | null
}

export interface MisAsistencias {
  periodo: { id: string; nombre: string; es_actual: boolean } | null
  items: MiAsistencia[]
}

export type DecisionJustificacion = Exclude<EstadoJustificacion, 'PENDIENTE'>
