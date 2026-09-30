import type { ReactNode } from 'react'

export type TonoEstado = 'neutro' | 'exito' | 'advertencia' | 'peligro' | 'info' | 'marca'

const TONOS: Record<TonoEstado, { caja: string; punto: string }> = {
  neutro: { caja: 'bg-slate-100 text-slate-700 ring-slate-200', punto: 'bg-slate-400' },
  exito: { caja: 'bg-emerald-50 text-emerald-700 ring-emerald-200', punto: 'bg-emerald-500' },
  advertencia: { caja: 'bg-amber-50 text-amber-800 ring-amber-200', punto: 'bg-amber-500' },
  peligro: { caja: 'bg-red-50 text-red-700 ring-red-200', punto: 'bg-red-500' },
  info: { caja: 'bg-sky-50 text-sky-700 ring-sky-200', punto: 'bg-sky-500' },
  marca: { caja: 'bg-primary-50 text-primary-700 ring-primary-200', punto: 'bg-primary-500' },
}

/**
 * Insignia de estado única para todo el sistema: tono + texto (+ punto opcional).
 * El color refuerza, nunca reemplaza, al texto.
 */
export default function StatusBadge({
  tono = 'neutro',
  punto = false,
  title,
  children,
}: {
  tono?: TonoEstado
  punto?: boolean
  title?: string
  children: ReactNode
}) {
  const { caja, punto: colorPunto } = TONOS[tono]
  return (
    <span className={`badge ring-1 ring-inset ${caja}`} title={title}>
      {punto && <span className={`status-dot h-1.5 w-1.5 ${colorPunto}`} aria-hidden="true" />}
      {children}
    </span>
  )
}
