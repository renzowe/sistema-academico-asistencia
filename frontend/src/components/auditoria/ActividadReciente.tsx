import { ArrowRight, History } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { auditoriaService } from '../../services/auditoria.service'
import type { EventoAuditoria } from '../../types/auditoria.types'
import { ACCIONES, etiquetaAccion, fechaHoraCorta, type TonoAccion } from '../../utils/auditoria'
import Panel from '../ui/Panel'
import { EmptyState, LoadingState } from '../ui/States'

const PUNTO: Record<TonoAccion, string> = {
  neutro: 'bg-slate-400',
  positivo: 'bg-emerald-500',
  alerta: 'bg-amber-500',
  critico: 'bg-red-500',
}

/** Últimos eventos de la bitácora (resumen para el panel; el detalle está en Auditoría). */
export default function ActividadReciente({ rutaAuditoria, cantidad = 5 }: { rutaAuditoria: string; cantidad?: number }) {
  const [eventos, setEventos] = useState<EventoAuditoria[] | null>(null)
  const [fallo, setFallo] = useState(false)

  useEffect(() => {
    let cancelado = false
    auditoriaService
      .listar({}, 1, cantidad)
      .then((r) => {
        if (!cancelado) setEventos(r.items)
      })
      .catch(() => {
        if (!cancelado) setFallo(true)
      })
    return () => {
      cancelado = true
    }
  }, [cantidad])

  return (
    <Panel
      titulo="Actividad reciente"
      acciones={
        <Link to={rutaAuditoria} className="inline-flex items-center gap-1 font-medium text-primary-700 hover:text-primary-800">
          Ver auditoría
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Link>
      }
      sinRelleno
    >
      {fallo ? (
        <p className="px-5 py-6 text-sm text-ink-muted">No se pudo cargar la actividad reciente.</p>
      ) : eventos === null ? (
        <LoadingState compacto />
      ) : eventos.length === 0 ? (
        <EmptyState compacto icono={History} titulo="Aún no hay eventos registrados." />
      ) : (
        <ul className="divide-y divide-line">
          {eventos.map((e) => (
            <li key={e.id} className="flex items-start gap-3 px-5 py-3 text-sm">
              <span
                className={`mt-1.5 status-dot shrink-0 ${PUNTO[ACCIONES[e.accion]?.tono ?? 'neutro']}`}
                aria-hidden="true"
              />
              <span className="min-w-0 flex-1 text-ink">
                {etiquetaAccion(e.accion)}
                <span className="text-ink-muted">
                  {' · '}
                  {e.institucion ? e.institucion.nombre : 'Plataforma'}
                  {e.usuario && ` · ${e.usuario.nombre}`}
                </span>
              </span>
              <time dateTime={e.created_at} className="shrink-0 text-xs tabular-nums text-ink-muted">
                {fechaHoraCorta(e.created_at)}
              </time>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  )
}
