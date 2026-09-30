import { CheckCheck, Lock, QrCode, Save, Users } from 'lucide-react'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { useParams } from 'react-router-dom'
import AvisoExito from '../../components/common/AvisoExito'
import AbrirSesionForm from '../../components/asistencia/AbrirSesionForm'
import ConfirmarModal from '../../components/common/ConfirmarModal'
import { AlertaError } from '../../components/common/FormField'
import QRDisplayModal from '../../components/qr/QRDisplayModal'
import PageHeader from '../../components/ui/PageHeader'
import Panel from '../../components/ui/Panel'
import { EmptyState, LoadingState } from '../../components/ui/States'
import StatusBadge from '../../components/ui/StatusBadge'
import { asistenciaService } from '../../services/asistencia.service'
import { mensajeDeError } from '../../services/api'
import { misCursosService } from '../../services/vinculos.service'
import type {
  AbrirSesionPayload,
  AsistenciaItem,
  EstadoAsistencia,
  EstadoManual,
  SesionClase,
} from '../../types/asistencia.types'
import type { SeccionDelDocente } from '../../types/vinculos.types'
import { formatearFecha } from '../../utils/fechas'

const OPCIONES: { estado: EstadoManual; etiqueta: string; activo: string }[] = [
  { estado: 'PRESENTE', etiqueta: 'Presente', activo: 'bg-emerald-50 text-emerald-700 border-emerald-300 ring-1 ring-inset ring-emerald-300' },
  { estado: 'TARDANZA', etiqueta: 'Tardanza', activo: 'bg-amber-50 text-amber-800 border-amber-300 ring-1 ring-inset ring-amber-300' },
  { estado: 'AUSENTE', etiqueta: 'Ausente', activo: 'bg-red-50 text-red-700 border-red-300 ring-1 ring-inset ring-red-300' },
]

const formatoHora = new Intl.DateTimeFormat('es-PE', { hour: '2-digit', minute: '2-digit' })

type Cambios = Record<string, EstadoManual>

interface EstadoPagina {
  historial: SesionClase[]
  sesion: SesionClase | null
  asistencias: AsistenciaItem[]
}

/** Sesión abierta (con su lista) e historial de sesiones de la sección. */
async function obtenerEstado(seccionId: string): Promise<EstadoPagina> {
  const sesiones = await asistenciaService.sesiones(seccionId)
  const sesion = sesiones.find((s) => s.estado === 'ABIERTA') ?? null
  return {
    historial: sesiones.filter((s) => s.estado !== 'ABIERTA'),
    sesion,
    asistencias: sesion ? (await asistenciaService.lista(sesion.id)).asistencias : [],
  }
}

/** Pase de lista de una sección: abrir sesión, marcar, guardar y cerrar. */
export default function SesionClasePage() {
  const { seccionId = '' } = useParams()
  const [info, setInfo] = useState<SeccionDelDocente | null>(null)
  const [sesion, setSesion] = useState<SesionClase | null>(null)
  const [asistencias, setAsistencias] = useState<AsistenciaItem[]>([])
  const [historial, setHistorial] = useState<SesionClase[]>([])
  const [cambios, setCambios] = useState<Cambios>({})
  const [cargando, setCargando] = useState(true)
  const [procesando, setProcesando] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [aviso, setAviso] = useState<string | null>(null)
  const [confirmarCierre, setConfirmarCierre] = useState(false)
  const [mostrarQR, setMostrarQR] = useState(false)

  const aplicar = useCallback((estado: EstadoPagina) => {
    setHistorial(estado.historial)
    setSesion(estado.sesion)
    setAsistencias(estado.asistencias)
    setCambios({})
  }, [])

  const recargar = async () => aplicar(await obtenerEstado(seccionId))

  // Refresca la lista sin descartar los cambios manuales pendientes (p. ej. durante el QR)
  const sesionId = sesion?.id
  const refrescarLista = useCallback(() => {
    if (!sesionId) return
    asistenciaService
      .lista(sesionId)
      .then((lista) => {
        setAsistencias(lista.asistencias)
        setSesion(lista.sesion)
      })
      .catch(() => {
        // Un fallo puntual no interrumpe la proyección; se reintenta en la siguiente rotación
      })
  }, [sesionId])

  useEffect(() => {
    let cancelado = false
    Promise.all([misCursosService.docente(), obtenerEstado(seccionId)])
      .then(([cursos, estado]) => {
        if (cancelado) return
        setInfo(cursos.secciones.find((s) => s.seccion.id === seccionId) ?? null)
        aplicar(estado)
      })
      .catch((e) => {
        if (!cancelado) setError(mensajeDeError(e, 'No se pudo cargar la sesión de clase.'))
      })
      .finally(() => {
        if (!cancelado) setCargando(false)
      })
    return () => {
      cancelado = true
    }
  }, [seccionId, aplicar])

  const estadoDe = (a: AsistenciaItem): EstadoAsistencia | null => cambios[a.estudiante.id] ?? a.estado
  const pendientes = Object.keys(cambios).length

  // Indicadores en tiempo real (incluyen los cambios aún no guardados)
  const conteo = useMemo(() => {
    const c = { PRESENTE: 0, TARDANZA: 0, AUSENTE: 0, JUSTIFICADO: 0, sinMarcar: 0 }
    for (const a of asistencias) {
      const estado = cambios[a.estudiante.id] ?? a.estado
      const marcado = a.estudiante.id in cambios || a.fecha_hora_marcado !== null
      if (!marcado) c.sinMarcar += 1
      else if (estado) c[estado] += 1
    }
    return c
  }, [asistencias, cambios])

  const marcar = (a: AsistenciaItem, estado: EstadoManual) =>
    setCambios((prev) => {
      const siguiente = { ...prev }
      // Volver al estado ya guardado descarta el cambio
      if (a.fecha_hora_marcado !== null && a.estado === estado) delete siguiente[a.estudiante.id]
      else siguiente[a.estudiante.id] = estado
      return siguiente
    })

  const todosPresentes = () =>
    setCambios(
      Object.fromEntries(
        asistencias.filter((a) => a.estado !== 'JUSTIFICADO').map((a) => [a.estudiante.id, 'PRESENTE' as const]),
      ),
    )

  const ejecutar = async (accion: () => Promise<void>, mensajeError: string) => {
    setProcesando(true)
    setError(null)
    try {
      await accion()
    } catch (e) {
      setError(mensajeDeError(e, mensajeError))
    } finally {
      setProcesando(false)
    }
  }

  const guardarCambios = async (sesionId: string) => {
    if (pendientes === 0) return
    const registros = Object.entries(cambios).map(([estudiante_id, estado]) => ({ estudiante_id, estado }))
    const lista = await asistenciaService.guardar(sesionId, registros)
    setAsistencias(lista.asistencias)
    setSesion(lista.sesion)
    setCambios({})
  }

  const abrir = (opciones: AbrirSesionPayload) =>
    ejecutar(async () => {
      await asistenciaService.abrir(seccionId, opciones)
      await recargar()
      setAviso('Sesión abierta. Marca la asistencia y guarda los cambios.')
    }, 'No se pudo abrir la sesión.')

  const guardar = () =>
    ejecutar(async () => {
      if (!sesion) return
      await guardarCambios(sesion.id)
      setAviso('Asistencia guardada.')
    }, 'No se pudo guardar la asistencia.')

  const cerrar = async () => {
    if (!sesion) return
    // Los cambios pendientes se guardan antes de cerrar
    await guardarCambios(sesion.id)
    const cerrada = await asistenciaService.cerrar(sesion.id)
    setConfirmarCierre(false)
    await recargar()
    const r = cerrada.resumen
    setAviso(
      `Sesión cerrada: ${r.presentes} presentes, ${r.tardanzas} tardanzas y ${r.ausentes} ausentes.`,
    )
  }

  const titulo = info ? `${info.curso.nombre} · Sección ${info.seccion.codigo}` : 'Sesión de clase'

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        volver={{ to: '/docente/mis-cursos', etiqueta: 'Mis cursos' }}
        titulo={titulo}
        meta={sesion && <StatusBadge tono="exito" punto>Sesión abierta</StatusBadge>}
        descripcion={info && `${info.curso.codigo} · Periodo ${info.periodo.nombre}`}
      />

      <AvisoExito mensaje={aviso} onCerrar={() => setAviso(null)} />
      <AlertaError mensaje={error} />

      {cargando ? (
        <LoadingState />
      ) : !sesion ? (
        <AbrirSesionForm procesando={procesando} onAbrir={abrir} />
      ) : (
        <>
          <section aria-label="Resumen de asistencia" className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            <Indicador etiqueta="Presentes" valor={conteo.PRESENTE} punto="bg-emerald-500" />
            <Indicador etiqueta="Tardanzas" valor={conteo.TARDANZA} punto="bg-amber-500" />
            <Indicador etiqueta="Ausentes" valor={conteo.AUSENTE} punto="bg-red-500" />
            <Indicador etiqueta="Sin marcar" valor={conteo.sinMarcar} punto="bg-slate-500" />
          </section>

          <div className="flex flex-wrap items-center gap-2">
            <p className="mr-auto text-sm text-ink-muted">
              Sesión abierta a las {formatoHora.format(new Date(sesion.hora_apertura))}
              {' · '}
              {sesion.modo_geo === 'DESACTIVADO'
                ? 'Sin geolocalización'
                : `Geolocalización ${sesion.modo_geo === 'OBLIGATORIO' ? 'obligatoria' : 'opcional'} (radio ${sesion.radio_permitido_metros} m)`}
              {pendientes > 0 && (
                <span className="ml-2 text-amber-700">
                  · {pendientes} cambio{pendientes === 1 ? '' : 's'} sin guardar
                </span>
              )}
            </p>
            <button type="button" className="btn-secondary" onClick={() => setMostrarQR(true)} disabled={procesando}>
              <QrCode className="h-4 w-4" aria-hidden="true" />
              Proyectar QR
            </button>
            <button type="button" className="btn-secondary" onClick={todosPresentes} disabled={procesando || asistencias.length === 0}>
              <CheckCheck className="h-4 w-4" aria-hidden="true" />
              Todos presentes
            </button>
            <button type="button" className="btn-primary" onClick={guardar} disabled={procesando || pendientes === 0}>
              <Save className="h-4 w-4" aria-hidden="true" />
              {procesando ? 'Guardando…' : 'Guardar'}
            </button>
            <button type="button" className="btn-secondary" onClick={() => setConfirmarCierre(true)} disabled={procesando}>
              <Lock className="h-4 w-4" aria-hidden="true" />
              Cerrar sesión de clase
            </button>
          </div>

          <div className="overflow-hidden rounded-xl border border-line bg-surface shadow-card">
            {asistencias.length === 0 ? (
              <EmptyState icono={Users} titulo="No hay estudiantes matriculados en esta sección." />
            ) : (
              <ul className="divide-y divide-line" aria-label="Lista de asistencia">
                {asistencias.map((a) => {
                  const estado = estadoDe(a)
                  const nombre = `${a.estudiante.nombres} ${a.estudiante.apellidos}`
                  const justificado = a.estado === 'JUSTIFICADO'
                  return (
                    <li key={a.estudiante.id} className="flex flex-wrap items-center gap-3 px-5 py-3 transition-colors hover:bg-surface-muted">
                      <span className="flex-1 min-w-[12rem]">
                        <span className="block font-medium text-ink">{a.estudiante.apellidos}, {a.estudiante.nombres}</span>
                        <span className="block text-xs text-ink-muted">
                          {a.estudiante.id in cambios
                            ? 'Cambio sin guardar'
                            : a.fecha_hora_marcado === null
                              ? 'Sin marcar'
                              : `Marcado ${formatoHora.format(new Date(a.fecha_hora_marcado))}${a.metodo === 'QR_DINAMICO' ? ' con QR' : ''}`}
                        </span>
                        {a.es_valido_geo !== null && !(a.estudiante.id in cambios) && (
                          <span className={`block text-xs ${a.es_valido_geo ? 'text-emerald-700' : 'text-amber-700'}`}>
                            {a.es_valido_geo ? 'Dentro del aula' : 'Fuera de rango'}
                            {a.distancia_metros_calculada !== null && ` · ${Math.round(a.distancia_metros_calculada)} m`}
                          </span>
                        )}
                      </span>
                      {justificado ? (
                        <StatusBadge tono="info">Justificado</StatusBadge>
                      ) : (
                        <div role="radiogroup" aria-label={`Asistencia de ${nombre}`} className="flex gap-1.5">
                          {OPCIONES.map((o) => {
                            const seleccionado = estado === o.estado && (a.estudiante.id in cambios || a.fecha_hora_marcado !== null)
                            return (
                              <button
                                key={o.estado}
                                type="button"
                                role="radio"
                                aria-checked={seleccionado}
                                aria-label={`${o.etiqueta}: ${nombre}`}
                                onClick={() => marcar(a, o.estado)}
                                className={`px-3 py-1.5 rounded-lg border text-xs font-medium transition-colors ${
                                  seleccionado ? o.activo : 'border-line text-ink-muted hover:text-ink hover:border-line-strong'
                                }`}
                              >
                                {o.etiqueta}
                              </button>
                            )
                          })}
                        </div>
                      )}
                    </li>
                  )
                })}
              </ul>
            )}
          </div>
        </>
      )}

      {historial.length > 0 && (
        <Panel titulo="Sesiones anteriores" sinRelleno>
          <div className="overflow-x-auto">
            <table className="tabla">
              <thead>
                <tr>
                  <th scope="col" className="px-4 py-2 font-medium">Fecha</th>
                  <th scope="col" className="px-4 py-2 font-medium text-right">Presentes</th>
                  <th scope="col" className="px-4 py-2 font-medium text-right">Tardanzas</th>
                  <th scope="col" className="px-4 py-2 font-medium text-right">Ausentes</th>
                  <th scope="col" className="px-4 py-2 font-medium text-right">Justificados</th>
                </tr>
              </thead>
              <tbody>
                {historial.map((s) => (
                  <tr key={s.id}>
                    <td className="px-4 py-2 text-ink-secondary whitespace-nowrap">
                      {formatearFecha(s.fecha)} · {formatoHora.format(new Date(s.hora_apertura))}
                    </td>
                    <td className="px-4 py-2 text-right tabular-nums text-ink">{s.resumen.presentes}</td>
                    <td className="px-4 py-2 text-right tabular-nums text-ink">{s.resumen.tardanzas}</td>
                    <td className="px-4 py-2 text-right tabular-nums text-ink">{s.resumen.ausentes}</td>
                    <td className="px-4 py-2 text-right tabular-nums text-ink">{s.resumen.justificados}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      )}

      {mostrarQR && sesion && (
        <QRDisplayModal
          sesionId={sesion.id}
          titulo={titulo}
          onRotacion={refrescarLista}
          onCerrar={() => {
            setMostrarQR(false)
            refrescarLista()
          }}
        />
      )}

      <ConfirmarModal
        abierto={confirmarCierre}
        titulo="Cerrar sesión de clase"
        textoConfirmar="Sí, cerrar sesión"
        onCerrar={() => setConfirmarCierre(false)}
        onConfirmar={cerrar}
      >
        Al cerrar, los estados quedan fijados y ya no podrás modificarlos.
        {pendientes > 0 && ` Se guardarán los ${pendientes} cambio(s) pendientes.`}
        {conteo.sinMarcar > 0 && ` Los ${conteo.sinMarcar} estudiante(s) sin marcar quedarán como ausentes.`}
      </ConfirmarModal>
    </div>
  )
}

function Indicador({ etiqueta, valor, punto }: { etiqueta: string; valor: number; punto: string }) {
  return (
    <div className="card p-4">
      <p className="flex items-center gap-2 text-sm font-medium text-ink-muted">
        <span className={`status-dot ${punto}`} aria-hidden="true" />
        {etiqueta}
      </p>
      <p className="mt-1 text-2xl font-semibold tabular-nums text-ink">{valor}</p>
    </div>
  )
}
