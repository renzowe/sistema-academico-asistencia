import { useId, useState } from 'react'

export interface BarraItem {
  id: string
  etiqueta: string
  detalle?: string
  /** Porcentaje de inasistencia (0–100) */
  valor: number
  enRiesgo: boolean
  /** Líneas extra del tooltip (conteos, estudiantes en riesgo…) */
  tooltip: string[]
}

interface Props {
  titulo: string
  items: BarraItem[]
  umbral: number
}

/**
 * Barras horizontales de % de inasistencia (una sola serie) con la línea de
 * referencia del umbral institucional. Las barras que alcanzan el umbral usan
 * el color de estado crítico y además un texto, para no depender del color.
 * Cada fila es enfocable y muestra un tooltip (hover y teclado); los mismos
 * datos están en la tabla de la página.
 */
export default function BarrasInasistencia({ titulo, items, umbral }: Props) {
  const idBase = useId()
  const [activo, setActivo] = useState<string | null>(null)
  // Escala hasta 100 %; se amplía el eje si ningún valor pasa del 50 % para ganar resolución
  const maximo = Math.max(umbral, ...items.map((i) => i.valor)) > 50 ? 100 : 50
  const posicion = (v: number) => `${(Math.min(v, maximo) / maximo) * 100}%`

  if (items.length === 0) {
    return <p className="text-sm text-ink-muted">Aún no hay datos para comparar.</p>
  }

  return (
    <figure className="space-y-3">
      <figcaption className="text-sm font-semibold text-ink-secondary">{titulo}</figcaption>
      <div className="grid grid-cols-[minmax(7rem,12rem)_1fr] gap-x-3">
        {/* Cabecera del eje: etiqueta del umbral sobre su línea */}
        <div />
        <div className="relative h-5 text-xs text-ink-muted">
          <span className="absolute -translate-x-1/2 whitespace-nowrap" style={{ left: posicion(umbral) }}>
            Umbral {umbral} %
          </span>
        </div>

        {items.map((item) => {
          const idTooltip = `${idBase}-${item.id}`
          const visible = activo === item.id
          return (
            <div key={item.id} className="contents">
              <div className="py-1.5 min-w-0">
                <p className="text-sm text-ink truncate" title={item.etiqueta}>{item.etiqueta}</p>
                {item.detalle && <p className="text-xs text-ink-muted truncate">{item.detalle}</p>}
              </div>
              <div
                role="img"
                tabIndex={0}
                aria-label={`${item.etiqueta}: ${item.valor} % de inasistencia${item.enRiesgo ? ', sobre el umbral' : ''}`}
                aria-describedby={idTooltip}
                onPointerEnter={() => setActivo(item.id)}
                onPointerLeave={() => setActivo(null)}
                onFocus={() => setActivo(item.id)}
                onBlur={() => setActivo(null)}
                className="relative flex items-center py-1.5 outline-none focus-visible:ring-2 focus-visible:ring-primary-400 rounded"
              >
                {/* Línea de referencia del umbral (hairline) */}
                <span
                  aria-hidden="true"
                  className="absolute top-0 bottom-0 w-px"
                  style={{ left: posicion(umbral), background: 'var(--viz-grilla)' }}
                />
                {/* Barra: 16 px de alto, extremo redondeado de 4 px, base recta */}
                <span
                  aria-hidden="true"
                  className={`h-4 rounded-r transition-opacity ${visible ? 'opacity-100' : 'opacity-90'}`}
                  style={{
                    width: posicion(item.valor),
                    minWidth: item.valor > 0 ? 2 : 0,
                    background: item.enRiesgo ? 'var(--viz-critico)' : 'var(--viz-serie)',
                  }}
                />
                <span className="ml-2 text-xs text-ink tabular-nums whitespace-nowrap">
                  {item.valor} %{item.enRiesgo && <span className="ml-1.5 text-ink-secondary">⚠ sobre el umbral</span>}
                </span>
                <span
                  id={idTooltip}
                  role="tooltip"
                  className={`absolute z-10 left-0 bottom-full mb-1 rounded-lg border border-line bg-surface px-3 py-2 text-xs shadow-xl ${
                    visible ? '' : 'sr-only'
                  }`}
                >
                  <strong className="block text-sm text-ink">{item.valor} % de inasistencia</strong>
                  <span className="block text-ink-muted">{item.etiqueta}</span>
                  {item.tooltip.map((linea) => (
                    <span key={linea} className="block text-ink-secondary">{linea}</span>
                  ))}
                </span>
              </div>
            </div>
          )
        })}
      </div>
    </figure>
  )
}
