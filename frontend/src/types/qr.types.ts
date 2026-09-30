/** Contratos de la Fase 10 (app/schemas/qr.py). */
import type { EstadoAsistencia } from './asistencia.types'

export interface QRToken {
  token: string
  expira_en: string
  vigencia_segundos: number
}

export interface MarcarQRResultado {
  sesion_id: string
  estado: EstadoAsistencia
  fecha_hora_marcado: string | null
  /** true: ya tenía la asistencia registrada y no se modificó */
  ya_registrado: boolean
  curso: { id: string; codigo: string; nombre: string; carrera_id: string }
  seccion_codigo: string
  /** Resultado de la geocerca (null si la sesión no la usa o no se aportó ubicación) */
  distancia_metros: number | null
  es_valido_geo: boolean | null
}

export interface UbicacionMarcado {
  latitud: number
  longitud: number
  precision_metros?: number | null
}
