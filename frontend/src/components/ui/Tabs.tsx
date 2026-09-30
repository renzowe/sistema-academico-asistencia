import { useRef, type KeyboardEvent } from 'react'

export interface Pestana<T extends string | null> {
  valor: T
  etiqueta: string
}

/**
 * Pestañas accesibles (role tablist/tab): flechas izquierda/derecha para
 * moverse entre pestañas con el teclado. El contenido lo pinta quien las usa.
 */
export default function Tabs<T extends string | null>({
  pestanas,
  activa,
  onCambiar,
  etiqueta,
}: {
  pestanas: Pestana<T>[]
  activa: T
  onCambiar: (valor: T) => void
  /** Nombre accesible del grupo de pestañas */
  etiqueta: string
}) {
  const refs = useRef<(HTMLButtonElement | null)[]>([])

  const onKeyDown = (e: KeyboardEvent, i: number) => {
    if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return
    e.preventDefault()
    const siguiente = (i + (e.key === 'ArrowRight' ? 1 : -1) + pestanas.length) % pestanas.length
    refs.current[siguiente]?.focus()
    onCambiar(pestanas[siguiente].valor)
  }

  return (
    <div role="tablist" aria-label={etiqueta} className="flex gap-1 overflow-x-auto border-b border-line">
      {pestanas.map((p, i) => {
        const seleccionada = p.valor === activa
        return (
          <button
            key={p.etiqueta}
            ref={(el) => {
              refs.current[i] = el
            }}
            type="button"
            role="tab"
            aria-selected={seleccionada}
            tabIndex={seleccionada ? 0 : -1}
            onClick={() => onCambiar(p.valor)}
            onKeyDown={(e) => onKeyDown(e, i)}
            className={`-mb-px whitespace-nowrap border-b-2 px-3 py-2.5 text-sm font-medium transition-colors focus-visible:rounded-t-md ${
              seleccionada
                ? 'border-primary-600 text-primary-700'
                : 'border-transparent text-ink-muted hover:border-line-strong hover:text-ink'
            }`}
          >
            {p.etiqueta}
          </button>
        )
      })}
    </div>
  )
}
