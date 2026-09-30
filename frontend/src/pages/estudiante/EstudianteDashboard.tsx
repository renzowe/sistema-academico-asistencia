import { BookOpen, CalendarX2, ScanLine } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import MedidorCircular from '../../components/charts/MedidorCircular'
import { AlertaError } from '../../components/common/FormField'
import Alert from '../../components/ui/Alert'
import PageHeader from '../../components/ui/PageHeader'
import { EmptyState, LoadingState } from '../../components/ui/States'
import { useAuth } from '../../hooks/useAuth'
import { mensajeDeError } from '../../services/api'
import { reportesService } from '../../services/reportes.service'
import type { ResumenEstudiante } from '../../types/reportes.types'

/** Panel del estudiante: porcentaje de asistencia por asignatura (indicadores circulares). */
export default function EstudianteDashboard() {
  const { user } = useAuth()
  const [datos, setDatos] = useState<ResumenEstudiante | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!user) return
    reportesService
      .resumenEstudiante(user.id)
      .then(setDatos)
      .catch((e) => setError(mensajeDeError(e, 'No se pudo cargar tu asistencia.')))
  }, [user])

  const enRiesgo = datos?.cursos.filter((c) => c.indicadores.en_riesgo) ?? []

  return (
    <div className="space-y-8 animate-fade-in">
      <PageHeader
        titulo="Mi asistencia"
        descripcion={
          datos?.periodo
            ? `Periodo ${datos.periodo.nombre} · límite de inasistencia ${datos.politica.umbral_inasistencia} %`
            : `Bienvenido(a), ${user?.nombres}.`
        }
        acciones={
          <Link to="/estudiante/escanear" className="btn-primary">
            <ScanLine className="h-4 w-4" aria-hidden="true" />
            Marcar asistencia
          </Link>
        }
      />

      <AlertaError mensaje={error} />
      {!datos && !error && <LoadingState />}
      {datos && !datos.periodo && (
        <div className="card p-0">
          <EmptyState icono={CalendarX2} titulo="La institución aún no tiene un periodo vigente." />
        </div>
      )}
      {datos?.periodo && datos.cursos.length === 0 && (
        <div className="card p-0">
          <EmptyState icono={BookOpen} titulo="No estás matriculado en ninguna asignatura de este periodo." />
        </div>
      )}

      {enRiesgo.length > 0 && (
        <Alert tono="peligro" role="status">
          ⚠ Alcanzaste el límite de inasistencia en {enRiesgo.map((c) => c.curso.nombre).join(', ')}. Si tienes
          inasistencias justificables, preséntalas desde{' '}
          <Link to="/estudiante/historial" className="font-medium underline">tu historial</Link>.
        </Alert>
      )}

      {datos && datos.cursos.length > 0 && (
        <section aria-label="Asistencia por asignatura" className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-4">
          {datos.cursos.map((c) => (
            <MedidorCircular
              key={c.seccion_id}
              porcentaje={c.indicadores.porcentaje_asistencia}
              etiqueta={c.curso.nombre}
              detalle={
                c.indicadores.total_sesiones
                  ? `${c.indicadores.faltas_computables} falta(s) · ${c.indicadores.porcentaje_inasistencia} % de inasistencia`
                  : 'Sin clases cerradas aún'
              }
              enRiesgo={c.indicadores.en_riesgo}
              sinDatos={c.indicadores.total_sesiones === 0}
            />
          ))}
        </section>
      )}
    </div>
  )
}
