import { CheckCircle2, ScanLine, XCircle } from 'lucide-react'
import { Html5Qrcode } from 'html5-qrcode'
import { useEffect, useRef, useState } from 'react'
import { ErrorGeolocalizacion, useGeolocation, type Posicion } from '../../hooks/useGeolocation'
import { mensajeDeError } from '../../services/api'
import { qrService } from '../../services/qr.service'
import type { MarcarQRResultado } from '../../types/qr.types'
import { modoGeoDelToken } from '../../utils/qr'

const ID_LECTOR = 'lector-qr'
const CAMARA_TRASERA = /back|rear|trasera|posterior|environment/i

interface Camara {
  id: string
  label: string
}

type Fase =
  | { tipo: 'inicio' }
  | { tipo: 'escaneando' }
  | { tipo: 'ubicando' }
  | { tipo: 'enviando' }
  | { tipo: 'exito'; resultado: MarcarQRResultado; sinUbicacion: boolean }
  | { tipo: 'error'; mensaje: string }

const ETIQUETA_ESTADO: Record<string, string> = {
  PRESENTE: 'Presente',
  TARDANZA: 'Tardanza',
  JUSTIFICADO: 'Justificado',
  AUSENTE: 'Ausente',
}

/** Registro de asistencia del estudiante escaneando el QR proyectado por el docente. */
export default function EscanearQRPage() {
  const [fase, setFase] = useState<Fase>({ tipo: 'inicio' })
  const [camaras, setCamaras] = useState<Camara[]>([])
  const [camaraId, setCamaraId] = useState('')
  const lector = useRef<Html5Qrcode | null>(null)
  const { solicitar: solicitarUbicacion } = useGeolocation()
  // Evita enviar dos veces el mismo escaneo (el lector puede notificar varios cuadros)
  const procesando = useRef(false)

  const detener = async () => {
    const actual = lector.current
    if (actual?.isScanning) {
      try {
        await actual.stop()
      } catch {
        // El lector ya estaba detenido
      }
    }
  }

  // Detener la cámara al salir de la página
  useEffect(() => {
    return () => {
      void detener()
    }
  }, [])

  const alLeer = async (texto: string) => {
    if (procesando.current) return
    procesando.current = true
    await detener()

    // La ubicación se pide solo si la sesión la usa, y solo en este instante
    const modo = modoGeoDelToken(texto)
    let ubicacion: Posicion | null = null
    if (modo !== 'DESACTIVADO') {
      setFase({ tipo: 'ubicando' })
      try {
        ubicacion = await solicitarUbicacion()
      } catch (e) {
        if (modo === 'OBLIGATORIO') {
          // Sin ubicación el backend rechazaría el marcado: se explica cómo resolverlo
          const detalle = e instanceof ErrorGeolocalizacion ? e.message : ''
          setFase({ tipo: 'error', mensaje: `Esta clase exige tu ubicación. ${detalle}`.trim() })
          return
        }
      }
    }

    setFase({ tipo: 'enviando' })
    try {
      const resultado = await qrService.marcar(texto, ubicacion)
      setFase({ tipo: 'exito', resultado, sinUbicacion: modo === 'OPCIONAL' && ubicacion === null })
    } catch (e) {
      setFase({ tipo: 'error', mensaje: mensajeDeError(e, 'No se pudo registrar la asistencia.') })
    }
  }

  const iniciar = async (idSolicitado?: string) => {
    procesando.current = false
    try {
      let id = idSolicitado
      if (!id) {
        // Pide permiso de cámara y elige la trasera por defecto
        const disponibles = await Html5Qrcode.getCameras()
        if (disponibles.length === 0) throw new Error('sin-camaras')
        setCamaras(disponibles)
        id = (disponibles.find((c) => CAMARA_TRASERA.test(c.label)) ?? disponibles[disponibles.length - 1]).id
      }
      setCamaraId(id)
      setFase({ tipo: 'escaneando' })
      await detener()
      lector.current ??= new Html5Qrcode(ID_LECTOR, { verbose: false })
      await lector.current.start(
        id,
        { fps: 10, qrbox: (ancho, alto) => ({ width: Math.floor(Math.min(ancho, alto) * 0.7), height: Math.floor(Math.min(ancho, alto) * 0.7) }) },
        (texto) => void alLeer(texto),
        () => {
          // Cuadros sin QR legible: se ignoran
        },
      )
    } catch {
      setFase({
        tipo: 'error',
        mensaje:
          'No se pudo acceder a la cámara. Revisa que el navegador tenga permiso para usarla e inténtalo de nuevo.',
      })
    }
  }

  return (
    <div className="max-w-md mx-auto space-y-5 animate-fade-in">
      <div>
        <h1 className="text-2xl text-ink">Marcar asistencia</h1>
        <p className="text-sm text-ink-muted mt-1">Escanea el código QR que proyecta tu docente.</p>
      </div>

      {camaras.length > 1 && fase.tipo === 'escaneando' && (
        <div>
          <label htmlFor="selector-camara" className="block text-sm font-medium text-ink-secondary mb-1.5">
            Cámara
          </label>
          <select
            id="selector-camara"
            value={camaraId}
            onChange={(e) => void iniciar(e.target.value)}
            className="w-full rounded-xl bg-surface border border-line px-3.5 py-2.5 text-sm text-ink focus:outline-none focus:ring-2 focus:ring-primary-500"
          >
            {camaras.map((c, i) => (
              <option key={c.id} value={c.id}>
                {c.label || `Cámara ${i + 1}`}
              </option>
            ))}
          </select>
        </div>
      )}

      {/* Contenedor del lector: html5-qrcode inserta aquí el video y el recuadro de enfoque */}
      <div
        className={`relative overflow-hidden rounded-2xl border border-line bg-black aspect-square ${
          fase.tipo === 'escaneando' ? '' : 'hidden'
        }`}
      >
        <div id={ID_LECTOR} className="w-full h-full" aria-label="Vista de la cámara" />
      </div>

      {fase.tipo === 'escaneando' && (
        <p className="text-center text-sm text-ink-muted">Centra el código dentro del recuadro…</p>
      )}

      {fase.tipo === 'inicio' && (
        <div className="card space-y-4 text-center">
          <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-primary-50 text-primary-600" aria-hidden="true">
            <ScanLine className="h-6 w-6" />
          </span>
          <p className="text-sm text-ink-secondary">
            Se pedirá permiso para usar la cámara de tu dispositivo.
          </p>
          <button type="button" className="btn-primary w-full" onClick={() => void iniciar()}>
            Activar cámara
          </button>
        </div>
      )}

      {fase.tipo === 'ubicando' && (
        <p role="status" className="card text-center text-ink-secondary">
          Obteniendo tu ubicación… Si el navegador lo pide, permite el acceso.
        </p>
      )}
      {fase.tipo === 'enviando' && <p className="card text-center text-ink-secondary">Registrando asistencia…</p>}

      {fase.tipo === 'exito' && (
        <div role="status" className="card space-y-3 border-emerald-200 text-center">
          <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-50 text-emerald-600" aria-hidden="true">
            <CheckCircle2 className="h-6 w-6" />
          </span>
          <p className="text-lg font-semibold text-ink">
            {fase.resultado.ya_registrado ? 'Tu asistencia ya estaba registrada' : 'Asistencia registrada'}
          </p>
          <p className="text-sm text-ink-secondary">
            {fase.resultado.curso.nombre} · Sección {fase.resultado.seccion_codigo}
          </p>
          <p className="text-sm">
            Estado:{' '}
            <strong className={fase.resultado.estado === 'TARDANZA' ? 'text-amber-700' : 'text-emerald-700'}>
              {ETIQUETA_ESTADO[fase.resultado.estado] ?? fase.resultado.estado}
            </strong>
          </p>
          {fase.resultado.es_valido_geo === true && (
            <p className="text-xs text-ink-muted">Ubicación verificada dentro del aula.</p>
          )}
          {fase.resultado.es_valido_geo === false && (
            <p className="text-xs text-amber-700">
              Tu ubicación quedó fuera del rango del aula ({Math.round(fase.resultado.distancia_metros ?? 0)} m); el
              docente podrá verlo.
            </p>
          )}
          {fase.sinUbicacion && (
            <p className="text-xs text-ink-muted">Se registró sin ubicación porque no se pudo obtener.</p>
          )}
        </div>
      )}

      {fase.tipo === 'error' && (
        <div role="alert" className="card space-y-3 border-red-200 text-center">
          <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-red-50 text-red-600" aria-hidden="true">
            <XCircle className="h-6 w-6" />
          </span>
          <p className="font-medium text-red-700">{fase.mensaje}</p>
          <button type="button" className="btn-primary w-full" onClick={() => void iniciar(camaraId || undefined)}>
            Escanear de nuevo
          </button>
        </div>
      )}

      {fase.tipo === 'exito' && (
        <button type="button" className="btn-secondary w-full" onClick={() => void iniciar(camaraId || undefined)}>
          Escanear otro código
        </button>
      )}
    </div>
  )
}
