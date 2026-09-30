import { Link } from 'react-router-dom'
import type { SeccionIndicadores } from '../../types/reportes.types'
import BarrasInasistencia from '../charts/BarrasInasistencia'

interface Props {
  secciones: SeccionIndicadores[]
  umbral: number
  /** Ruta del reporte detallado (sábana) de una sección */
  rutaReporte: (seccionId: string) => string
}

/** Gráfico comparativo de inasistencia por sección + la misma información en tabla. */
export default function ComparativoSecciones({ secciones, umbral, rutaReporte }: Props) {
  const nombre = (s: SeccionIndicadores) => `${s.curso.codigo} · ${s.seccion_codigo}`
  return (
    <div className="space-y-5">
      <div className="card">
        <BarrasInasistencia
          titulo="Inasistencia por sección (de mayor a menor)"
          umbral={umbral}
          items={secciones.map((s) => ({
            id: s.seccion_id,
            etiqueta: nombre(s),
            detalle: s.curso.nombre,
            valor: s.indicadores.porcentaje_inasistencia,
            // Una sección "alcanza el umbral" si su inasistencia agregada llega a él
            enRiesgo: s.indicadores.total_sesiones > 0 && s.indicadores.porcentaje_inasistencia >= umbral,
            tooltip: [
              `${s.indicadores.presentes} presentes · ${s.indicadores.tardanzas} tardanzas`,
              `${s.indicadores.ausentes} ausencias · ${s.indicadores.justificados} justificadas`,
              `${s.estudiantes_en_riesgo} de ${s.total_estudiantes} estudiantes en riesgo`,
            ],
          }))}
        />
      </div>

      <div className="overflow-hidden rounded-xl border border-line bg-surface shadow-card">
        <div className="overflow-x-auto">
          <table className="tabla">
            <caption className="sr-only">Indicadores por sección</caption>
            <thead>
              <tr>
                <th scope="col" className="px-4 py-3 font-medium">Sección</th>
                <th scope="col" className="px-4 py-3 font-medium text-right">Registros</th>
                <th scope="col" className="px-4 py-3 font-medium text-right">% asistencia</th>
                <th scope="col" className="px-4 py-3 font-medium text-right">% inasistencia</th>
                <th scope="col" className="px-4 py-3 font-medium text-right">En riesgo</th>
                <th scope="col" className="px-4 py-3 font-medium text-right">Detalle</th>
              </tr>
            </thead>
            <tbody>
              {secciones.map((s) => (
                <tr key={s.seccion_id}>
                  <td className="px-4 py-3">
                    <span className="block text-ink">{s.curso.nombre}</span>
                    <span className="block text-xs text-ink-muted">{nombre(s)}</span>
                  </td>
                  <td className="px-4 py-3 text-right tabular-nums text-ink-secondary">{s.indicadores.total_sesiones}</td>
                  <td className="px-4 py-3 text-right tabular-nums text-ink-secondary">{s.indicadores.porcentaje_asistencia}</td>
                  <td className="px-4 py-3 text-right tabular-nums text-ink-secondary">{s.indicadores.porcentaje_inasistencia}</td>
                  <td className="px-4 py-3 text-right tabular-nums text-ink-secondary">
                    {s.estudiantes_en_riesgo} / {s.total_estudiantes}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Link
                      to={rutaReporte(s.seccion_id)}
                      className="text-xs font-medium text-primary-700 hover:text-primary-800"
                      aria-label={`Ver reporte de ${nombre(s)}`}
                    >
                      Ver reporte
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
