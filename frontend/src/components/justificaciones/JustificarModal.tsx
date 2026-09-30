import { useState, type FormEvent } from 'react'
import { mensajeDeError } from '../../services/api'
import { justificacionesService } from '../../services/justificaciones.service'
import type { MiAsistencia } from '../../types/justificacion.types'
import { claseInput } from '../../utils/estilos'
import { formatearFecha } from '../../utils/fechas'
import { AlertaError, Campo } from '../common/FormField'
import Modal from '../common/Modal'

const MOTIVO_MIN = 10
const MAX_MB = 5
const TIPOS_ACEPTADOS = ['application/pdf', 'image/jpeg', 'image/png', 'image/webp']

interface Props {
  asistencia: MiAsistencia
  onCerrar: () => void
  onEnviada: () => void
}

/** Solicitud de justificación: motivo y comprobante opcional (PDF o imagen). */
export default function JustificarModal({ asistencia, onCerrar, onEnviada }: Props) {
  const [motivo, setMotivo] = useState('')
  const [archivo, setArchivo] = useState<File | null>(null)
  const [errores, setErrores] = useState<{ motivo?: string; archivo?: string }>({})
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null)
  const [enviando, setEnviando] = useState(false)

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    const nuevos = {
      motivo:
        motivo.trim().length < MOTIVO_MIN ? `Describe el motivo con al menos ${MOTIVO_MIN} caracteres.` : undefined,
      archivo: !archivo
        ? undefined
        : !TIPOS_ACEPTADOS.includes(archivo.type)
          ? 'Adjunta un PDF o una imagen JPG, PNG o WEBP.'
          : archivo.size > MAX_MB * 1024 * 1024
            ? `El archivo supera ${MAX_MB} MB.`
            : undefined,
    }
    setErrores(nuevos)
    setErrorGeneral(null)
    if (nuevos.motivo || nuevos.archivo) return

    setEnviando(true)
    try {
      await justificacionesService.justificar(asistencia.registro_id, motivo.trim(), archivo)
      onEnviada()
    } catch (err) {
      setErrorGeneral(mensajeDeError(err, 'No se pudo enviar la justificación.'))
      setEnviando(false)
    }
  }

  return (
    <Modal abierto titulo="Solicitar justificación" onCerrar={onCerrar}>
      <form onSubmit={onSubmit} noValidate className="space-y-5" aria-label="Solicitar justificación">
        <p className="text-sm text-ink-secondary">
          {asistencia.curso.nombre} · Sección {asistencia.seccion_codigo} · {formatearFecha(asistencia.fecha_clase)}
          {asistencia.plazo_hasta && (
            <span className="block text-xs text-ink-muted mt-1">
              Puedes solicitarla hasta el {formatearFecha(asistencia.plazo_hasta)}.
            </span>
          )}
        </p>
        <AlertaError mensaje={errorGeneral} />
        <Campo id="just-motivo" etiqueta="Motivo" error={errores.motivo}>
          <textarea
            id="just-motivo"
            rows={4}
            maxLength={2000}
            value={motivo}
            onChange={(e) => setMotivo(e.target.value)}
            className={claseInput(Boolean(errores.motivo))}
            placeholder="Explica por qué no pudiste asistir o llegaste tarde"
          />
        </Campo>
        <Campo
          id="just-archivo"
          etiqueta="Comprobante (opcional)"
          error={errores.archivo}
          ayuda={`PDF o imagen JPG, PNG o WEBP, hasta ${MAX_MB} MB.`}
        >
          <input
            id="just-archivo"
            type="file"
            accept="application/pdf,image/jpeg,image/png,image/webp"
            onChange={(e) => setArchivo(e.target.files?.[0] ?? null)}
            className="block w-full text-sm text-ink-secondary file:mr-3 file:cursor-pointer file:rounded-lg file:border file:border-line-strong file:bg-surface file:px-3 file:py-1.5 file:text-sm file:font-medium file:text-ink-secondary hover:file:bg-surface-muted"
          />
        </Campo>
        <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-3">
          <button type="button" onClick={onCerrar} className="btn-secondary">Cancelar</button>
          <button type="submit" disabled={enviando} className="btn-primary">
            {enviando ? 'Enviando…' : 'Enviar solicitud'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
