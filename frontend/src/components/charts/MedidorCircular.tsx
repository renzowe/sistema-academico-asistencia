const RADIO = 36
const GROSOR = 8
const CIRCUNFERENCIA = 2 * Math.PI * RADIO

interface Props {
  /** Porcentaje de asistencia (0–100) */
  porcentaje: number
  etiqueta: string
  detalle?: string
  enRiesgo: boolean
  sinDatos?: boolean
}

/**
 * Indicador circular del porcentaje de asistencia sobre una pista neutra; en
 * riesgo el relleno pasa al color crítico y se añade el texto "En riesgo"
 * (el estado nunca depende solo del color).
 */
export default function MedidorCircular({ porcentaje, etiqueta, detalle, enRiesgo, sinDatos = false }: Props) {
  const lleno = sinDatos ? 0 : Math.max(0, Math.min(100, porcentaje))
  return (
    <figure className="card flex flex-col items-center gap-2 text-center" aria-label={`${etiqueta}: ${sinDatos ? 'sin clases cerradas' : `${porcentaje} % de asistencia`}${enRiesgo ? ', en riesgo' : ''}`}>
      <svg viewBox="0 0 96 96" className="w-28 h-28" role="img" aria-hidden="true">
        <circle cx="48" cy="48" r={RADIO} fill="none" stroke="var(--viz-pista)" strokeWidth={GROSOR} />
        {lleno > 0 && (
          <circle
            cx="48"
            cy="48"
            r={RADIO}
            fill="none"
            stroke={enRiesgo ? 'var(--viz-critico)' : 'var(--viz-serie)'}
            strokeWidth={GROSOR}
            strokeLinecap="round"
            strokeDasharray={`${(lleno / 100) * CIRCUNFERENCIA} ${CIRCUNFERENCIA}`}
            transform="rotate(-90 48 48)"
          />
        )}
        <text x="48" y="48" textAnchor="middle" dominantBaseline="central" className="fill-ink text-lg font-semibold tabular-nums">
          {sinDatos ? '—' : `${porcentaje}%`}
        </text>
      </svg>
      <figcaption className="space-y-0.5">
        <span className="block text-sm font-medium text-ink">{etiqueta}</span>
        {detalle && <span className="block text-xs text-ink-muted">{detalle}</span>}
        {enRiesgo && <span className="block text-xs font-medium text-red-700">⚠ En riesgo</span>}
      </figcaption>
    </figure>
  )
}
