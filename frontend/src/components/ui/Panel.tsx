import type { ReactNode } from 'react'

/**
 * Bloque con encabezado (título + acciones) y contenido. Es la unidad visual
 * de los paneles: listas, rankings, actividad reciente, etc.
 */
export default function Panel({
  titulo,
  descripcion,
  acciones,
  children,
  etiqueta,
  sinRelleno = false,
  className = '',
}: {
  titulo: ReactNode
  descripcion?: ReactNode
  acciones?: ReactNode
  children: ReactNode
  /** Nombre accesible de la región (por defecto, el título si es texto) */
  etiqueta?: string
  /** El contenido llega hasta los bordes (listas con separadores, tablas) */
  sinRelleno?: boolean
  className?: string
}) {
  return (
    <section
      aria-label={etiqueta ?? (typeof titulo === 'string' ? titulo : undefined)}
      className={`overflow-hidden rounded-xl border border-line bg-surface shadow-card ${className}`}
    >
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1 border-b border-line px-5 py-4">
        <div className="min-w-0">
          <h2 className="text-sm font-semibold text-ink">{titulo}</h2>
          {descripcion && <p className="mt-0.5 text-xs text-ink-muted">{descripcion}</p>}
        </div>
        {acciones && <div className="flex shrink-0 items-center gap-2 text-xs">{acciones}</div>}
      </div>
      <div className={sinRelleno ? '' : 'px-5 py-4'}>{children}</div>
    </section>
  )
}

/** Título visible de un grupo de indicadores (la región conserva su aria-label). */
export function TituloGrupo({ children }: { children: ReactNode }) {
  return <h2 className="mb-3 text-xs font-semibold uppercase tracking-wider text-ink-muted">{children}</h2>
}
