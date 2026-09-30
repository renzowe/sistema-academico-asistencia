import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertaError } from '../../components/common/FormField'
import { mensajeDeError } from '../../services/api'
import { misCursosService } from '../../services/vinculos.service'
import type { MisCursos, SeccionDelDocente } from '../../types/vinculos.types'
import { nombreDia, ordenarHorarios, rangoHorario } from '../../utils/horario'
import PageHeader from '../../components/ui/PageHeader'
import { LoadingState } from '../../components/ui/States'

/** Secciones asignadas al docente en el periodo vigente. */
export default function DocenteMisCursosPage() {
  const [datos, setDatos] = useState<MisCursos<SeccionDelDocente> | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    misCursosService
      .docente()
      .then(setDatos)
      .catch((e) => setError(mensajeDeError(e, 'No se pudo cargar tus cursos.')))
  }, [])

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader titulo="Mis cursos" descripcion={<>{datos?.periodo ? `Periodo ${datos.periodo.nombre}` : 'Secciones asignadas en el periodo vigente.'}</>} />

      <AlertaError mensaje={error} />

      {!datos && !error && <LoadingState />}
      {datos && !datos.periodo && (
        <p className="card text-ink-muted">La institución aún no tiene un periodo académico vigente.</p>
      )}
      {datos?.periodo && datos.secciones.length === 0 && (
        <p className="card text-ink-muted">No tienes secciones asignadas en este periodo.</p>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        {datos?.secciones.map((s) => (
          <article key={s.seccion.id} className="card space-y-4" aria-label={`${s.curso.nombre} sección ${s.seccion.codigo}`}>
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <h2 className="text-lg text-ink">{s.curso.nombre}</h2>
                <p className="text-xs text-ink-muted font-mono">
                  {s.curso.codigo} · Sección {s.seccion.codigo}
                </p>
              </div>
              <span
                className={`badge border shrink-0 ${
                  s.es_titular
                    ? 'bg-primary-50 text-primary-700 border-primary-200'
                    : 'bg-surface-subtle text-ink-secondary border-line'
                }`}
              >
                {s.es_titular ? 'Titular' : 'Auxiliar'}
              </span>
            </div>
            <p className="text-sm text-ink-secondary">
              {s.total_matriculados} de {s.seccion.capacidad_maxima} estudiantes matriculados
            </p>
            {s.horarios.length === 0 ? (
              <p className="text-sm text-ink-muted">Sin horario registrado.</p>
            ) : (
              <ul className="space-y-1.5">
                {ordenarHorarios(s.horarios).map((h) => (
                  <li key={h.id} className="flex flex-wrap gap-x-2 text-sm">
                    <span className="w-24 text-ink-muted">{nombreDia(h.dia_semana)}</span>
                    <span className="text-ink tabular-nums">{rangoHorario(h)}</span>
                    {h.aula && <span className="text-ink-muted">· {h.aula}</span>}
                  </li>
                ))}
              </ul>
            )}
            <Link
              to={`/docente/secciones/${s.seccion.id}/asistencia`}
              className="btn-primary w-full"
              aria-label={`Tomar asistencia de ${s.curso.nombre} sección ${s.seccion.codigo}`}
            >
              Tomar asistencia
            </Link>
            <Link
              to={`/docente/secciones/${s.seccion.id}/reporte`}
              className="btn-secondary w-full"
              aria-label={`Ver reporte de ${s.curso.nombre} sección ${s.seccion.codigo}`}
            >
              Ver reporte
            </Link>
          </article>
        ))}
      </div>
    </div>
  )
}
