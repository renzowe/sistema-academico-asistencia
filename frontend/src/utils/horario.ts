import type { Horario } from '../types/vinculos.types'

export const DIAS_SEMANA = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo'] as const

/** 1 = lunes … 7 = domingo */
export function nombreDia(dia: number): string {
  return DIAS_SEMANA[dia - 1] ?? `Día ${dia}`
}

/** "08:00:00" → "08:00" */
export function formatearHora(hora: string): string {
  return hora.slice(0, 5)
}

export function rangoHorario(h: Pick<Horario, 'hora_inicio' | 'hora_fin'>): string {
  return `${formatearHora(h.hora_inicio)}–${formatearHora(h.hora_fin)}`
}

export function ordenarHorarios<T extends Pick<Horario, 'dia_semana' | 'hora_inicio'>>(horarios: T[]): T[] {
  return [...horarios].sort((a, b) => a.dia_semana - b.dia_semana || a.hora_inicio.localeCompare(b.hora_inicio))
}
