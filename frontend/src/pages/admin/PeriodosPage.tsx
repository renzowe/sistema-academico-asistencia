import { useEffect, useState, type FormEvent } from 'react'
import AvisoExito from '../../components/common/AvisoExito'
import ConfirmarModal from '../../components/common/ConfirmarModal'
import { AlertaError, Campo } from '../../components/common/FormField'
import Modal from '../../components/common/Modal'
import Paginacion from '../../components/common/Paginacion'
import { periodosService } from '../../services/academic.service'
import { mensajeDeError } from '../../services/api'
import type { Periodo } from '../../types/academico.types'
import type { Pagina } from '../../types/common.types'
import { claseInput } from '../../utils/estilos'
import { formatearFecha } from '../../utils/fechas'
import PageHeader from '../../components/ui/PageHeader'

const TAMANO_PAGINA = 10

export default function PeriodosPage() {
  const [pagina, setPagina] = useState(1)
  const [recarga, setRecarga] = useState(0)
  const [datos, setDatos] = useState<Pagina<Periodo> | null>(null)
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [aviso, setAviso] = useState<string | null>(null)

  const [enEdicion, setEnEdicion] = useState<Periodo | null | undefined>(undefined)
  const [paraVigente, setParaVigente] = useState<Periodo | null>(null)
  const [paraEliminar, setParaEliminar] = useState<Periodo | null>(null)

  useEffect(() => {
    let cancelado = false
    periodosService
      .listar({ page: pagina, page_size: TAMANO_PAGINA })
      .then((r) => {
        if (cancelado) return
        setDatos(r)
        setError(null)
      })
      .catch((e) => {
        if (!cancelado) setError(mensajeDeError(e, 'No se pudo cargar los periodos.'))
      })
      .finally(() => {
        if (!cancelado) setCargando(false)
      })
    return () => {
      cancelado = true
    }
  }, [pagina, recarga])

  const recargar = () => {
    setCargando(true)
    setRecarga((n) => n + 1)
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        titulo="Periodos académicos"
        descripcion="Define los periodos (semestres) y marca cuál está vigente."
        acciones={
          <button type="button" className="btn-primary" onClick={() => setEnEdicion(null)}>
            Nuevo periodo
          </button>
        }
      />

      <AvisoExito mensaje={aviso} onCerrar={() => setAviso(null)} />
      <AlertaError mensaje={error} />

      <div className="overflow-hidden rounded-xl border border-line bg-surface shadow-card">
        <div className="overflow-x-auto">
          <table className="tabla">
            <thead>
              <tr>
                <th scope="col" className="px-4 py-3 font-medium">Periodo</th>
                <th scope="col" className="px-4 py-3 font-medium">Inicio</th>
                <th scope="col" className="px-4 py-3 font-medium">Fin</th>
                <th scope="col" className="px-4 py-3 font-medium text-right">Secciones</th>
                <th scope="col" className="px-4 py-3 font-medium">Estado</th>
                <th scope="col" className="px-4 py-3 font-medium text-right">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {cargando && !datos ? (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-ink-muted">Cargando…</td>
                </tr>
              ) : datos && datos.items.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-ink-muted">
                    Aún no hay periodos registrados.
                  </td>
                </tr>
              ) : (
                datos?.items.map((p) => (
                  <tr key={p.id}>
                    <td className="px-4 py-3 font-medium text-ink">{p.nombre}</td>
                    <td className="px-4 py-3 text-ink-secondary whitespace-nowrap">{formatearFecha(p.fecha_inicio)}</td>
                    <td className="px-4 py-3 text-ink-secondary whitespace-nowrap">{formatearFecha(p.fecha_fin)}</td>
                    <td className="px-4 py-3 text-right text-ink-secondary tabular-nums">{p.total_secciones}</td>
                    <td className="px-4 py-3">
                      {p.es_actual ? (
                        <span className="badge border bg-primary-50 text-primary-700 border-primary-200">
                          <span className="status-dot w-1.5 h-1.5 mr-1.5 bg-primary-500" aria-hidden="true" />
                          Vigente
                        </span>
                      ) : (
                        <span className="text-xs text-ink-muted">—</span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex justify-end gap-1 whitespace-nowrap">
                        {!p.es_actual && (
                          <button
                            type="button"
                            onClick={() => setParaVigente(p)}
                            className="btn-link text-emerald-700 hover:bg-emerald-50 hover:text-emerald-800"
                            aria-label={`Marcar ${p.nombre} como vigente`}
                          >
                            Marcar vigente
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => setEnEdicion(p)}
                          className="btn-link text-primary-700 hover:bg-primary-50 hover:text-primary-800"
                          aria-label={`Editar ${p.nombre}`}
                        >
                          Editar
                        </button>
                        <button
                          type="button"
                          onClick={() => setParaEliminar(p)}
                          className="btn-link text-red-700 hover:bg-red-50 hover:text-red-800"
                          aria-label={`Eliminar ${p.nombre}`}
                        >
                          Eliminar
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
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

      {enEdicion !== undefined && (
        <PeriodoModal
          key={enEdicion?.id ?? 'nuevo'}
          periodo={enEdicion}
          onCerrar={() => setEnEdicion(undefined)}
          onGuardado={(p) => {
            setAviso(enEdicion ? `Periodo ${p.nombre} actualizado.` : `Periodo ${p.nombre} creado.`)
            setEnEdicion(undefined)
            recargar()
          }}
        />
      )}

      <ConfirmarModal
        abierto={paraVigente !== null}
        titulo="Marcar periodo vigente"
        textoConfirmar="Sí, marcar vigente"
        onCerrar={() => setParaVigente(null)}
        onConfirmar={async () => {
          if (!paraVigente) return
          const p = await periodosService.marcarActual(paraVigente.id)
          setParaVigente(null)
          setAviso(`${p.nombre} es ahora el periodo vigente.`)
          recargar()
        }}
      >
        <strong className="text-ink">{paraVigente?.nombre}</strong> pasará a ser el periodo vigente de la
        institución; el periodo vigente actual dejará de serlo.
      </ConfirmarModal>

      <ConfirmarModal
        abierto={paraEliminar !== null}
        titulo="Eliminar periodo"
        textoConfirmar="Sí, eliminar"
        onCerrar={() => setParaEliminar(null)}
        onConfirmar={async () => {
          if (!paraEliminar) return
          await periodosService.eliminar(paraEliminar.id)
          setAviso(`Periodo ${paraEliminar.nombre} eliminado.`)
          setParaEliminar(null)
          recargar()
        }}
      >
        ¿Eliminar el periodo <strong className="text-ink">{paraEliminar?.nombre}</strong>? Solo es posible si no
        tiene secciones.
      </ConfirmarModal>
    </div>
  )
}

function PeriodoModal({
  periodo,
  onCerrar,
  onGuardado,
}: {
  periodo: Periodo | null
  onCerrar: () => void
  onGuardado: (periodo: Periodo) => void
}) {
  const [nombre, setNombre] = useState(periodo?.nombre ?? '')
  const [inicio, setInicio] = useState(periodo?.fecha_inicio ?? '')
  const [fin, setFin] = useState(periodo?.fecha_fin ?? '')
  const [errores, setErrores] = useState<Record<string, string>>({})
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null)
  const [guardando, setGuardando] = useState(false)

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    const nuevos: Record<string, string> = {}
    if (!nombre.trim()) nuevos.nombre = 'Ingresa el nombre (ej. 2026-I).'
    if (!inicio) nuevos.inicio = 'Ingresa la fecha de inicio.'
    if (!fin) nuevos.fin = 'Ingresa la fecha de fin.'
    else if (inicio && fin <= inicio) nuevos.fin = 'Debe ser posterior a la fecha de inicio.'
    setErrores(nuevos)
    setErrorGeneral(null)
    if (Object.keys(nuevos).length > 0) return

    setGuardando(true)
    try {
      const payload = { nombre: nombre.trim(), fecha_inicio: inicio, fecha_fin: fin }
      onGuardado(periodo ? await periodosService.actualizar(periodo.id, payload) : await periodosService.crear(payload))
    } catch (err) {
      setErrorGeneral(mensajeDeError(err, 'No se pudo guardar el periodo.'))
      setGuardando(false)
    }
  }

  return (
    <Modal abierto titulo={periodo ? `Editar ${periodo.nombre}` : 'Nuevo periodo'} onCerrar={onCerrar}>
      <form onSubmit={onSubmit} noValidate className="space-y-5" aria-label="Formulario de periodo">
        <AlertaError mensaje={errorGeneral} />
        <Campo id="per-nombre" etiqueta="Nombre" error={errores.nombre}>
          <input id="per-nombre" value={nombre} onChange={(e) => setNombre(e.target.value)} className={claseInput(Boolean(errores.nombre))} placeholder="2026-I" autoFocus />
        </Campo>
        <div className="grid gap-4 sm:grid-cols-2">
          <Campo id="per-inicio" etiqueta="Fecha de inicio" error={errores.inicio}>
            <input id="per-inicio" type="date" value={inicio} onChange={(e) => setInicio(e.target.value)} className={claseInput(Boolean(errores.inicio))} />
          </Campo>
          <Campo id="per-fin" etiqueta="Fecha de fin" error={errores.fin}>
            <input id="per-fin" type="date" value={fin} onChange={(e) => setFin(e.target.value)} className={claseInput(Boolean(errores.fin))} />
          </Campo>
        </div>
        <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-3">
          <button type="button" onClick={onCerrar} className="btn-secondary">Cancelar</button>
          <button type="submit" disabled={guardando} className="btn-primary">
            {guardando ? 'Guardando…' : periodo ? 'Guardar cambios' : 'Crear periodo'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
