import axios from 'axios'
import { X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import QRCode from 'react-qr-code'
import { mensajeDeError } from '../../services/api'
import { qrService } from '../../services/qr.service'
import type { QRToken } from '../../types/qr.types'

// Se pide el siguiente código un poco antes de que venza el actual, para no dejar huecos
const ANTICIPO_MS = 1000

interface Props {
  sesionId: string
  titulo: string
  onCerrar: () => void
  /** Se invoca en cada rotación (útil para refrescar la lista de asistencia) */
  onRotacion?: () => void
}

/**
 * Proyección a pantalla completa del QR dinámico. El token se renueva
 * automáticamente al terminar su vigencia; una barra muestra el tiempo restante.
 */
export default function QRDisplayModal({ sesionId, titulo, onCerrar, onRotacion }: Props) {
  const [qr, setQr] = useState<QRToken | null>(null)
  const [error, setError] = useState<string | null>(null)
  // Callback en una ref: el temporizador no se reinicia si el padre cambia la función
  const onRotacionRef = useRef(onRotacion)
  useEffect(() => {
    onRotacionRef.current = onRotacion
  }, [onRotacion])

  useEffect(() => {
    let cancelado = false
    let temporizador: ReturnType<typeof setTimeout> | undefined

    const renovar = async () => {
      try {
        const nuevo = await qrService.token(sesionId)
        if (cancelado) return
        setQr(nuevo)
        setError(null)
        onRotacionRef.current?.()
        temporizador = setTimeout(renovar, Math.max(1000, nuevo.vigencia_segundos * 1000 - ANTICIPO_MS))
      } catch (e) {
        if (cancelado) return
        setError(mensajeDeError(e, 'No se pudo generar el código QR.'))
        // Con la sesión cerrada (409) no tiene sentido reintentar
        const status = axios.isAxiosError(e) ? e.response?.status : undefined
        if (status !== 409 && status !== 404) temporizador = setTimeout(renovar, 3000)
      }
    }
    renovar()
    return () => {
      cancelado = true
      clearTimeout(temporizador)
    }
  }, [sesionId])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onCerrar()
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [onCerrar])

  // Portal a <body>: la vista a pantalla completa no hereda márgenes ni capas de la página
  return createPortal(
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Código QR de asistencia"
      className="fixed inset-0 z-50 flex flex-col items-center justify-center gap-6 bg-canvas p-4 animate-fade-in sm:p-8"
    >
      <button
        type="button"
        onClick={onCerrar}
        className="btn-secondary absolute right-4 top-4 px-3 py-1.5"
      >
        <X className="h-4 w-4" aria-hidden="true" />
        Cerrar
      </button>

      <div className="text-center">
        <h2 className="text-xl font-semibold text-ink sm:text-3xl">{titulo}</h2>
        <p className="mt-1 text-sm text-ink-muted sm:text-lg">
          Escanea el código desde «Marcar asistencia» en tu celular
        </p>
      </div>

      {error ? (
        <p role="alert" className="max-w-md text-center rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-red-700">
          {error}
        </p>
      ) : !qr ? (
        <p className="text-ink-muted">Generando código…</p>
      ) : (
        <>
          {/* Fondo blanco y margen: los lectores necesitan contraste y zona de silencio */}
          <div className="aspect-square w-[min(80vw,65vh)] rounded-2xl border border-line bg-white p-4 shadow-pop sm:p-6">
            <QRCode
              value={qr.token}
              size={512}
              level="M"
              title="Código QR de asistencia"
              style={{ width: '100%', height: '100%' }}
            />
          </div>
          <div className="w-[min(80vw,65vh)] space-y-2">
            <div className="h-2 rounded-full bg-surface-subtle overflow-hidden" aria-hidden="true">
              <div
                key={qr.token}
                className="barra-vigencia h-full bg-primary-500 origin-left"
                style={{ animation: `vaciar-barra ${qr.vigencia_segundos}s linear forwards` }}
              />
            </div>
            <p className="text-center text-sm text-ink-muted">
              El código cambia cada {qr.vigencia_segundos} segundos
            </p>
          </div>
        </>
      )}
    </div>,
    document.body,
  )
}
