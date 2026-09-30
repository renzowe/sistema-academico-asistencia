import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import AvisoExito from '../../components/common/AvisoExito'
import { EstadoAsistenciaBadge, EstadoJustificacionBadge } from '../../components/common/EstadoAsistenciaBadge'
import { AlertaError } from '../../components/common/FormField'
import JustificarModal from '../../components/justificaciones/JustificarModal'
import { mensajeDeError } from '../../services/api'
import { justificacionesService } from '../../services/justificaciones.service'
import type { MiAsistencia, MisAsistencias } from '../../types/justificacion.types'
import { formatearFecha } from '../../utils/fechas'
import PageHeader from '../../components/ui/PageHeader'
import { LoadingState } from '../../components/ui/States'

/** Historial de asistencia del estudiante con acceso a solicitar justificaciones. */
export default function HistorialAsistenciasPage() {
  const [datos, setDatos] = useState<MisAsistencias | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [aviso, setAviso] = useState<string | null>(null)
  const [paraJustificar, setParaJustificar] = useState<MiAsistencia | null>(null)
  const [version, setVersion] = useState(0)

  useEffect(() => {
    let cancelado = false
    justificacionesService
      .misAsistencias()
      .then((r) => {
        if (!cancelado) setDatos(r)
      })
      .catch((e) => {
        if (!cancelado) setError(mensajeDeError(e, 'No se pudo cargar tu historial.'))
      })
    return () => {
      cancelado = true
    }
  }, [version])

  const recargar = useCallback(() => setVersion((v) => v + 1), [])

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        titulo="Mi historial de asistencia"
        descripcion={<>{datos?.periodo ? `Periodo ${datos.periodo.nombre} · clases cerradas` : 'Clases cerradas del periodo vigente.'}</>}
        acciones={
          <Link to="/estudiante/justificaciones" className="btn-secondary">
            Mis justificaciones
          </Link>
        }
      />

      <AvisoExito mensaje={aviso} onCerrar={() => setAviso(null)} />
      <AlertaError mensaje={error} />

      {!datos && !error && <LoadingState />}
      {datos && !datos.periodo && <p className="card text-ink-muted">La institución aún no tiene un periodo académico vigente.</p>}
      {datos?.periodo && datos.items.length === 0 && (
        <p className="card text-ink-muted">Aún no hay clases cerradas en este periodo.</p>
      )}

      {datos && datos.items.length > 0 && (
        <div className="overflow-hidden rounded-xl border border-line bg-surface shadow-card">
          <div className="overflow-x-auto">
            {/* En móvil cada fila se apila como tarjeta (.tabla-apilable); los roles conservan la semántica */}
            <table className="tabla tabla-apilable" role="table">
              <thead role="rowgroup">
                <tr role="row">
                  <th scope="col" role="columnheader">Fecha</th>
                  <th scope="col" role="columnheader">Curso</th>
                  <th scope="col" role="columnheader">Asistencia</th>
                  <th scope="col" role="columnheader">Justificación</th>
                </tr>
              </thead>
              <tbody role="rowgroup">
                {datos.items.map((a) => (
                  <tr key={a.registro_id} role="row">
                    <td role="cell" data-label="Fecha" className="whitespace-nowrap text-ink-secondary">{formatearFecha(a.fecha_clase)}</td>
                    <td role="cell" data-label="Curso">
                      <span>
                        <span className="block font-medium text-ink">{a.curso.nombre}</span>
                        <span className="block text-xs text-ink-muted">
                          {a.curso.codigo} · {a.seccion_codigo}
                        </span>
                      </span>
                    </td>
                    <td role="cell" data-label="Asistencia"><EstadoAsistenciaBadge estado={a.estado} /></td>
                    <td role="cell" data-label="Justificación">
                      {a.justificacion ? (
                        <EstadoJustificacionBadge estado={a.justificacion.estado} />
                      ) : a.puede_justificar ? (
                        <button
                          type="button"
                          onClick={() => setParaJustificar(a)}
                          className="btn-link text-primary-700 hover:bg-primary-50 hover:text-primary-800"
                          aria-label={`Solicitar justificación de ${a.curso.nombre} del ${formatearFecha(a.fecha_clase)}`}
                        >
                          Solicitar justificación
                        </button>
                      ) : a.plazo_hasta ? (
                        <span className="text-xs text-ink-muted">Plazo vencido</span>
                      ) : (
                        <span className="text-xs text-ink-subtle">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {paraJustificar && (
        <JustificarModal
          asistencia={paraJustificar}
          onCerrar={() => setParaJustificar(null)}
          onEnviada={() => {
            setParaJustificar(null)
            setAviso('Solicitud enviada. Te avisaremos del resultado en «Mis justificaciones».')
            recargar()
          }}
        />
      )}
    </div>
  )
}
