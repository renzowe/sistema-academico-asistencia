import { useEffect, useMemo, useState } from 'react'
import { AlertaError } from '../../components/common/FormField'
import { mensajeDeError } from '../../services/api'
import { misCursosService } from '../../services/vinculos.service'
import type { Horario, MisCursos, SeccionDelEstudiante } from '../../types/vinculos.types'
import { DIAS_SEMANA, rangoHorario } from '../../utils/horario'
import PageHeader from '../../components/ui/PageHeader'
import { LoadingState } from '../../components/ui/States'

interface Bloque {
  horario: Horario
  seccion: SeccionDelEstudiante
}

/** Horario semanal y asignaturas del estudiante en el periodo vigente. */
export default function EstudianteMisCursosPage() {
  const [datos, setDatos] = useState<MisCursos<SeccionDelEstudiante> | null>(null)
  const [error, setError] = useState<string | null>(null)
  // Curso resaltado en el horario (al elegirlo en la lista o en un bloque)
  const [resaltado, setResaltado] = useState<string | null>(null)

  useEffect(() => {
    misCursosService
      .estudiante()
      .then(setDatos)
      .catch((e) => setError(mensajeDeError(e, 'No se pudo cargar tus cursos.')))
  }, [])

  // Bloques agrupados por día; solo se muestran lunes–sábado y el domingo si tiene clases
  const porDia = useMemo(() => {
    const dias = new Map<number, Bloque[]>()
    for (const seccion of datos?.secciones ?? []) {
      for (const horario of seccion.horarios) {
        dias.set(horario.dia_semana, [...(dias.get(horario.dia_semana) ?? []), { horario, seccion }])
      }
    }
    for (const bloques of dias.values()) {
      bloques.sort((a, b) => a.horario.hora_inicio.localeCompare(b.horario.hora_inicio))
    }
    return dias
  }, [datos])
  const diasVisibles = DIAS_SEMANA.map((nombre, i) => ({ nombre, dia: i + 1 })).filter(
    ({ dia }) => dia <= 6 || porDia.has(dia),
  )

  const alternar = (seccionId: string) => setResaltado((actual) => (actual === seccionId ? null : seccionId))

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader titulo="Mis cursos" descripcion={<>{datos?.periodo ? `Periodo ${datos.periodo.nombre}` : 'Tu horario del periodo vigente.'}</>} />

      <AlertaError mensaje={error} />
      {!datos && !error && <LoadingState />}
      {datos && !datos.periodo && (
        <p className="card text-ink-muted">La institución aún no tiene un periodo académico vigente.</p>
      )}
      {datos?.periodo && datos.secciones.length === 0 && (
        <p className="card text-ink-muted">No estás matriculado en ninguna sección de este periodo.</p>
      )}

      {datos && datos.secciones.length > 0 && (
        <>
          <section aria-label="Horario semanal" className="overflow-hidden rounded-xl border border-line bg-surface shadow-card">
            <h2 className="px-4 pt-4 text-sm font-semibold text-ink-secondary">Horario semanal</h2>
            <p className="px-4 text-xs text-ink-muted">Selecciona un curso para resaltar sus clases.</p>
            <div className="overflow-x-auto p-4">
              <div className="grid gap-2 min-w-[720px]" style={{ gridTemplateColumns: `repeat(${diasVisibles.length}, minmax(0, 1fr))` }}>
                {diasVisibles.map(({ nombre, dia }) => (
                  <div key={dia} className="space-y-2">
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-ink-muted text-center">{nombre}</h3>
                    {(porDia.get(dia) ?? []).map(({ horario, seccion }) => {
                      const activo = resaltado === seccion.seccion.id
                      const atenuado = resaltado !== null && !activo
                      return (
                        <button
                          key={horario.id}
                          type="button"
                          onClick={() => alternar(seccion.seccion.id)}
                          aria-pressed={activo}
                          className={`w-full text-left rounded-xl border px-2.5 py-2 transition ${
                            activo
                              ? 'border-primary-600 bg-primary-600/25'
                              : 'border-line bg-surface-muted hover:border-primary-300'
                          } ${atenuado ? 'opacity-40' : ''}`}
                        >
                          <span className="block text-xs text-ink-muted tabular-nums">{rangoHorario(horario)}</span>
                          <span className="block text-sm text-ink leading-tight">{seccion.curso.nombre}</span>
                          <span className="block text-xs text-ink-muted">
                            {seccion.seccion.codigo}
                            {horario.aula && ` · ${horario.aula}`}
                          </span>
                        </button>
                      )
                    })}
                  </div>
                ))}
              </div>
            </div>
          </section>

          <section aria-label="Mis asignaturas" className="space-y-3">
            <h2 className="text-sm font-semibold text-ink-secondary">Asignaturas</h2>
            <ul className="grid gap-3 md:grid-cols-2">
              {datos.secciones.map((s) => {
                const titular = s.docentes.find((d) => d.es_titular)
                const activo = resaltado === s.seccion.id
                return (
                  <li key={s.seccion.id}>
                    <button
                      type="button"
                      onClick={() => alternar(s.seccion.id)}
                      aria-pressed={activo}
                      className={`card w-full text-left space-y-1 transition ${activo ? 'border-primary-600' : 'hover:border-primary-300'}`}
                    >
                      <span className="block text-ink">{s.curso.nombre}</span>
                      <span className="block text-xs text-ink-muted font-mono">
                        {s.curso.codigo} · Sección {s.seccion.codigo}
                      </span>
                      <span className="block text-sm text-ink-muted">
                        {titular
                          ? `Docente: ${titular.nombres} ${titular.apellidos}`
                          : s.docentes.length > 0
                            ? `Docente: ${s.docentes[0].nombres} ${s.docentes[0].apellidos}`
                            : 'Docente por asignar'}
                      </span>
                      {s.horarios.length === 0 && <span className="block text-xs text-ink-muted">Sin horario registrado.</span>}
                    </button>
                  </li>
                )
              })}
            </ul>
          </section>
        </>
      )}
    </div>
  )
}
