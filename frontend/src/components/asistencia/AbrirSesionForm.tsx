import { useState, type FormEvent } from 'react'
import { useGeolocation } from '../../hooks/useGeolocation'
import type { AbrirSesionPayload } from '../../types/asistencia.types'
import type { ModoGeo } from '../../types/user.types'
import { claseInput } from '../../utils/estilos'
import { AlertaError, Campo } from '../common/FormField'

const MODOS: { valor: ModoGeo | ''; etiqueta: string; ayuda: string }[] = [
  { valor: '', etiqueta: 'Según la institución', ayuda: 'Se aplica la política configurada por la institución.' },
  { valor: 'DESACTIVADO', etiqueta: 'Desactivada', ayuda: 'No se pide ubicación al estudiante.' },
  { valor: 'OPCIONAL', etiqueta: 'Opcional', ayuda: 'Se pide ubicación y se registra la distancia, pero no bloquea.' },
  { valor: 'OBLIGATORIO', etiqueta: 'Obligatoria', ayuda: 'Solo se registra si el estudiante está dentro del radio.' },
]

interface Props {
  procesando: boolean
  onAbrir: (opciones: AbrirSesionPayload) => void
}

/** Apertura de la sesión con la geocerca (modalidad, punto del aula y radio). */
export default function AbrirSesionForm({ procesando, onAbrir }: Props) {
  const [modo, setModo] = useState<ModoGeo | ''>('')
  const [latitud, setLatitud] = useState('')
  const [longitud, setLongitud] = useState('')
  const [radio, setRadio] = useState('')
  const [errores, setErrores] = useState<Record<string, string | undefined>>({})
  const geo = useGeolocation()

  const usaGeocerca = modo === 'OPCIONAL' || modo === 'OBLIGATORIO'

  const usarMiUbicacion = async () => {
    try {
      const p = await geo.solicitar()
      setLatitud(p.latitud.toFixed(6))
      setLongitud(p.longitud.toFixed(6))
    } catch {
      // El mensaje ya queda en geo.error
    }
  }

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    const opciones: AbrirSesionPayload = {}
    if (modo) opciones.modo_geo = modo
    if (usaGeocerca) {
      const lat = latitud.trim() === '' ? null : Number(latitud)
      const lon = longitud.trim() === '' ? null : Number(longitud)
      const rad = radio.trim() === '' ? null : Number(radio)
      const nuevos = {
        latitud: lat !== null && (Number.isNaN(lat) || lat < -90 || lat > 90) ? 'Entre -90 y 90.' : undefined,
        longitud: lon !== null && (Number.isNaN(lon) || lon < -180 || lon > 180) ? 'Entre -180 y 180.' : undefined,
        coordenadas: (lat === null) !== (lon === null) ? 'Indica latitud y longitud juntas, o ninguna.' : undefined,
        radio: rad !== null && (!Number.isInteger(rad) || rad < 1 || rad > 5000) ? 'Entero entre 1 y 5000.' : undefined,
      }
      setErrores(nuevos)
      if (Object.values(nuevos).some(Boolean)) return
      if (lat !== null && lon !== null) {
        opciones.latitud_aula = lat
        opciones.longitud_aula = lon
      }
      if (rad !== null) opciones.radio_permitido_metros = rad
    }
    onAbrir(opciones)
  }

  return (
    <form onSubmit={onSubmit} noValidate aria-label="Abrir sesión de clase" className="card space-y-5">
      <div>
        <h2 className="text-ink">No hay una sesión abierta</h2>
        <p className="text-sm text-ink-muted">
          Al abrirla se carga la lista de estudiantes matriculados para tomar asistencia.
        </p>
      </div>

      <Campo id="ses-modo-geo" etiqueta="Geolocalización" ayuda={MODOS.find((m) => m.valor === modo)?.ayuda}>
        <select id="ses-modo-geo" value={modo} onChange={(e) => setModo(e.target.value as ModoGeo | '')} className={claseInput(false)}>
          {MODOS.map((m) => (
            <option key={m.valor} value={m.valor}>{m.etiqueta}</option>
          ))}
        </select>
      </Campo>

      {usaGeocerca && (
        <fieldset className="space-y-3">
          <legend className="text-sm font-semibold text-ink-secondary">Punto de referencia del aula</legend>
          <p className="text-xs text-ink-muted">
            Si lo dejas vacío se usan las coordenadas registradas en el horario de la sección.
          </p>
          <button type="button" className="btn-secondary px-3 py-1.5 text-xs" onClick={usarMiUbicacion} disabled={geo.estado === 'cargando'}>
            {geo.estado === 'cargando' ? 'Obteniendo ubicación…' : 'Usar mi ubicación actual'}
          </button>
          <AlertaError mensaje={geo.error} />
          {geo.estado === 'listo' && geo.posicion && (
            <p className="text-xs text-ink-muted">
              Precisión aproximada del dispositivo: ±{Math.round(geo.posicion.precision_metros)} m
            </p>
          )}
          <div className="grid gap-4 sm:grid-cols-3">
            <Campo id="ses-lat" etiqueta="Latitud" error={errores.latitud ?? errores.coordenadas}>
              <input id="ses-lat" inputMode="decimal" value={latitud} onChange={(e) => setLatitud(e.target.value)} className={claseInput(Boolean(errores.latitud ?? errores.coordenadas))} placeholder="-12.056100" />
            </Campo>
            <Campo id="ses-lon" etiqueta="Longitud" error={errores.longitud}>
              <input id="ses-lon" inputMode="decimal" value={longitud} onChange={(e) => setLongitud(e.target.value)} className={claseInput(Boolean(errores.longitud))} placeholder="-77.084400" />
            </Campo>
            <Campo id="ses-radio" etiqueta="Radio permitido (m)" error={errores.radio} ayuda="Vacío: el del horario o la institución.">
              <input id="ses-radio" inputMode="numeric" value={radio} onChange={(e) => setRadio(e.target.value)} className={claseInput(Boolean(errores.radio))} placeholder="50" />
            </Campo>
          </div>
        </fieldset>
      )}

      <button type="submit" className="btn-primary" disabled={procesando}>
        {procesando ? 'Abriendo…' : 'Abrir sesión de clase'}
      </button>
    </form>
  )
}
