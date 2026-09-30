import { useState, type ReactNode } from 'react'
import { mensajeDeError } from '../../services/api'
import { AlertaError } from './FormField'
import Modal, { AccionesModal } from './Modal'

interface Props {
  abierto: boolean
  titulo: string
  children: ReactNode
  textoConfirmar: string
  /** Acción a ejecutar; si falla, el error se muestra dentro del diálogo */
  onConfirmar: () => Promise<void>
  onCerrar: () => void
  /** Acción destructiva (eliminar, desactivar): botón en rojo */
  peligro?: boolean
}

/** Diálogo de confirmación para acciones destructivas o sensibles. */
export default function ConfirmarModal({ abierto, titulo, children, textoConfirmar, onConfirmar, onCerrar, peligro = false }: Props) {
  const [procesando, setProcesando] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const cerrar = () => {
    setError(null)
    onCerrar()
  }

  const confirmar = async () => {
    setProcesando(true)
    setError(null)
    try {
      await onConfirmar()
    } catch (e) {
      setError(mensajeDeError(e, 'No se pudo completar la acción.'))
    } finally {
      setProcesando(false)
    }
  }

  return (
    <Modal abierto={abierto} titulo={titulo} onCerrar={cerrar} ancho="max-w-md">
      <div className="space-y-5">
        <div className="text-sm leading-relaxed text-ink-secondary">{children}</div>
        <AlertaError mensaje={error} />
        <AccionesModal>
          <button type="button" className="btn-secondary" onClick={cerrar}>
            Cancelar
          </button>
          <button type="button" className={peligro ? 'btn-danger' : 'btn-primary'} disabled={procesando} onClick={confirmar}>
            {procesando ? 'Procesando…' : textoConfirmar}
          </button>
        </AccionesModal>
      </div>
    </Modal>
  )
}
