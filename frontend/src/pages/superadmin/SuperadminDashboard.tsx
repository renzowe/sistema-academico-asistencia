import { Building2, CalendarCheck, CircleCheck, CirclePause, GraduationCap, ShieldCheck, UserRound, Users } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import ActividadReciente from '../../components/auditoria/ActividadReciente'
import { AlertaError } from '../../components/common/FormField'
import Alert from '../../components/ui/Alert'
import PageHeader from '../../components/ui/PageHeader'
import { TituloGrupo } from '../../components/ui/Panel'
import StatCard from '../../components/ui/StatCard'
import { useAuth } from '../../hooks/useAuth'
import { mensajeDeError } from '../../services/api'
import { institucionesService } from '../../services/instituciones.service'
import type { InstitucionesEstadisticas } from '../../types/institucion.types'

/** Panel del SUPERADMIN: estado de la plataforma (instituciones, usuarios y uso), sin análisis académico. */
export default function SuperadminDashboard() {
  const { user } = useAuth()
  const [stats, setStats] = useState<InstitucionesEstadisticas | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    institucionesService
      .estadisticas()
      .then(setStats)
      .catch((e) => setError(mensajeDeError(e, 'No se pudieron cargar las estadísticas.')))
  }, [])

  const sinAdmin = stats?.activas_sin_administrador ?? 0

  return (
    <div className="space-y-8 animate-fade-in">
      <PageHeader
        titulo="Panel de la plataforma"
        descripcion={`Bienvenido(a), ${user?.nombres}. Resumen global de instituciones.`}
        acciones={
          <Link to="/superadmin/instituciones" className="btn-primary">
            <Building2 className="h-4 w-4" aria-hidden="true" />
            Gestionar instituciones
          </Link>
        }
      />

      <AlertaError mensaje={error} />

      {sinAdmin > 0 && (
        <Alert tono="advertencia" role="status">
          ⚠ {sinAdmin === 1 ? 'Hay 1 institución activa' : `Hay ${sinAdmin} instituciones activas`} sin ningún administrador
          activo: nadie puede gestionarla{sinAdmin === 1 ? '' : 's'}.{' '}
          <Link to="/superadmin/instituciones" className="font-medium underline">Revisar instituciones</Link>
        </Alert>
      )}

      <section aria-label="Instituciones">
        <TituloGrupo>Instituciones</TituloGrupo>
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <StatCard etiqueta="Instituciones registradas" valor={stats?.total ?? null} icono={Building2} />
          <StatCard etiqueta="Activas" valor={stats?.activas ?? null} estado="ok" icono={CircleCheck} />
          <StatCard etiqueta="Suspendidas" valor={stats?.suspendidas ?? null} estado="alerta" icono={CirclePause} />
          <StatCard etiqueta="Usuarios institucionales" valor={stats?.total_usuarios ?? null} icono={Users} />
        </div>
      </section>

      <section aria-label="Usuarios y uso">
        <TituloGrupo>Usuarios y uso</TituloGrupo>
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <StatCard etiqueta="Administradores" valor={stats?.administradores ?? null} icono={ShieldCheck} />
          <StatCard etiqueta="Docentes" valor={stats?.docentes ?? null} icono={UserRound} />
          <StatCard etiqueta="Estudiantes" valor={stats?.estudiantes ?? null} icono={GraduationCap} />
          <StatCard
            etiqueta="Clases (últimos 7 días)"
            valor={stats?.sesiones_ultimos_7_dias ?? null}
            detalle={stats ? `En ${stats.instituciones_con_actividad} de ${stats.activas} instituciones activas` : undefined}
            icono={CalendarCheck}
          />
        </div>
      </section>

      <ActividadReciente rutaAuditoria="/superadmin/auditoria" />
    </div>
  )
}
