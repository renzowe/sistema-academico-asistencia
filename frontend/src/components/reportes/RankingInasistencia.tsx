import { BarChart3 } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { SeccionIndicadores } from '../../types/reportes.types'
import Panel from '../ui/Panel'
import { EmptyState } from '../ui/States'

interface Props {
  titulo: string
  secciones: SeccionIndicadores[]
  umbral: number
  rutaReporte: (seccionId: string) => string
  /** Cuántas secciones mostrar (las de mayor inasistencia). */
  limite?: number
}

/**
 * Resumen compacto para los paneles: secciones ordenadas por inasistencia, con
 * enlace a su reporte. El análisis completo sigue en la pantalla de Reportes.
 */
export default function RankingInasistencia({ titulo, secciones, umbral, rutaReporte, limite = 5 }: Props) {
  const conClases = secciones
    .filter((s) => s.indicadores.total_sesiones > 0)
    .sort((a, b) => b.indicadores.porcentaje_inasistencia - a.indicadores.porcentaje_inasistencia)
    .slice(0, limite)

  return (
    <Panel titulo={titulo} acciones={<span className="text-ink-muted">Umbral de inasistencia {umbral} %</span>} sinRelleno>
      {conClases.length === 0 ? (
        <EmptyState compacto icono={BarChart3} titulo="Aún no hay clases cerradas en este periodo." />
      ) : (
        <ol className="divide-y divide-line">
          {conClases.map((s) => {
            const pct = s.indicadores.porcentaje_inasistencia
            const sobreUmbral = pct >= umbral
            const nombre = `${s.curso.codigo} · ${s.seccion_codigo}`
            return (
              <li key={s.seccion_id} className="space-y-2 px-5 py-3.5">
                <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 text-sm">
                  <Link
                    to={rutaReporte(s.seccion_id)}
                    className="min-w-0 font-medium text-ink hover:text-primary-700"
                    aria-label={`Ver reporte de ${nombre}`}
                  >
                    {nombre} <span className="font-normal text-ink-muted">{s.curso.nombre}</span>
                  </Link>
                  <span className="flex items-center gap-2 tabular-nums text-ink-secondary">
                    {pct} % de inasistencia
                    {sobreUmbral && (
                      <span className="text-xs font-medium text-red-700">⚠ sobre el umbral</span>
                    )}
                  </span>
                </div>
                <div className="h-1.5 overflow-hidden rounded-full" style={{ background: 'var(--viz-pista)' }} aria-hidden="true">
                  <div
                    className="h-full rounded-full"
                    style={{ width: `${Math.min(pct, 100)}%`, background: sobreUmbral ? 'var(--viz-critico)' : 'var(--viz-serie)' }}
                  />
                </div>
                <p className="text-xs text-ink-muted">
                  {s.estudiantes_en_riesgo} de {s.total_estudiantes} estudiantes en riesgo · {s.indicadores.total_sesiones} registros de asistencia
                </p>
              </li>
            )
          })}
        </ol>
      )}
    </Panel>
  )
}
