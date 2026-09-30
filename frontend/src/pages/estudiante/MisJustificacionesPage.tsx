import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { EstadoAsistenciaBadge, EstadoJustificacionBadge } from '../../components/common/EstadoAsistenciaBadge'
import { AlertaError } from '../../components/common/FormField'
import { mensajeDeError } from '../../services/api'
import { justificacionesService } from '../../services/justificaciones.service'
import type { Justificacion } from '../../types/justificacion.types'
import { formatearFecha } from '../../utils/fechas'
import PageHeader from '../../components/ui/PageHeader'
import { LoadingState } from '../../components/ui/States'

/** Solicitudes de justificación del estudiante y su resolución. */
export default function MisJustificacionesPage() {
  const [items, setItems] = useState<Justificacion[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    justificacionesService
      .misSolicitudes()
      .then(setItems)
      .catch((e) => setError(mensajeDeError(e, 'No se pudo cargar tus justificaciones.')))
  }, [])

  const verComprobante = (id: string) =>
    justificacionesService.abrirDocumento(id).catch((e) => setError(mensajeDeError(e, 'No se pudo abrir el comprobante.')))

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        titulo="Mis justificaciones"
        descripcion="Estado de tus solicitudes."
        acciones={
          <Link to="/estudiante/historial" className="btn-secondary">
            Ver mi historial
          </Link>
        }
      />

      <AlertaError mensaje={error} />
      {!items && !error && <LoadingState />}
      {items && items.length === 0 && (
        <p className="card text-ink-muted">
          Aún no has solicitado justificaciones. Puedes hacerlo desde tu historial de asistencia.
        </p>
      )}

      <ul className="space-y-3">
        {items?.map((j) => (
          <li key={j.id} className="card space-y-2" aria-label={`Justificación de ${j.curso.nombre} del ${formatearFecha(j.fecha_clase)}`}>
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <p className="text-ink">{j.curso.nombre}</p>
                <p className="text-xs text-ink-muted">
                  {j.curso.codigo} · {j.seccion_codigo} · Clase del {formatearFecha(j.fecha_clase)}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <EstadoAsistenciaBadge estado={j.estado_original} />
                <EstadoJustificacionBadge estado={j.estado} />
              </div>
            </div>
            <p className="text-sm text-ink-secondary">{j.motivo}</p>
            {j.tiene_documento && (
              <button type="button" onClick={() => verComprobante(j.id)} className="text-xs text-primary-700 hover:text-primary-800">
                Ver comprobante ({j.documento_nombre})
              </button>
            )}
            {j.estado !== 'PENDIENTE' && (
              <p
                className={`text-sm rounded-lg border px-3 py-2 ${
                  j.estado === 'APROBADA'
                    ? 'border-emerald-200 bg-emerald-400/5 text-emerald-700'
                    : 'border-red-200 bg-red-400/5 text-red-700'
                }`}
              >
                {j.estado === 'APROBADA' ? 'Aprobada' : 'Rechazada'}
                {j.revisado_por_nombre && ` por ${j.revisado_por_nombre}`}
                {j.comentario_resolucion && `: ${j.comentario_resolucion}`}
              </p>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}
