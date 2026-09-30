import { BarChart3, BookOpen, CalendarCheck, FileCheck2, GraduationCap, Layers, Percent, TriangleAlert, UserRound, UserPlus } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertaError } from '../../components/common/FormField'
import Alert from '../../components/ui/Alert'
import PageHeader from '../../components/ui/PageHeader'
import { TituloGrupo } from '../../components/ui/Panel'
import StatCard from '../../components/ui/StatCard'
import RankingInasistencia from '../../components/reportes/RankingInasistencia'
import { useAuth } from '../../hooks/useAuth'
import { mensajeDeError } from '../../services/api'
import { miInstitucionService, reportesService } from '../../services/reportes.service'
import type { ResumenInstitucional } from '../../types/institucion.types'
import type { KPIsInstitucion } from '../../types/reportes.types'
import { formatearFecha } from '../../utils/fechas'

/**
 * Panel del ADMIN_INSTITUCION: conteos de la institución (GET /institucion/resumen)
 * y el resumen de asistencia de los KPIs de Reportes. Cada bloque enlaza a la
 * pantalla que lo gestiona en detalle.
 */
export default function AdminDashboard() {
  const { user } = useAuth()
  const [resumen, setResumen] = useState<ResumenInstitucional | null>(null)
  const [kpis, setKpis] = useState<KPIsInstitucion | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelado = false
    const fallar = (e: unknown) => {
      if (!cancelado) setError(mensajeDeError(e, 'No se pudo cargar el panel.'))
    }
    miInstitucionService
      .resumen()
      .then((r) => {
        if (!cancelado) setResumen(r)
      })
      .catch(fallar)
    reportesService
      .kpis()
      .then((k) => {
        if (!cancelado) setKpis(k)
      })
      .catch(fallar)
    return () => {
      cancelado = true
    }
  }, [])

  const periodo = resumen?.periodo
  const pendientes = resumen?.justificaciones_pendientes ?? 0
  const ind = kpis?.indicadores

  return (
    <div className="space-y-8 animate-fade-in">
      <PageHeader
        titulo="Panel institucional"
        descripcion={
          <>
            {user?.institucion?.nombre ?? `Bienvenido(a), ${user?.nombres}`}
            {periodo && ` · Periodo ${periodo.nombre} (${formatearFecha(periodo.fecha_inicio)} – ${formatearFecha(periodo.fecha_fin)})`}
          </>
        }
        acciones={
          <>
            <Link to="/admin/usuarios" className="btn-secondary">
              <UserPlus className="h-4 w-4" aria-hidden="true" />
              Usuarios
            </Link>
            <Link to="/admin/reportes" className="btn-primary">
              <BarChart3 className="h-4 w-4" aria-hidden="true" />
              Ver reportes
            </Link>
          </>
        }
      />

      <AlertaError mensaje={error} />

      {resumen && !periodo && (
        <Alert tono="advertencia" role="status">
          No hay un periodo académico vigente: las secciones, matrículas y la asistencia se muestran por periodo.{' '}
          <Link to="/admin/periodos" className="font-medium underline">Configurar periodos</Link>
        </Alert>
      )}

      <section aria-label="Comunidad y estructura académica">
        <TituloGrupo>Comunidad y estructura académica</TituloGrupo>
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-3">
          <StatCard etiqueta="Estudiantes activos" valor={resumen?.estudiantes_activos ?? null} to="/admin/usuarios" icono={GraduationCap} />
          <StatCard etiqueta="Docentes activos" valor={resumen?.docentes_activos ?? null} to="/admin/usuarios" icono={UserRound} />
          <StatCard
            etiqueta="Cursos"
            valor={resumen?.cursos ?? null}
            detalle={resumen ? `${resumen.carreras_activas} carreras activas` : undefined}
            to="/admin/carreras"
            icono={BookOpen}
          />
          <StatCard etiqueta="Secciones del periodo" valor={resumen?.secciones ?? null} to="/admin/secciones" icono={Layers} />
          <StatCard etiqueta="Matrículas del periodo" valor={resumen?.matriculas ?? null} to="/admin/secciones" icono={UserPlus} />
          <StatCard
            etiqueta="Justificaciones pendientes"
            valor={resumen?.justificaciones_pendientes ?? null}
            estado={resumen ? (pendientes > 0 ? 'alerta' : 'ok') : undefined}
            detalle={resumen ? (pendientes > 0 ? 'Por revisar' : 'Nada por revisar') : undefined}
            to="/admin/justificaciones"
            icono={FileCheck2}
          />
        </div>
      </section>

      {kpis?.periodo && ind && (
        <>
          <section aria-label="Asistencia del periodo">
            <TituloGrupo>Asistencia del periodo</TituloGrupo>
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              <StatCard
                etiqueta="Asistencia global"
                valor={ind.total_sesiones > 0 ? `${ind.porcentaje_asistencia} %` : '—'}
                icono={Percent}
              />
              <StatCard
                etiqueta="Inasistencia global"
                valor={ind.total_sesiones > 0 ? `${ind.porcentaje_inasistencia} %` : '—'}
                detalle={`Umbral ${kpis.politica.umbral_inasistencia} %`}
                icono={Percent}
              />
              <StatCard etiqueta="Clases cerradas" valor={kpis.sesiones_cerradas} icono={CalendarCheck} />
              <StatCard
                etiqueta="Matrículas en riesgo"
                valor={kpis.matriculas_en_riesgo}
                estado={kpis.matriculas_en_riesgo > 0 ? 'alerta' : 'ok'}
                detalle="Alcanzaron el umbral de inasistencia"
                icono={TriangleAlert}
              />
            </div>
          </section>

          <RankingInasistencia
            titulo="Secciones con mayor inasistencia"
            secciones={kpis.secciones}
            umbral={kpis.politica.umbral_inasistencia}
            rutaReporte={(id) => `/admin/secciones/${id}/reporte`}
          />
        </>
      )}
    </div>
  )
}
