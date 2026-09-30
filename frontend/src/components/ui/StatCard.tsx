import { ArrowUpRight, type LucideIcon } from 'lucide-react'
import { Link } from 'react-router-dom'

const formatoNumero = new Intl.NumberFormat('es-PE', { notation: 'compact', maximumFractionDigits: 1 })

interface Props {
  etiqueta: string
  /** Número (se abrevia: 1,2 mil) o texto ya formateado (p. ej. "88.1 %"); null mientras carga. */
  valor: number | string | null
  /** Estado: punto de color junto a la etiqueta (siempre acompaña a un texto, nunca lo reemplaza). */
  estado?: 'ok' | 'alerta'
  detalle?: string
  icono?: LucideIcon
  /** Si se indica, la tarjeta enlaza a la pantalla que gestiona ese dato. */
  to?: string
}

/** Indicador (KPI) de los paneles: etiqueta, valor destacado y detalle, en tinta de texto. */
export default function StatCard({ etiqueta, valor, estado, detalle, icono: Icono, to }: Props) {
  // Etiqueta, valor y detalle son hijos directos de la tarjeta (el icono va posicionado aparte)
  const contenido = (
    <>
      {Icono && (
        <span
          className="absolute right-4 top-4 flex h-8 w-8 items-center justify-center rounded-lg bg-surface-subtle text-ink-muted"
          aria-hidden="true"
        >
          <Icono className="h-4 w-4" />
        </span>
      )}
      <p className={`flex items-center gap-2 text-sm font-medium text-ink-muted ${Icono ? 'pr-10' : ''}`}>
        {estado && (
          <span className={`status-dot ${estado === 'ok' ? 'bg-emerald-500' : 'bg-amber-500'}`} aria-hidden="true" />
        )}
        {etiqueta}
      </p>
      <p className="mt-2 text-2xl font-semibold tracking-tight text-ink tabular-nums sm:text-3xl">
        {valor === null ? <span className="text-ink-subtle">—</span> : typeof valor === 'number' ? formatoNumero.format(valor) : valor}
      </p>
      {detalle && <p className="mt-1 text-xs text-ink-muted">{detalle}</p>}
    </>
  )
  if (to) {
    return (
      <Link
        to={to}
        className="card group relative block transition-all hover:border-line-strong hover:shadow-pop focus-visible:border-primary-500"
      >
        {contenido}
        <ArrowUpRight
          className="absolute bottom-4 right-4 h-4 w-4 text-ink-subtle opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100"
          aria-hidden="true"
        />
      </Link>
    )
  }
  return <div className="card relative">{contenido}</div>
}
