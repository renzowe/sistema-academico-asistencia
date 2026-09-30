import { Inbox, Loader2, type LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

/** Estado vacío: icono, mensaje y (opcional) una acción para salir de él. */
export function EmptyState({
  titulo,
  descripcion,
  icono: Icono = Inbox,
  accion,
  compacto = false,
}: {
  titulo: string
  descripcion?: ReactNode
  icono?: LucideIcon
  accion?: ReactNode
  compacto?: boolean
}) {
  return (
    <div className={`flex flex-col items-center justify-center text-center ${compacto ? 'px-4 py-8' : 'px-6 py-12'}`}>
      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-surface-subtle text-ink-muted">
        <Icono className="h-5 w-5" aria-hidden="true" />
      </div>
      <p className="text-sm font-medium text-ink">{titulo}</p>
      {descripcion && <p className="mt-1 max-w-sm text-sm text-ink-muted">{descripcion}</p>}
      {accion && <div className="mt-4">{accion}</div>}
    </div>
  )
}

/** Carga en curso dentro de una sección (el texto se anuncia a lectores de pantalla). */
export function LoadingState({ mensaje = 'Cargando…', compacto = false }: { mensaje?: string; compacto?: boolean }) {
  return (
    <div aria-live="polite" className={`flex items-center justify-center gap-2 text-sm text-ink-muted ${compacto ? 'py-6' : 'py-12'}`}>
      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
      <span>{mensaje}</span>
    </div>
  )
}
