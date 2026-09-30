/** Contratos de la Fase 9 (app/schemas/asistencia.py). */
import type { ModoGeo } from './user.types'
import type { UsuarioResumen } from './vinculos.types'

export type EstadoSesion = 'PROGRAMADA' | 'ABIERTA' | 'FINALIZADA' | 'CANCELADA'
export type EstadoAsistencia = 'PRESENTE' | 'TARDANZA' | 'AUSENTE' | 'JUSTIFICADO'
/** Estados que el docente registra a mano */
export type EstadoManual = Extract<EstadoAsistencia, 'PRESENTE' | 'TARDANZA' | 'AUSENTE'>
export type MetodoAsistencia = 'MANUAL_DOCENTE' | 'QR_DINAMICO' | 'REGULARIZACION_ADMIN'

export interface ResumenAsistencia {
  total: number
  presentes: number
  tardanzas: number
  ausentes: number
  justificados: number
  sin_marcar: number
}

export interface SesionClase {
  id: string
  seccion_id: string
  abierta_por_id: string
  horario_id: string | null
  fecha: string
  hora_apertura: string
  hora_cierre: string | null
  estado: EstadoSesion
  modo_geo: ModoGeo
  latitud_aula: number | null
  longitud_aula: number | null
  radio_permitido_metros: number | null
  resumen: ResumenAsistencia
}

export interface AsistenciaItem {
  estudiante: UsuarioResumen
  registro_id: string | null
  /** null: matriculado después de abrir la sesión, aún sin registro */
  estado: EstadoAsistencia | null
  metodo: MetodoAsistencia | null
  fecha_hora_marcado: string | null
  observaciones: string | null
  /** Solo resultado de la geocerca; las coordenadas del estudiante no se exponen */
  distancia_metros_calculada: number | null
  es_valido_geo: boolean | null
}

/** Opciones al abrir la sesión; lo omitido lo completa el backend (horario / institución). */
export interface AbrirSesionPayload {
  modo_geo?: ModoGeo
  latitud_aula?: number
  longitud_aula?: number
  radio_permitido_metros?: number
}

export interface ListaAsistencia {
  sesion: SesionClase
  asistencias: AsistenciaItem[]
}

export interface MarcaAsistencia {
  estudiante_id: string
  estado: EstadoManual
  observaciones?: string | null
}
