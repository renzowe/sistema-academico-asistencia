import { ChevronLeft } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'

/**
 * Encabezado de página: título (h1), descripción opcional, acciones a la
 * derecha y, si aplica, enlace para volver. Es el mismo en los cuatro roles.
 */
export default function PageHeader({
  titulo,
  descripcion,
  acciones,
  volver,
  meta,
}: {
  titulo: ReactNode
  descripcion?: ReactNode
  acciones?: ReactNode
  volver?: { to: string; etiqueta: string }
  /** Insignias junto al título (fuera del h1, para no alterar su nombre accesible) */
  meta?: ReactNode
}) {
  return (
    <div className="space-y-3">
      {volver && (
        <Link
          to={volver.to}
          className="inline-flex items-center gap-1 text-sm font-medium text-ink-muted transition-colors hover:text-ink"
        >
          <ChevronLeft className="h-4 w-4" aria-hidden="true" />
          {volver.etiqueta}
        </Link>
      )}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <h1 className="text-xl font-semibold text-ink sm:text-2xl">{titulo}</h1>
            {meta}
          </div>
          {descripcion && <div className="mt-1 text-sm text-ink-muted">{descripcion}</div>}
        </div>
        {acciones && <div className="flex shrink-0 flex-wrap items-center gap-2">{acciones}</div>}
      </div>
    </div>
  )
}
