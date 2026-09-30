import { CalendarCheck, FileSpreadsheet, Percent, TriangleAlert, Users } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { mensajeDeError } from '../../services/api'
import { reportesService, type RangoFechas } from '../../services/reportes.service'
import type { EstadoAsistencia } from '../../types/asistencia.types'
import type { SabanaSeccion } from '../../types/reportes.types'
import { claseInput } from '../../utils/estilos'
import { formatearFecha } from '../../utils/fechas'
import AvisoExito from '../common/AvisoExito'
import { AlertaError } from '../common/FormField'
import PageHeader from '../ui/PageHeader'
import StatCard from '../ui/StatCard'
import { EmptyState, LoadingState } from '../ui/States'

// Letra + color: la letra identifica el estado aunque no se distinga el color
const CELDA: Record<EstadoAsistencia, { letra: string; nombre: string; clase: string }> = {
  PRESENTE: { letra: 'P', nombre: 'Presente', clase: 'bg-emerald-100 text-emerald-800' },
  TARDANZA: { letra: 'T', nombre: 'Tardanza', clase: 'bg-amber-100 text-amber-800' },
  AUSENTE: { letra: 'A', nombre: 'Ausente', clase: 'bg-red-100 text-red-800' },
  JUSTIFICADO: { letra: 'J', nombre: 'Justificado', clase: 'bg-sky-100 text-sky-800' },
}

const fechaCorta = (iso: string) => {
  const [, mes, dia] = iso.split('-')
  return `${dia}/${mes}`
}

/** Sábana de asistencia de una sección (alumnos × sesiones cerradas) con exportación a Excel. */
export default function ReporteSeccion({ volverA, etiquetaVolver }: { volverA: string; etiquetaVolver: string }) {
  const { seccionId = '' } = useParams()
  const [rango, setRango] = useState<RangoFechas>({})
  const [borrador, setBorrador] = useState<RangoFechas>({})
  const [datos, setDatos] = useState<SabanaSeccion | null>(null)
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [aviso, setAviso] = useState<string | null>(null)
  const [exportando, setExportando] = useState(false)

  useEffect(() => {
    let cancelado = false
    reportesService
      .sabana(seccionId, rango)
      .then((r) => {
        if (cancelado) return
        setDatos(r)
        setError(null)
      })
      .catch((e) => {
        if (!cancelado) setError(mensajeDeError(e, 'No se pudo cargar el reporte.'))
      })
      .finally(() => {
        if (!cancelado) setCargando(false)
      })
    return () => {
      cancelado = true
    }
  }, [seccionId, rango])

  const aplicar = (nuevo: RangoFechas) => {
    if (nuevo.desde && nuevo.hasta && nuevo.desde > nuevo.hasta) {
      setError('La fecha inicial debe ser anterior o igual a la final.')
      return
    }
    setCargando(true)
    setRango(Object.fromEntries(Object.entries(nuevo).filter(([, v]) => v)) as RangoFechas)
  }

  const exportar = async () => {
    setExportando(true)
    setError(null)
    try {
      setAviso(`Descargado: ${await reportesService.exportarExcel(seccionId, rango)}`)
    } catch (e) {
      setError(mensajeDeError(e, 'No se pudo exportar a Excel.'))
    } finally {
      setExportando(false)
    }
  }

  const politica = datos?.politica

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        volver={{ to: volverA, etiqueta: etiquetaVolver }}
        titulo={datos ? `Reporte · ${datos.curso.nombre} · Sección ${datos.seccion_codigo}` : 'Reporte de asistencia'}
        descripcion={
          datos &&
          politica && (
            <>
              {datos.curso.codigo} · Periodo {datos.periodo.nombre} · Umbral de inasistencia {politica.umbral_inasistencia} %
              {politica.tardanzas_por_falta > 0 && ` · ${politica.tardanzas_por_falta} tardanzas = 1 falta`}
            </>
          )
        }
        acciones={
          <button type="button" className="btn-primary" onClick={exportar} disabled={exportando || !datos}>
            <FileSpreadsheet className="h-4 w-4" aria-hidden="true" />
            {exportando ? 'Exportando…' : 'Exportar a Excel'}
          </button>
        }
      />

      {/* Filtros en una sola fila, sobre todo el contenido que afectan */}
      <form
        className="card flex flex-wrap items-end gap-3 py-4"
        aria-label="Filtrar por fechas"
        onSubmit={(e) => {
          e.preventDefault()
          aplicar(borrador)
        }}
      >
        <label className="text-sm text-ink-secondary">
          Desde
          <input type="date" value={borrador.desde ?? ''} onChange={(e) => setBorrador((b) => ({ ...b, desde: e.target.value }))} className={`${claseInput(false)} mt-1`} />
        </label>
        <label className="text-sm text-ink-secondary">
          Hasta
          <input type="date" value={borrador.hasta ?? ''} onChange={(e) => setBorrador((b) => ({ ...b, hasta: e.target.value }))} className={`${claseInput(false)} mt-1`} />
        </label>
        <button type="submit" className="btn-secondary">Aplicar</button>
        {(rango.desde || rango.hasta) && (
          <button
            type="button"
            className="btn-secondary"
            onClick={() => {
              setBorrador({})
              aplicar({})
            }}
          >
            Todo el periodo
          </button>
        )}
      </form>

      <AvisoExito mensaje={aviso} onCerrar={() => setAviso(null)} />
      <AlertaError mensaje={error} />

      {datos && (
        <div className={`space-y-5 transition-opacity ${cargando ? 'opacity-50' : ''}`}>
          <section aria-label="Resumen de la sección" className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <StatCard etiqueta="Sesiones cerradas" valor={String(datos.sesiones.length)} icono={CalendarCheck} />
            <StatCard etiqueta="Asistencia" valor={`${datos.resumen.porcentaje_asistencia} %`} icono={Percent} />
            <StatCard etiqueta="Inasistencia" valor={`${datos.resumen.porcentaje_inasistencia} %`} icono={Percent} />
            <StatCard
              etiqueta="Estudiantes en riesgo"
              valor={`${datos.estudiantes_en_riesgo} de ${datos.filas.length}`}
              estado={datos.estudiantes_en_riesgo > 0 ? 'alerta' : 'ok'}
              icono={TriangleAlert}
            />
          </section>

          <p className="text-xs text-ink-muted">
            Leyenda: {Object.values(CELDA).map((c) => `${c.letra} = ${c.nombre}`).join(' · ')} · — = sin registro
          </p>

          {datos.filas.length === 0 || datos.sesiones.length === 0 ? (
            <div className="card p-0">
              <EmptyState
                icono={datos.filas.length === 0 ? Users : CalendarCheck}
                titulo={datos.filas.length === 0 ? 'No hay estudiantes matriculados.' : 'No hay sesiones cerradas en este rango.'}
              />
            </div>
          ) : (
            <div className="overflow-x-auto rounded-xl border border-line bg-surface shadow-card">
              <table className="text-sm border-separate border-spacing-0">
                <caption className="sr-only">Asistencia por estudiante y fecha</caption>
                <thead className="bg-surface-muted text-xs text-ink-muted">
                  <tr>
                    <th scope="col" className="sticky left-0 z-10 bg-surface-muted px-4 py-3 text-left font-medium">Estudiante</th>
                    {datos.sesiones.map((s) => (
                      <th key={s.id} scope="col" className="px-1.5 py-3 font-medium tabular-nums" title={formatearFecha(s.fecha)}>
                        {fechaCorta(s.fecha)}
                      </th>
                    ))}
                    <th scope="col" className="px-3 py-3 font-medium text-right">% asist.</th>
                    <th scope="col" className="px-3 py-3 font-medium text-right">% inasist.</th>
                    <th scope="col" className="px-3 py-3 font-medium text-left">Condición</th>
                  </tr>
                </thead>
                <tbody>
                  {datos.filas.map((f) => (
                    <tr key={f.estudiante.id} className="hover:bg-surface-muted">
                      <th scope="row" className="sticky left-0 z-10 bg-surface px-4 py-2 text-left font-normal text-ink whitespace-nowrap border-t border-line">
                        {f.estudiante.apellidos}, {f.estudiante.nombres}
                      </th>
                      {f.estados.map((estado, i) => (
                        <td key={datos.sesiones[i].id} className="px-1.5 py-2 text-center border-t border-line">
                          {estado ? (
                            <span
                              className={`inline-flex w-6 h-6 items-center justify-center rounded text-xs font-semibold ${CELDA[estado].clase}`}
                              title={`${CELDA[estado].nombre} · ${formatearFecha(datos.sesiones[i].fecha)}`}
                            >
                              {CELDA[estado].letra}
                            </span>
                          ) : (
                            <span className="text-ink-subtle" title="Sin registro">—</span>
                          )}
                        </td>
                      ))}
                      <td className="px-3 py-2 text-right tabular-nums text-ink border-t border-line">{f.indicadores.porcentaje_asistencia}</td>
                      <td className="px-3 py-2 text-right tabular-nums text-ink border-t border-line">{f.indicadores.porcentaje_inasistencia}</td>
                      <td className="px-3 py-2 whitespace-nowrap border-t border-line">
                        {f.indicadores.en_riesgo ? (
                          <span className="text-xs font-medium text-red-700">⚠ En riesgo</span>
                        ) : (
                          <span className="text-xs text-ink-muted">Normal</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
      {!datos && cargando && <LoadingState />}
    </div>
  )
}

