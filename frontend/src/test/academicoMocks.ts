import type { Carrera, Curso, Periodo, Seccion } from '../types/academico.types'

const AUDIT = { created_at: '2026-09-28T00:00:00Z', updated_at: '2026-09-28T00:00:00Z' }

export const pagina = <T,>(items: T[]) => ({
  items,
  total: items.length,
  page: 1,
  page_size: 100,
  pages: items.length ? 1 : 0,
})

export const periodo = (p: Partial<Periodo> = {}): Periodo => ({
  id: 'p-1', nombre: '2026-I', fecha_inicio: '2026-03-01', fecha_fin: '2026-07-31',
  es_actual: false, total_secciones: 0, ...AUDIT, ...p,
})

export const carrera = (c: Partial<Carrera> = {}): Carrera => ({
  id: 'c-1', codigo: 'ING-SIS', nombre: 'Ingeniería de Sistemas', descripcion: null,
  esta_activa: true, total_cursos: 1, ...AUDIT, ...c,
})

export const curso = (c: Partial<Curso> = {}): Curso => ({
  id: 'cu-1', carrera_id: 'c-1', codigo: 'CS101', nombre: 'Programación I', creditos: 4,
  carrera: { id: 'c-1', codigo: 'ING-SIS', nombre: 'Ingeniería de Sistemas' }, total_secciones: 0,
  ...AUDIT, ...c,
})

export const seccion = (s: Partial<Seccion> = {}): Seccion => ({
  id: 's-1', curso_id: 'cu-1', periodo_id: 'p-1', codigo: 'SEC-01', capacidad_maxima: 40,
  curso: { id: 'cu-1', codigo: 'CS101', nombre: 'Programación I', carrera_id: 'c-1' },
  periodo: { id: 'p-1', nombre: '2026-I', es_actual: true },
  ...AUDIT, ...s,
})
