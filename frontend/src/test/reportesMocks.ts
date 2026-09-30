import type { Indicadores, SabanaSeccion, SeccionIndicadores } from '../types/reportes.types'

export const indicadores = (i: Partial<Indicadores> = {}): Indicadores => ({
  total_sesiones: 4, presentes: 3, tardanzas: 0, ausentes: 1, justificados: 0, faltas_computables: 1,
  porcentaje_asistencia: 75, porcentaje_inasistencia: 25, en_riesgo: false, ...i,
})

const CURSO = { id: 'c-1', codigo: 'CS101', nombre: 'Programación I', carrera_id: 'ca-1' }
const ESTUDIANTE = { id: 'e-1', nombres: 'Ana', apellidos: 'Pérez', email: 'ana@prueba.com', numero_documento: null, esta_activo: true }

export const seccionIndicadores = (s: Partial<SeccionIndicadores> = {}): SeccionIndicadores => ({
  seccion_id: 's-1', seccion_codigo: 'SEC-01', curso: CURSO, total_estudiantes: 30, estudiantes_en_riesgo: 2,
  indicadores: indicadores(), ...s,
})

export const sabana = (s: Partial<SabanaSeccion> = {}): SabanaSeccion => ({
  seccion_id: 's-1', seccion_codigo: 'SEC-01', curso: CURSO,
  periodo: { id: 'p-1', nombre: '2026-I', es_actual: true },
  politica: { umbral_inasistencia: 30, tardanzas_por_falta: 0 },
  desde: null, hasta: null,
  sesiones: [
    { id: 'ses-1', fecha: '2026-09-01', hora_apertura: '2026-09-01T13:00:00Z' },
    { id: 'ses-2', fecha: '2026-09-02', hora_apertura: '2026-09-02T13:00:00Z' },
  ],
  filas: [
    { estudiante: ESTUDIANTE, estados: ['PRESENTE', 'AUSENTE'], indicadores: indicadores({ porcentaje_inasistencia: 50, en_riesgo: true }) },
    {
      estudiante: { ...ESTUDIANTE, id: 'e-2', nombres: 'Beto', apellidos: 'Ruiz' },
      estados: [null, 'TARDANZA'],
      indicadores: indicadores({ porcentaje_inasistencia: 0 }),
    },
  ],
  resumen: indicadores({ porcentaje_asistencia: 66.7, porcentaje_inasistencia: 33.3 }),
  estudiantes_en_riesgo: 1,
  ...s,
})
