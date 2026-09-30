import { BarChart3, CalendarCheck, Percent, TriangleAlert } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertaError } from '../../components/common/FormField'
import ComparativoSecciones from '../../components/reportes/ComparativoSecciones'
import { mensajeDeError } from '../../services/api'
import { reportesService } from '../../services/reportes.service'
import type { KPIsInstitucion } from '../../types/reportes.types'
import PageHeader from '../../components/ui/PageHeader'
import StatCard from '../../components/ui/StatCard'
import { EmptyState, LoadingState } from '../../components/ui/States'

/** Métricas de asistencia de la institución en el periodo vigente. */
export default function ReportesInstitucionPage() {
  const [datos, setDatos] = useState<KPIsInstitucion | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    reportesService
      .kpis()
      .then(setDatos)
      .catch((e) => setError(mensajeDeError(e, 'No se pudo cargar los reportes.')))
  }, [])

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        titulo="Reportes de asistencia"
        descripcion={
          <>
            {datos?.periodo
              ? `Periodo ${datos.periodo.nombre} · umbral de inasistencia ${datos.politica.umbral_inasistencia} %`
              : 'Periodo vigente de la institución.'}{' '}
            <Link to="/admin/configuracion" className="font-medium text-primary-700 hover:text-primary-800">Cambiar políticas</Link>
          </>
        }
      />

      <AlertaError mensaje={error} />
      {!datos && !error && <LoadingState />}
      {datos && !datos.periodo && (
        <div className="card p-0">
          <EmptyState icono={BarChart3} titulo="No hay un periodo académico vigente." />
        </div>
      )}

      {datos?.periodo && (
        <>
          <section aria-label="Indicadores de la institución" className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <StatCard etiqueta="Sesiones cerradas" valor={String(datos.sesiones_cerradas)} icono={CalendarCheck} />
            <StatCard etiqueta="Asistencia global" valor={`${datos.indicadores.porcentaje_asistencia} %`} icono={Percent} />
            <StatCard etiqueta="Inasistencia global" valor={`${datos.indicadores.porcentaje_inasistencia} %`} icono={Percent} />
            <StatCard
              etiqueta="Matrículas en riesgo"
              valor={String(datos.matriculas_en_riesgo)}
              estado={datos.matriculas_en_riesgo > 0 ? 'alerta' : 'ok'}
              icono={TriangleAlert}
            />
          </section>
          {datos.secciones.length === 0 ? (
            <div className="card p-0">
              <EmptyState icono={BarChart3} titulo="No hay secciones en este periodo." />
            </div>
          ) : (
            <ComparativoSecciones
              secciones={datos.secciones}
              umbral={datos.politica.umbral_inasistencia}
              rutaReporte={(id) => `/admin/secciones/${id}/reporte`}
            />
          )}
        </>
      )}
    </div>
  )
}
