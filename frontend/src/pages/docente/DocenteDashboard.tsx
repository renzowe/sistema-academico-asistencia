import { BookOpen, CalendarX2, ClipboardCheck, Clock, FileCheck2, Layers, TriangleAlert, Users } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertaError } from '../../components/common/FormField'
import PageHeader from '../../components/ui/PageHeader'
import Panel, { TituloGrupo } from '../../components/ui/Panel'
import StatCard from '../../components/ui/StatCard'
import { EmptyState, LoadingState } from '../../components/ui/States'
import StatusBadge, { type TonoEstado } from '../../components/ui/StatusBadge'
import RankingInasistencia from '../../components/reportes/RankingInasistencia'
import { useAuth } from '../../hooks/useAuth'
import { mensajeDeError } from '../../services/api'
import { justificacionesService } from '../../services/justificaciones.service'
import { reportesService } from '../../services/reportes.service'
import { misCursosService } from '../../services/vinculos.service'
import type { ReporteDocente } from '../../types/reportes.types'
import type { Horario, MisCursos, SeccionDelDocente } from '../../types/vinculos.types'
import { formatearHora, nombreDia, rangoHorario } from '../../utils/horario'

interface ClaseDelDia {
  seccion: SeccionDelDocente
  horario: Horario
}

/** 1 = lunes … 7 = domingo (como Horario.dia_semana) */
function diaIsoDeHoy(ahora: Date): number {
  return ((ahora.getDay() + 6) % 7) + 1
}

function horaActual(ahora: Date): string {
  return `${String(ahora.getHours()).padStart(2, '0')}:${String(ahora.getMinutes()).padStart(2, '0')}`
}

function momento(h: Horario, ahora: string): { texto: string; tono: TonoEstado } {
  if (ahora >= formatearHora(h.hora_fin)) return { texto: 'Terminó', tono: 'neutro' }
  if (ahora >= formatearHora(h.hora_inicio)) return { texto: 'En curso', tono: 'exito' }
  return { texto: 'Próxima', tono: 'info' }
}

/**
 * Panel operativo del docente: clases de hoy (con acceso a tomar asistencia),
 * sus secciones, justificaciones pendientes y un resumen de asistencia. QR,
 * registro de asistencia y justificaciones siguen en sus propias pantallas.
 */
export default function DocenteDashboard() {
  const { user } = useAuth()
  const [cursos, setCursos] = useState<MisCursos<SeccionDelDocente> | null>(null)
  const [reporte, setReporte] = useState<ReporteDocente | null>(null)
  const [pendientes, setPendientes] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [ahora] = useState(() => new Date())

  useEffect(() => {
    let cancelado = false
    const fallar = (e: unknown) => {
      if (!cancelado) setError(mensajeDeError(e, 'No se pudo cargar tu panel.'))
    }
    misCursosService
      .docente()
      .then((r) => {
        if (!cancelado) setCursos(r)
      })
      .catch(fallar)
    reportesService
      .docente()
      .then((r) => {
        if (!cancelado) setReporte(r)
      })
      .catch(fallar)
    // Solo interesa el total: una página de un elemento
    justificacionesService
      .bandeja('PENDIENTE', 1, 1)
      .then((r) => {
        if (!cancelado) setPendientes(r.total)
      })
      .catch(fallar)
    return () => {
      cancelado = true
    }
  }, [])

  const hoy = diaIsoDeHoy(ahora)
  const clasesDeHoy: ClaseDelDia[] = (cursos?.secciones ?? [])
    .flatMap((s) => s.horarios.filter((h) => h.dia_semana === hoy).map((horario) => ({ seccion: s, horario })))
    .sort((a, b) => a.horario.hora_inicio.localeCompare(b.horario.hora_inicio))
  const hora = horaActual(ahora)
  const estudiantes = cursos?.secciones.reduce((total, s) => total + s.total_matriculados, 0) ?? null
  const enRiesgo = reporte?.secciones.reduce((total, s) => total + s.estudiantes_en_riesgo, 0) ?? null

  return (
    <div className="space-y-8 animate-fade-in">
      <PageHeader
        titulo="Mis clases"
        descripcion={<>Bienvenido(a), {user?.nombres}.{cursos?.periodo && ` Periodo ${cursos.periodo.nombre}.`}</>}
        acciones={
          <Link to="/docente/mis-cursos" className="btn-primary">
            <BookOpen className="h-4 w-4" aria-hidden="true" />
            Ver mis cursos
          </Link>
        }
      />

      <AlertaError mensaje={error} />

      <Panel titulo={`Clases de hoy · ${nombreDia(hoy)}`} sinRelleno>
        {cursos === null ? (
          <LoadingState compacto />
        ) : !cursos.periodo ? (
          <EmptyState compacto icono={CalendarX2} titulo="La institución aún no tiene un periodo vigente." />
        ) : clasesDeHoy.length === 0 ? (
          <EmptyState compacto icono={CalendarX2} titulo="No tienes clases programadas para hoy." />
        ) : (
          <ul className="divide-y divide-line">
            {clasesDeHoy.map(({ seccion: s, horario: h }) => {
              const estado = momento(h, hora)
              return (
                <li key={h.id} className="flex flex-wrap items-center gap-x-4 gap-y-3 px-5 py-4">
                  <span className="hidden h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary-50 text-primary-600 sm:flex" aria-hidden="true">
                    <Clock className="h-5 w-5" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="font-medium text-ink">
                      <span className="tabular-nums">{rangoHorario(h)}</span> · {s.curso.nombre}
                    </p>
                    <p className="mt-0.5 text-xs text-ink-muted">
                      {s.curso.codigo} · Sección {s.seccion.codigo}
                      {h.aula && ` · Aula ${h.aula}`} · {s.total_matriculados} matriculados
                    </p>
                  </div>
                  <StatusBadge tono={estado.tono} punto>{estado.texto}</StatusBadge>
                  <Link
                    to={`/docente/secciones/${s.seccion.id}/asistencia`}
                    className={`${estado.tono === 'exito' ? 'btn-primary' : 'btn-secondary'} px-3 py-1.5 text-xs`}
                    aria-label={`Tomar asistencia de ${s.curso.nombre} sección ${s.seccion.codigo}`}
                  >
                    <ClipboardCheck className="h-3.5 w-3.5" aria-hidden="true" />
                    Tomar asistencia
                  </Link>
                </li>
              )
            })}
          </ul>
        )}
      </Panel>

      <section aria-label="Resumen">
        <TituloGrupo>Resumen</TituloGrupo>
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <StatCard etiqueta="Secciones asignadas" valor={cursos ? cursos.secciones.length : null} to="/docente/mis-cursos" icono={Layers} />
          <StatCard etiqueta="Estudiantes matriculados" valor={estudiantes} icono={Users} />
          <StatCard
            etiqueta="Estudiantes en riesgo"
            valor={enRiesgo}
            estado={enRiesgo === null ? undefined : enRiesgo > 0 ? 'alerta' : 'ok'}
            detalle={reporte ? `Umbral de inasistencia ${reporte.politica.umbral_inasistencia} %` : undefined}
            to="/docente/reportes"
            icono={TriangleAlert}
          />
          <StatCard
            etiqueta="Justificaciones pendientes"
            valor={pendientes}
            estado={pendientes === null ? undefined : pendientes > 0 ? 'alerta' : 'ok'}
            to="/docente/justificaciones"
            icono={FileCheck2}
          />
        </div>
      </section>

      {reporte?.periodo && reporte.secciones.length > 0 && (
        <RankingInasistencia
          titulo="Asistencia de mis secciones"
          secciones={reporte.secciones}
          umbral={reporte.politica.umbral_inasistencia}
          rutaReporte={(id) => `/docente/secciones/${id}/reporte`}
          limite={reporte.secciones.length}
        />
      )}
    </div>
  )
}
