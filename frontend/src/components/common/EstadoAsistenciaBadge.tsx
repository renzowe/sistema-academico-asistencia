import type { EstadoAsistencia } from '../../types/asistencia.types'
import type { EstadoJustificacion } from '../../types/justificacion.types'
import StatusBadge, { type TonoEstado } from '../ui/StatusBadge'

const ASISTENCIA: Record<EstadoAsistencia, { etiqueta: string; tono: TonoEstado }> = {
  PRESENTE: { etiqueta: 'Presente', tono: 'exito' },
  TARDANZA: { etiqueta: 'Tardanza', tono: 'advertencia' },
  AUSENTE: { etiqueta: 'Ausente', tono: 'peligro' },
  JUSTIFICADO: { etiqueta: 'Justificado', tono: 'info' },
}

const JUSTIFICACION: Record<EstadoJustificacion, { etiqueta: string; tono: TonoEstado }> = {
  PENDIENTE: { etiqueta: 'Pendiente', tono: 'neutro' },
  APROBADA: { etiqueta: 'Aprobada', tono: 'exito' },
  RECHAZADA: { etiqueta: 'Rechazada', tono: 'peligro' },
}

/** Estado de asistencia: color + texto (nunca solo color). */
export function EstadoAsistenciaBadge({ estado }: { estado: EstadoAsistencia }) {
  const { etiqueta, tono } = ASISTENCIA[estado]
  return <StatusBadge tono={tono}>{etiqueta}</StatusBadge>
}

export function EstadoJustificacionBadge({ estado }: { estado: EstadoJustificacion }) {
  const { etiqueta, tono } = JUSTIFICACION[estado]
  return <StatusBadge tono={tono}>{etiqueta}</StatusBadge>
}
