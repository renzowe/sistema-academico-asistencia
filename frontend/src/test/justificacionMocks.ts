import type { Justificacion, MiAsistencia } from '../types/justificacion.types'

const CURSO = { id: 'c-1', codigo: 'CS101', nombre: 'Programación I', carrera_id: 'ca-1' }

export const miAsistencia = (a: Partial<MiAsistencia> = {}): MiAsistencia => ({
  registro_id: 'r-1', sesion_id: 'ses-1', fecha_clase: '2026-09-28', curso: CURSO, seccion_codigo: 'SEC-01',
  estado: 'AUSENTE', metodo: null, justificacion: null, puede_justificar: true, plazo_hasta: '2026-10-05', ...a,
})

export const justificacion = (j: Partial<Justificacion> = {}): Justificacion => ({
  id: 'j-1', asistencia_id: 'r-1', motivo: 'Cita médica programada', estado_original: 'AUSENTE',
  estado: 'PENDIENTE', tiene_documento: true, documento_nombre: 'certificado.pdf',
  fecha_solicitud: '2026-09-28T15:00:00Z', fecha_resolucion: null, comentario_resolucion: null,
  revisado_por_nombre: null, sesion_id: 'ses-1', fecha_clase: '2026-09-28', curso: CURSO, seccion_codigo: 'SEC-01',
  estudiante: { id: 'e-1', nombres: 'Ana', apellidos: 'Pérez', email: 'ana@prueba.com', numero_documento: null, esta_activo: true },
  puede_resolver: true, ...j,
})
