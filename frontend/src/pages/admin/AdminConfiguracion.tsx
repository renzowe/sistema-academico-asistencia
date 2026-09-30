import { useEffect, useState, type FormEvent } from 'react'
import AvisoExito from '../../components/common/AvisoExito'
import { AlertaError, Campo, Seccion } from '../../components/common/FormField'
import { mensajeDeError } from '../../services/api'
import { configuracionService } from '../../services/reportes.service'
import type { ConfiguracionInstitucion, ModoGeo } from '../../types/user.types'
import { claseInput } from '../../utils/estilos'
import PageHeader from '../../components/ui/PageHeader'
import { LoadingState } from '../../components/ui/States'

type CampoNumerico =
  | 'tolerancia_tardanza_minutos'
  | 'umbral_inasistencia'
  | 'tardanzas_por_falta'
  | 'radio_geo_por_defecto_metros'
  | 'plazo_justificacion_dias'

const LIMITES: Record<CampoNumerico, [number, number, string]> = {
  tolerancia_tardanza_minutos: [0, 120, 'minutos'],
  umbral_inasistencia: [1, 100, '%'],
  tardanzas_por_falta: [0, 20, 'tardanzas'],
  radio_geo_por_defecto_metros: [5, 5000, 'metros'],
  plazo_justificacion_dias: [0, 365, 'días'],
}

const MODOS: { valor: ModoGeo; etiqueta: string }[] = [
  { valor: 'DESACTIVADO', etiqueta: 'Desactivada' },
  { valor: 'OPCIONAL', etiqueta: 'Opcional' },
  { valor: 'OBLIGATORIO', etiqueta: 'Obligatoria' },
]

type Formulario = Record<CampoNumerico, string> & {
  modo_geo_por_defecto: ModoGeo
  docente_resuelve_justificaciones: boolean
}

const aFormulario = (c: ConfiguracionInstitucion): Formulario => ({
  tolerancia_tardanza_minutos: String(c.tolerancia_tardanza_minutos),
  umbral_inasistencia: String(c.umbral_inasistencia),
  tardanzas_por_falta: String(c.tardanzas_por_falta),
  radio_geo_por_defecto_metros: String(c.radio_geo_por_defecto_metros),
  plazo_justificacion_dias: String(c.plazo_justificacion_dias),
  modo_geo_por_defecto: c.modo_geo_por_defecto,
  docente_resuelve_justificaciones: c.docente_resuelve_justificaciones,
})

/** Políticas de asistencia de la institución del administrador en sesión. */
export default function AdminConfiguracion() {
  const [form, setForm] = useState<Formulario | null>(null)
  const [errores, setErrores] = useState<Partial<Record<CampoNumerico, string>>>({})
  const [error, setError] = useState<string | null>(null)
  const [aviso, setAviso] = useState<string | null>(null)
  const [guardando, setGuardando] = useState(false)

  useEffect(() => {
    configuracionService
      .obtener()
      .then((c) => setForm(aFormulario(c)))
      .catch((e) => setError(mensajeDeError(e, 'No se pudo cargar la configuración.')))
  }, [])

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (!form) return
    const nuevos: Partial<Record<CampoNumerico, string>> = {}
    for (const [campo, [min, max, unidad]] of Object.entries(LIMITES) as [CampoNumerico, [number, number, string]][]) {
      const valor = form[campo].trim()
      if (!/^\d+$/.test(valor) || Number(valor) < min || Number(valor) > max) {
        nuevos[campo] = `Entre ${min} y ${max} ${unidad}.`
      }
    }
    setErrores(nuevos)
    setAviso(null)
    if (Object.keys(nuevos).length > 0) return

    setGuardando(true)
    setError(null)
    try {
      const guardada = await configuracionService.actualizar({
        tolerancia_tardanza_minutos: Number(form.tolerancia_tardanza_minutos),
        umbral_inasistencia: Number(form.umbral_inasistencia),
        tardanzas_por_falta: Number(form.tardanzas_por_falta),
        radio_geo_por_defecto_metros: Number(form.radio_geo_por_defecto_metros),
        plazo_justificacion_dias: Number(form.plazo_justificacion_dias),
        modo_geo_por_defecto: form.modo_geo_por_defecto,
        docente_resuelve_justificaciones: form.docente_resuelve_justificaciones,
      })
      setForm(aFormulario(guardada))
      setAviso('Configuración guardada. Se aplica a los reportes y a las próximas sesiones.')
    } catch (err) {
      setError(mensajeDeError(err, 'No se pudo guardar la configuración.'))
    } finally {
      setGuardando(false)
    }
  }

  const campo = (nombre: CampoNumerico, etiqueta: string, ayuda: string) => (
    <Campo id={`cfg-${nombre}`} etiqueta={etiqueta} error={errores[nombre]} ayuda={ayuda}>
      <input
        id={`cfg-${nombre}`}
        inputMode="numeric"
        value={form?.[nombre] ?? ''}
        onChange={(e) => setForm((f) => (f ? { ...f, [nombre]: e.target.value } : f))}
        className={claseInput(Boolean(errores[nombre]))}
      />
    </Campo>
  )

  return (
    <div className="max-w-3xl space-y-5 animate-fade-in">
      <PageHeader titulo="Configuración institucional" descripcion="Políticas de asistencia de tu institución." />
      <AvisoExito mensaje={aviso} onCerrar={() => setAviso(null)} />
      <AlertaError mensaje={error} />
      {!form && !error && <LoadingState />}
      {form && (
        <form onSubmit={onSubmit} noValidate aria-label="Configuración institucional" className="card space-y-6">
          <Seccion titulo="Asistencia e inasistencia">
            <div className="grid gap-4 sm:grid-cols-2">
              {campo('tolerancia_tardanza_minutos', 'Tolerancia de tardanza (min)', 'Minutos desde el inicio de clase en que el QR aún marca «Presente».')}
              {campo('umbral_inasistencia', 'Umbral de inasistencia (%)', 'Al alcanzarlo, el estudiante queda «en riesgo» en los reportes.')}
              {campo('tardanzas_por_falta', 'Tardanzas que equivalen a una falta', '0 = las tardanzas no suman faltas.')}
            </div>
          </Seccion>
          <Seccion titulo="Geolocalización por defecto">
            <div className="grid gap-4 sm:grid-cols-2">
              <Campo id="cfg-modo-geo" etiqueta="Modalidad">
                <select
                  id="cfg-modo-geo"
                  value={form.modo_geo_por_defecto}
                  onChange={(e) => setForm({ ...form, modo_geo_por_defecto: e.target.value as ModoGeo })}
                  className={claseInput(false)}
                >
                  {MODOS.map((m) => (
                    <option key={m.valor} value={m.valor}>{m.etiqueta}</option>
                  ))}
                </select>
              </Campo>
              {campo('radio_geo_por_defecto_metros', 'Radio por defecto (m)', 'Se usa si el horario no define otro.')}
            </div>
          </Seccion>
          <Seccion titulo="Justificaciones">
            <div className="grid gap-4 sm:grid-cols-2">
              {campo('plazo_justificacion_dias', 'Plazo para justificar (días)', 'Días desde la clase para presentar la solicitud.')}
            </div>
            <label className="flex items-center gap-2 text-sm text-ink-secondary cursor-pointer">
              <input
                type="checkbox"
                checked={form.docente_resuelve_justificaciones}
                onChange={(e) => setForm({ ...form, docente_resuelve_justificaciones: e.target.checked })}
                className="rounded border-line bg-surface text-primary-600 focus:ring-primary-500"
              />
              Los docentes pueden aprobar o rechazar justificaciones de sus secciones
            </label>
          </Seccion>
          <div className="flex justify-end">
            <button type="submit" className="btn-primary" disabled={guardando}>
              {guardando ? 'Guardando…' : 'Guardar configuración'}
            </button>
          </div>
        </form>
      )}
    </div>
  )
}
