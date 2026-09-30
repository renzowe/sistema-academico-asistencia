import { Inbox } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { mensajeDeError } from '../../services/api'
import { justificacionesService } from '../../services/justificaciones.service'
import type { Pagina } from '../../types/common.types'
import type { DecisionJustificacion, EstadoJustificacion, Justificacion } from '../../types/justificacion.types'
import { claseInput } from '../../utils/estilos'
import { formatearFecha } from '../../utils/fechas'
import AvisoExito from '../common/AvisoExito'
import { EstadoAsistenciaBadge, EstadoJustificacionBadge } from '../common/EstadoAsistenciaBadge'
import { AlertaError, Campo } from '../common/FormField'
import Modal from '../common/Modal'
import Paginacion from '../common/Paginacion'
import PageHeader from '../ui/PageHeader'
import { EmptyState, LoadingState } from '../ui/States'
import Tabs from '../ui/Tabs'

const PESTANAS: { estado: EstadoJustificacion | null; etiqueta: string }[] = [
  { estado: 'PENDIENTE', etiqueta: 'Pendientes' },
  { estado: 'APROBADA', etiqueta: 'Aprobadas' },
  { estado: 'RECHAZADA', etiqueta: 'Rechazadas' },
  { estado: null, etiqueta: 'Todas' },
]

/**
 * Bandeja de justificaciones. El backend decide el alcance (docente: sus
 * secciones; admin: la institución) y si se puede resolver (`puede_resolver`).
 */
export default function BandejaJustificaciones({ descripcion }: { descripcion: string }) {
  const [estado, setEstado] = useState<EstadoJustificacion | null>('PENDIENTE')
  const [pagina, setPagina] = useState(1)
  const [version, setVersion] = useState(0)
  const [datos, setDatos] = useState<Pagina<Justificacion> | null>(null)
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [aviso, setAviso] = useState<string | null>(null)
  const [paraResolver, setParaResolver] = useState<{ j: Justificacion; decision: DecisionJustificacion } | null>(null)

  useEffect(() => {
    let cancelado = false
    justificacionesService
      .bandeja(estado, pagina)
      .then((r) => {
        if (cancelado) return
        setDatos(r)
        setError(null)
      })
      .catch((e) => {
        if (!cancelado) setError(mensajeDeError(e, 'No se pudo cargar las justificaciones.'))
      })
      .finally(() => {
        if (!cancelado) setCargando(false)
      })
    return () => {
      cancelado = true
    }
  }, [estado, pagina, version])

  const cambiarPestana = (nuevo: EstadoJustificacion | null) => {
    if (nuevo === estado) return
    setCargando(true)
    setDatos(null)
    setEstado(nuevo)
    setPagina(1)
  }

  const verComprobante = (id: string) =>
    justificacionesService.abrirDocumento(id).catch((e) => setError(mensajeDeError(e, 'No se pudo abrir el comprobante.')))

  const nombre = (j: Justificacion) => `${j.estudiante.nombres} ${j.estudiante.apellidos}`

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader titulo="Justificaciones" descripcion={descripcion} />

      <Tabs
        etiqueta="Estado de la justificación"
        pestanas={PESTANAS.map((p) => ({ valor: p.estado, etiqueta: p.etiqueta }))}
        activa={estado}
        onCambiar={cambiarPestana}
      />

      <AvisoExito mensaje={aviso} onCerrar={() => setAviso(null)} />
      <AlertaError mensaje={error} />

      <div className="overflow-hidden rounded-xl border border-line bg-surface shadow-card" role="tabpanel">
        {cargando && !datos ? (
          <LoadingState />
        ) : datos && datos.items.length === 0 ? (
          <EmptyState icono={Inbox} titulo="No hay justificaciones en esta bandeja." />
        ) : (
          <ul className="divide-y divide-line" aria-label="Solicitudes">
            {datos?.items.map((j) => (
              <li key={j.id} className="px-4 py-4 space-y-2">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-ink">{j.estudiante.apellidos}, {j.estudiante.nombres}</p>
                    <p className="text-xs text-ink-muted">
                      {j.curso.codigo} {j.curso.nombre} · {j.seccion_codigo} · Clase del {formatearFecha(j.fecha_clase)}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <EstadoAsistenciaBadge estado={j.estado_original} />
                    <EstadoJustificacionBadge estado={j.estado} />
                  </div>
                </div>
                <p className="text-sm text-ink-secondary whitespace-pre-line">{j.motivo}</p>
                <div className="flex flex-wrap items-center gap-2">
                  {j.tiene_documento && (
                    <button
                      type="button"
                      onClick={() => verComprobante(j.id)}
                      className="btn-secondary px-3 py-1 text-xs"
                      aria-label={`Ver comprobante de ${nombre(j)}`}
                    >
                      Ver comprobante
                    </button>
                  )}
                  {j.puede_resolver && (
                    <>
                      <button
                        type="button"
                        onClick={() => setParaResolver({ j, decision: 'APROBADA' })}
                        className="px-3 py-1 rounded-lg text-xs font-medium text-emerald-700 border border-emerald-200 hover:bg-emerald-50"
                        aria-label={`Aprobar justificación de ${nombre(j)}`}
                      >
                        Aprobar
                      </button>
                      <button
                        type="button"
                        onClick={() => setParaResolver({ j, decision: 'RECHAZADA' })}
                        className="px-3 py-1 rounded-lg text-xs font-medium text-red-700 border border-red-200 hover:bg-red-50"
                        aria-label={`Rechazar justificación de ${nombre(j)}`}
                      >
                        Rechazar
                      </button>
                    </>
                  )}
                  {j.estado === 'PENDIENTE' && !j.puede_resolver && (
                    <span className="text-xs text-ink-muted">La resuelve la administración de la institución.</span>
                  )}
                </div>
                {j.estado !== 'PENDIENTE' && (
                  <p className="text-xs text-ink-muted">
                    {j.estado === 'APROBADA' ? 'Aprobada' : 'Rechazada'}
                    {j.revisado_por_nombre && ` por ${j.revisado_por_nombre}`}
                    {j.comentario_resolucion && `: ${j.comentario_resolucion}`}
                  </p>
                )}
              </li>
            ))}
          </ul>
        )}
        {datos && (
          <Paginacion
            datos={datos}
            deshabilitado={cargando}
            onCambiar={(p) => {
              setCargando(true)
              setPagina(p)
            }}
          />
        )}
      </div>

      {paraResolver && (
        <ResolverModal
          justificacion={paraResolver.j}
          decision={paraResolver.decision}
          onCerrar={() => setParaResolver(null)}
          onResuelta={(j) => {
            setParaResolver(null)
            setAviso(`Justificación de ${nombre(j)} ${j.estado === 'APROBADA' ? 'aprobada' : 'rechazada'}.`)
            setCargando(true)
            setVersion((v) => v + 1)
          }}
        />
      )}
    </div>
  )
}

function ResolverModal({
  justificacion,
  decision,
  onCerrar,
  onResuelta,
}: {
  justificacion: Justificacion
  decision: DecisionJustificacion
  onCerrar: () => void
  onResuelta: (j: Justificacion) => void
}) {
  const [comentario, setComentario] = useState('')
  const [errorComentario, setErrorComentario] = useState<string | undefined>()
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null)
  const [enviando, setEnviando] = useState(false)
  const aprobar = decision === 'APROBADA'

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (!aprobar && !comentario.trim()) {
      setErrorComentario('Indica el motivo del rechazo; el estudiante podrá leerlo.')
      return
    }
    setErrorComentario(undefined)
    setErrorGeneral(null)
    setEnviando(true)
    try {
      onResuelta(await justificacionesService.resolver(justificacion.id, decision, comentario.trim() || undefined))
    } catch (err) {
      setErrorGeneral(mensajeDeError(err, 'No se pudo resolver la justificación.'))
      setEnviando(false)
    }
  }

  return (
    <Modal abierto titulo={aprobar ? 'Aprobar justificación' : 'Rechazar justificación'} onCerrar={onCerrar}>
      <form onSubmit={onSubmit} noValidate className="space-y-5" aria-label="Resolver justificación">
        <p className="text-sm text-ink-secondary">
          {justificacion.estudiante.nombres} {justificacion.estudiante.apellidos} · {justificacion.curso.nombre} ·{' '}
          {formatearFecha(justificacion.fecha_clase)}
          {aprobar && (
            <span className="block text-xs text-ink-muted mt-1">
              La asistencia pasará de «{justificacion.estado_original === 'TARDANZA' ? 'Tardanza' : 'Ausente'}» a «Justificado».
            </span>
          )}
        </p>
        <AlertaError mensaje={errorGeneral} />
        <Campo
          id="resolver-comentario"
          etiqueta={aprobar ? 'Comentario (opcional)' : 'Motivo del rechazo'}
          error={errorComentario}
        >
          <textarea
            id="resolver-comentario"
            rows={3}
            maxLength={1000}
            value={comentario}
            onChange={(e) => setComentario(e.target.value)}
            className={claseInput(Boolean(errorComentario))}
          />
        </Campo>
        <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-3">
          <button type="button" onClick={onCerrar} className="btn-secondary">Cancelar</button>
          <button type="submit" disabled={enviando} className="btn-primary">
            {enviando ? 'Guardando…' : aprobar ? 'Sí, aprobar' : 'Sí, rechazar'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
