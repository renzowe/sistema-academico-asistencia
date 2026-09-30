import { AlertTriangle, CheckCircle2, Info, X, XCircle, type LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

export type TonoAlerta = 'info' | 'exito' | 'advertencia' | 'peligro'

const ESTILOS: Record<TonoAlerta, { caja: string; icono: string; Icono: LucideIcon }> = {
  info: { caja: 'border-sky-200 bg-sky-50 text-sky-800', icono: 'text-sky-600', Icono: Info },
  exito: { caja: 'border-emerald-200 bg-emerald-50 text-emerald-800', icono: 'text-emerald-600', Icono: CheckCircle2 },
  advertencia: { caja: 'border-amber-200 bg-amber-50 text-amber-800', icono: 'text-amber-600', Icono: AlertTriangle },
  peligro: { caja: 'border-red-200 bg-red-50 text-red-800', icono: 'text-red-600', Icono: XCircle },
}

interface Props {
  tono?: TonoAlerta
  titulo?: string
  children: ReactNode
  /** Si se indica, muestra el botón para descartar la alerta */
  onCerrar?: () => void
  className?: string
  /** Por defecto: "alert" para peligro, "status" para el resto */
  role?: 'alert' | 'status'
}

/** Mensaje en línea: icono + texto (el color nunca va solo). */
export default function Alert({ tono = 'info', titulo, children, onCerrar, className = '', role }: Props) {
  const { caja, icono, Icono } = ESTILOS[tono]
  return (
    <div
      role={role ?? (tono === 'peligro' ? 'alert' : 'status')}
      className={`flex items-start gap-3 rounded-lg border px-3.5 py-3 text-sm ${caja} ${className}`}
    >
      <Icono className={`mt-0.5 h-4 w-4 shrink-0 ${icono}`} aria-hidden="true" />
      <div className="min-w-0 flex-1">
        {titulo && <p className="font-medium">{titulo}</p>}
        <div className={titulo ? 'mt-0.5 opacity-90' : ''}>{children}</div>
      </div>
      {onCerrar && (
        <button
          type="button"
          onClick={onCerrar}
          className="-m-1 rounded-md p-1 opacity-70 transition-opacity hover:opacity-100"
          aria-label="Cerrar aviso"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      )}
    </div>
  )
}
