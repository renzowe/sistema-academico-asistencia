/** Contratos de la Fase 13 (app/schemas/reportes.py). */
import type { EstadoAsistencia } from './asistencia.types'
import type { UsuarioResumen } from './vinculos.types'

export interface Indicadores {
  total_sesiones: number
  presentes: number
  tardanzas: number
  ausentes: number
  justificados: number
  faltas_computables: number
  porcentaje_asistencia: number
  porcentaje_inasistencia: number
  en_riesgo: boolean
}

export interface PoliticaAsistencia {
  umbral_inasistencia: number
  tardanzas_por_falta: number
}

interface CursoResumen {
  id: string
  codigo: string
  nombre: string
  carrera_id: string
}
type PeriodoResumen = { id: string; nombre: string; es_actual: boolean }

export interface SabanaSeccion {
  seccion_id: string
  seccion_codigo: string
  curso: CursoResumen
  periodo: PeriodoResumen
  politica: PoliticaAsistencia
  desde: string | null
  hasta: string | null
  sesiones: { id: string; fecha: string; hora_apertura: string }[]
  filas: { estudiante: UsuarioResumen; estados: (EstadoAsistencia | null)[]; indicadores: Indicadores }[]
  resumen: Indicadores
  estudiantes_en_riesgo: number
}

export interface ResumenEstudiante {
  estudiante: UsuarioResumen
  periodo: PeriodoResumen | null
  politica: PoliticaAsistencia
  cursos: { seccion_id: string; seccion_codigo: string; curso: CursoResumen; indicadores: Indicadores }[]
}

export interface SeccionIndicadores {
  seccion_id: string
  seccion_codigo: string
  curso: CursoResumen
  total_estudiantes: number
  estudiantes_en_riesgo: number
  indicadores: Indicadores
}

export interface KPIsInstitucion {
  periodo: PeriodoResumen | null
  politica: PoliticaAsistencia
  sesiones_cerradas: number
  indicadores: Indicadores
  matriculas_en_riesgo: number
  secciones: SeccionIndicadores[]
}

export interface ReporteDocente {
  periodo: PeriodoResumen | null
  politica: PoliticaAsistencia
  secciones: SeccionIndicadores[]
}
