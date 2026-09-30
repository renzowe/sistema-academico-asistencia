import { ChevronLeft, ChevronRight } from 'lucide-react'
import type { Pagina } from '../../types/common.types'

/** Pie de tabla: "Página x de y · N resultados" con Anterior/Siguiente. */
export default function Paginacion<T>({
  datos,
  deshabilitado = false,
  onCambiar,
}: {
  datos: Pagina<T>
  deshabilitado?: boolean
  onCambiar: (pagina: number) => void
}) {
  if (datos.total === 0) return null
  return (
    <nav
      aria-label="Paginación"
      className="flex flex-wrap items-center justify-between gap-3 border-t border-line bg-surface px-4 py-3 text-sm text-ink-muted"
    >
      <span className="tabular-nums">
        Página {datos.page} de {datos.pages} · {datos.total} resultado{datos.total === 1 ? '' : 's'}
      </span>
      <div className="flex gap-2">
        <button
          type="button"
          className="btn-secondary px-2.5 py-1.5 text-xs"
          disabled={datos.page <= 1 || deshabilitado}
          onClick={() => onCambiar(datos.page - 1)}
        >
          <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Anterior
        </button>
        <button
          type="button"
          className="btn-secondary px-2.5 py-1.5 text-xs"
          disabled={datos.page >= datos.pages || deshabilitado}
          onClick={() => onCambiar(datos.page + 1)}
        >
          Siguiente
          <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      </div>
    </nav>
  )
}
