import { useEffect, useId, useState, type FormEvent } from 'react'
import { mensajeDeError } from '../../services/api'
import { auditoriaService } from '../../services/auditoria.service'
import { institucionesService } from '../../services/instituciones.service'
import type { AccionAuditoria, EventoAuditoria, FiltrosAuditoria } from '../../types/auditoria.types'
import type { Pagina } from '../../types/common.types'
import {
  ACCIONES,
  ACCIONES_SOLO_PLATAFORMA,
  diaLocal,
  etiquetaAccion,
  etiquetaDia,
  horaLocal,
  type TonoAccion,
} from '../../utils/auditoria'
import { claseInput } from '../../utils/estilos'
import { ETIQUETA_ROL } from '../../utils/roles'
import { AlertaError } from '../common/FormField'
import Paginacion from '../common/Paginacion'
import DiferenciasJson from './DiferenciasJson'
import PageHeader from '../ui/PageHeader'

const TONO: Record<TonoAccion, string> = {
  neutro: 'bg-slate-100 text-ink border-slate-200',
  positivo: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  alerta: 'bg-amber-50 text-amber-700 border-amber-200',
  critico: 'bg-red-50 text-red-700 border-red-200',
}

const PUNTO: Record<TonoAccion, string> = {
  neutro: 'bg-slate-400',
  positivo: 'bg-emerald-500',
  alerta: 'bg-amber-500',
  critico: 'bg-red-500',
}

/** Valor del selector de alcance del SUPERADMIN: todas, solo plataforma o una institución. */
const TODAS = ''
const PLATAFORMA = '__plataforma__'

interface Borrador {
  desde: string
  hasta: string
  accion: AccionAuditoria | ''
  q: string
  alcance: string
}

const VACIO: Borrador = { desde: '', hasta: '', accion: '', q: '', alcance: TODAS }

function aFiltros(b: Borrador): FiltrosAuditoria {
  return {
    desde: b.desde || undefined,
    hasta: b.hasta || undefined,
    accion: b.accion || undefined,
    q: b.q.trim() || undefined,
    institucion_id: b.alcance && b.alcance !== PLATAFORMA ? b.alcance : undefined,
    solo_plataforma: b.alcance === PLATAFORMA || undefined,
  }
}

/**
 * Bitácora de auditoría en forma de línea de tiempo (agrupada por día).
 * `global`: vista del SUPERADMIN (toda la plataforma, filtro por institución).
 * El backend aplica el alcance real; este componente solo arma los filtros.
 */
export default function BitacoraAuditoria({ global = false }: { global?: boolean }) {
  const [borrador, setBorrador] = useState<Borrador>(VACIO)
  const [filtros, setFiltros] = useState<FiltrosAuditoria>({})
  const [pagina, setPagina] = useState(1)
  const [datos, setDatos] = useState<Pagina<EventoAuditoria> | null>(null)
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [errorFechas, setErrorFechas] = useState<string | null>(null)
  const [instituciones, setInstituciones] = useState<{ id: string; nombre: string }[]>([])

  useEffect(() => {
    let cancelado = false
    auditoriaService
      .listar(filtros, pagina)
      .then((r) => {
        if (cancelado) return
        setDatos(r)
        setError(null)
      })
      .catch((e) => {
        if (!cancelado) setError(mensajeDeError(e, 'No se pudo cargar la bitácora.'))
      })
      .finally(() => {
        if (!cancelado) setCargando(false)
      })
    return () => {
      cancelado = true
    }
  }, [filtros, pagina])

  useEffect(() => {
    if (!global) return
    let cancelado = false
    institucionesService
      .listar({ page: 1, page_size: 100 })
      .then((r) => {
        if (!cancelado) setInstituciones(r.items.map(({ id, nombre }) => ({ id, nombre })))
      })
      .catch(() => {
        // El filtro por institución es opcional: sin la lista, se ve todo
      })
    return () => {
      cancelado = true
    }
  }, [global])

  const aplicar = (nuevo: Borrador) => {
    if (nuevo.desde && nuevo.hasta && nuevo.desde > nuevo.hasta) {
      setErrorFechas('La fecha inicial debe ser anterior o igual a la final.')
      return
    }
    setErrorFechas(null)
    setCargando(true)
    setPagina(1)
    setFiltros(aFiltros(nuevo))
  }

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    aplicar(borrador)
  }

  const acciones = (Object.keys(ACCIONES) as AccionAuditoria[]).filter(
    (a) => global || !ACCIONES_SOLO_PLATAFORMA.includes(a),
  )
  const hayFiltros = Object.values(filtros).some((v) => v !== undefined)

  // Agrupa los eventos (ya ordenados del más reciente al más antiguo) por día local
  const dias: { dia: string; eventos: EventoAuditoria[] }[] = []
  for (const evento of datos?.items ?? []) {
    const dia = diaLocal(evento.created_at)
    const ultimo = dias[dias.length - 1]
    if (ultimo?.dia === dia) ultimo.eventos.push(evento)
    else dias.push({ dia, eventos: [evento] })
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader titulo={global ? 'Auditoría de la plataforma' : 'Auditoría'} descripcion={<>{global ? 'Eventos sensibles de todas las instituciones y accesos a la plataforma.' : 'Eventos sensibles de tu institución: cambios de asistencia tras el cierre, usuarios, justificaciones y configuración.'}{' '} La bitácora es de solo lectura.</>} />

      <form onSubmit={onSubmit} aria-label="Filtrar la bitácora" className="card space-y-3">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <label className="text-sm text-ink-secondary">
            Desde
            <input type="date" value={borrador.desde} onChange={(e) => setBorrador((b) => ({ ...b, desde: e.target.value }))} className={`${claseInput(Boolean(errorFechas))} mt-1`} />
          </label>
          <label className="text-sm text-ink-secondary">
            Hasta
            <input type="date" value={borrador.hasta} onChange={(e) => setBorrador((b) => ({ ...b, hasta: e.target.value }))} className={`${claseInput(Boolean(errorFechas))} mt-1`} />
          </label>
          <label className="text-sm text-ink-secondary">
            Acción
            <select value={borrador.accion} onChange={(e) => setBorrador((b) => ({ ...b, accion: e.target.value as AccionAuditoria | '' }))} className={`${claseInput(false)} mt-1`}>
              <option value="">Todas las acciones</option>
              {acciones.map((a) => (
                <option key={a} value={a}>{ACCIONES[a].etiqueta}</option>
              ))}
            </select>
          </label>
          <label className="text-sm text-ink-secondary">
            Realizado por
            <input type="search" value={borrador.q} maxLength={100} placeholder="Correo o nombre" onChange={(e) => setBorrador((b) => ({ ...b, q: e.target.value }))} className={`${claseInput(false)} mt-1`} />
          </label>
          {global && (
            <label className="text-sm text-ink-secondary sm:col-span-2">
              Institución
              <select value={borrador.alcance} onChange={(e) => setBorrador((b) => ({ ...b, alcance: e.target.value }))} className={`${claseInput(false)} mt-1`}>
                <option value={TODAS}>Todas (incluye eventos de plataforma)</option>
                <option value={PLATAFORMA}>Solo eventos de plataforma</option>
                {instituciones.map((i) => (
                  <option key={i.id} value={i.id}>{i.nombre}</option>
                ))}
              </select>
            </label>
          )}
        </div>
        {errorFechas && <p role="alert" className="text-xs text-red-600">{errorFechas}</p>}
        <div className="flex flex-wrap gap-2">
          <button type="submit" className="btn-secondary">Aplicar filtros</button>
          {hayFiltros && (
            <button
              type="button"
              className="btn-secondary"
              onClick={() => {
                setBorrador(VACIO)
                aplicar(VACIO)
              }}
            >
              Limpiar
            </button>
          )}
        </div>
      </form>

      <AlertaError mensaje={error} />

      <div className="overflow-hidden rounded-xl border border-line bg-surface shadow-card">
        {cargando && !datos ? (
          <p className="px-4 py-10 text-center text-ink-muted">Cargando…</p>
        ) : datos && datos.items.length === 0 ? (
          <p className="px-4 py-10 text-center text-ink-muted">
            {hayFiltros ? 'No hay eventos con estos filtros.' : 'Aún no hay eventos registrados.'}
          </p>
        ) : (
          <div className="px-4 py-4 space-y-6" aria-busy={cargando}>
            {dias.map(({ dia, eventos }) => (
              <section key={dia} aria-labelledby={`dia-${dia}`}>
                <h2 id={`dia-${dia}`} className="text-xs font-semibold uppercase tracking-wide text-ink-muted mb-3">
                  {etiquetaDia(dia)}
                </h2>
                <ol className="relative border-l border-line ml-1.5 space-y-4">
                  {eventos.map((evento) => (
                    <EventoLinea key={evento.id} evento={evento} global={global} />
                  ))}
                </ol>
              </section>
            ))}
          </div>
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
    </div>
  )
}

function EventoLinea({ evento, global }: { evento: EventoAuditoria; global: boolean }) {
  const [abierto, setAbierto] = useState(false)
  const idDetalle = useId()
  const tono = ACCIONES[evento.accion]?.tono ?? 'neutro'
  const actor = evento.usuario

  return (
    <li className="ml-5">
      <span aria-hidden="true" className={`absolute -left-[5px] mt-1.5 h-2.5 w-2.5 rounded-full ring-4 ring-white ${PUNTO[tono]}`} />
      <div className="flex flex-wrap items-center gap-2">
        <time dateTime={evento.created_at} className="text-xs tabular-nums text-ink-muted">{horaLocal(evento.created_at)}</time>
        <span className={`badge border ${TONO[tono]}`}>{etiquetaAccion(evento.accion)}</span>
        {global && (
          <span className="text-xs text-ink-muted">{evento.institucion ? evento.institucion.nombre : 'Plataforma'}</span>
        )}
      </div>
      <p className="text-sm text-ink-secondary mt-1">
        {actor ? (
          <>
            {actor.nombre}
            <span className="text-ink-muted"> · {ETIQUETA_ROL[actor.rol]}{actor.email && ` · ${actor.email}`}</span>
          </>
        ) : (
          <span className="text-ink-muted">Sin usuario autenticado</span>
        )}
      </p>
      <p className="text-xs text-ink-muted mt-0.5">
        {evento.entidad_afectada}
        {evento.ip_address && ` · IP ${evento.ip_address}`}
      </p>
      <button
        type="button"
        className="mt-1.5 text-xs text-primary-700 hover:text-primary-800"
        aria-expanded={abierto}
        aria-controls={idDetalle}
        onClick={() => setAbierto((a) => !a)}
      >
        {abierto ? 'Ocultar detalle' : 'Ver detalle'}
      </button>
      {abierto && (
        <div id={idDetalle} className="mt-2 rounded-xl border border-line bg-surface-muted p-3 space-y-3">
          <DiferenciasJson antes={evento.valores_anteriores} despues={evento.valores_nuevos} />
          <dl className="grid gap-x-4 gap-y-1 text-xs sm:grid-cols-[auto,1fr]">
            {evento.entidad_id && (
              <>
                <dt className="text-ink-muted">Id de la entidad</dt>
                <dd className="font-mono text-ink-muted break-all">{evento.entidad_id}</dd>
              </>
            )}
            {evento.user_agent && (
              <>
                <dt className="text-ink-muted">Navegador</dt>
                <dd className="text-ink-muted break-all">{evento.user_agent}</dd>
              </>
            )}
          </dl>
        </div>
      )}
    </li>
  )
}
