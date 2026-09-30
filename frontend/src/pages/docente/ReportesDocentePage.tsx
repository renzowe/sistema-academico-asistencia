import { useEffect, useState } from 'react'
import { AlertaError } from '../../components/common/FormField'
import ComparativoSecciones from '../../components/reportes/ComparativoSecciones'
import { mensajeDeError } from '../../services/api'
import { reportesService } from '../../services/reportes.service'
import type { ReporteDocente } from '../../types/reportes.types'
import PageHeader from '../../components/ui/PageHeader'
import { LoadingState } from '../../components/ui/States'

/** Comparativo de asistencia de las secciones del docente en el periodo vigente. */
export default function ReportesDocentePage() {
  const [datos, setDatos] = useState<ReporteDocente | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    reportesService
      .docente()
      .then(setDatos)
      .catch((e) => setError(mensajeDeError(e, 'No se pudo cargar tus reportes.')))
  }, [])

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader titulo="Reportes de mis secciones" descripcion={<>{datos?.periodo ? `Periodo ${datos.periodo.nombre} · umbral de inasistencia ${datos.politica.umbral_inasistencia} %` : 'Periodo vigente.'}</>} />
      <AlertaError mensaje={error} />
      {!datos && !error && <LoadingState />}
      {datos && !datos.periodo && <p className="card text-ink-muted">No hay un periodo académico vigente.</p>}
      {datos?.periodo && datos.secciones.length === 0 && (
        <p className="card text-ink-muted">No tienes secciones asignadas en este periodo.</p>
      )}
      {datos?.periodo && datos.secciones.length > 0 && (
        <ComparativoSecciones
          secciones={datos.secciones}
          umbral={datos.politica.umbral_inasistencia}
          rutaReporte={(id) => `/docente/secciones/${id}/reporte`}
        />
      )}
    </div>
  )
}
