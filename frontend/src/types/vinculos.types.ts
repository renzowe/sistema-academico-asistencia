/** Contratos de la Fase 8 (app/schemas/vinculos.py). */
import type { Periodo } from './academico.types'

export interface UsuarioResumen {
  id: string
  nombres: string
  apellidos: string
  email: string
  numero_documento: string | null
  esta_activo: boolean
}

export interface AsignacionDocente {
  id: string
  seccion_id: string
  es_titular: boolean
  docente: UsuarioResumen
  created_at: string
}

export type EstadoMatricula = 'MATRICULADO' | 'RETIRADO'

export interface Matricula {
  id: string
  seccion_id: string
  estado: EstadoMatricula
  fecha_matricula: string
  estudiante: UsuarioResumen
}

export interface Horario {
  id: string
  seccion_id: string
  /** 1 = lunes … 7 = domingo */
  dia_semana: number
  /** "HH:MM:SS" */
  hora_inicio: string
  hora_fin: string
  aula: string | null
  latitud: number | null
  longitud: number | null
  radio_metros: number | null
}

export type HorarioPayload = Omit<Horario, 'id' | 'seccion_id'>

type PeriodoResumen = Pick<Periodo, 'id' | 'nombre' | 'es_actual'>
interface CursoResumen {
  id: string
  codigo: string
  nombre: string
  carrera_id: string
}
interface SeccionBasica {
  id: string
  codigo: string
  capacidad_maxima: number
}

export interface SeccionDelDocente {
  seccion: SeccionBasica
  curso: CursoResumen
  periodo: PeriodoResumen
  es_titular: boolean
  total_matriculados: number
  horarios: Horario[]
}

export interface SeccionDelEstudiante {
  seccion: SeccionBasica
  curso: CursoResumen
  periodo: PeriodoResumen
  fecha_matricula: string
  docentes: { nombres: string; apellidos: string; es_titular: boolean }[]
  horarios: Horario[]
}

export interface MisCursos<T> {
  periodo: PeriodoResumen | null
  secciones: T[]
}
