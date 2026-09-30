import type { ReactNode } from 'react'
import Alert from '../ui/Alert'

/** Etiqueta + control + mensaje de error (o ayuda) de un campo de formulario. */
export function Campo({
  id,
  etiqueta,
  error,
  ayuda,
  children,
}: {
  id: string
  etiqueta: string
  error?: string
  ayuda?: string
  children: ReactNode
}) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block text-sm font-medium text-ink-secondary">
        {etiqueta}
      </label>
      {children}
      {error ? (
        <p className="text-xs font-medium text-red-600">{error}</p>
      ) : (
        ayuda && <p className="text-xs text-ink-muted">{ayuda}</p>
      )}
    </div>
  )
}

/** Grupo de campos con título (dentro de formularios largos). */
export function Seccion({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <fieldset className="min-w-0 space-y-3">
      <legend className="mb-4 w-full border-b border-line pb-2 text-sm font-semibold text-ink">{titulo}</legend>
      {children}
    </fieldset>
  )
}

/** Error general de un formulario o una carga (se anuncia como alerta). */
export function AlertaError({ mensaje }: { mensaje: string | null }) {
  if (!mensaje) return null
  return <Alert tono="peligro">{mensaje}</Alert>
}
