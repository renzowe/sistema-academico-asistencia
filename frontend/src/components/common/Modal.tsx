import { X } from 'lucide-react'
import { useEffect, useId, useRef, type ReactNode } from 'react'
import { createPortal } from 'react-dom'

interface ModalProps {
  abierto: boolean
  titulo: string
  onCerrar: () => void
  children: ReactNode
  /** Ancho máximo del panel (clase Tailwind) */
  ancho?: string
  /** Texto de apoyo bajo el título */
  descripcion?: ReactNode
}

/**
 * Diálogo modal accesible: foco al abrir, Escape o clic en el fondo para
 * cerrar, y el foco vuelve al elemento que lo abrió al cerrarse. Se monta en
 * <body> (portal) para que ningún contenedor altere su posición fija.
 */
export default function Modal({ abierto, titulo, onCerrar, children, ancho = 'max-w-lg', descripcion }: ModalProps) {
  const tituloId = useId()
  const panelRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!abierto) return
    const previo = document.activeElement as HTMLElement | null
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onCerrar()
    }
    document.addEventListener('keydown', onKey)
    panelRef.current?.focus()
    return () => {
      document.removeEventListener('keydown', onKey)
      previo?.focus?.()
    }
  }, [abierto, onCerrar])

  if (!abierto) return null

  return createPortal(
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto p-4 sm:items-center">
      <div className="fixed inset-0 bg-slate-900/40 animate-fade-in" onClick={onCerrar} aria-hidden="true" />
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={tituloId}
        tabIndex={-1}
        className={`relative my-8 w-full ${ancho} rounded-xl border border-line bg-surface shadow-pop animate-slide-up focus:outline-none`}
      >
        <div className="flex items-start justify-between gap-4 px-6 pt-5">
          <div className="min-w-0">
            <h2 id={tituloId} className="text-base font-semibold text-ink">
              {titulo}
            </h2>
            {descripcion && <div className="mt-1 text-sm text-ink-muted">{descripcion}</div>}
          </div>
          <button
            type="button"
            onClick={onCerrar}
            className="-mr-2 -mt-1 rounded-md p-1.5 text-ink-muted transition-colors hover:bg-surface-subtle hover:text-ink"
            aria-label="Cerrar"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
        <div className="px-6 pb-6 pt-4">{children}</div>
      </div>
    </div>,
    document.body,
  )
}

/** Pie de acciones de un diálogo: botones alineados a la derecha (apilados en móvil). */
export function AccionesModal({ children }: { children: ReactNode }) {
  return <div className="flex flex-col-reverse gap-2 pt-2 sm:flex-row sm:justify-end">{children}</div>
}
