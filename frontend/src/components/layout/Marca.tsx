import { GraduationCap } from 'lucide-react'

/** Logotipo del producto: isotipo + nombre. */
export default function Marca({ compacta = false }: { compacta?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-primary-600 text-white shadow-sm">
        <GraduationCap className="h-[18px] w-[18px]" aria-hidden="true" />
      </span>
      {!compacta && (
        <span className="min-w-0 leading-tight">
          <span className="block truncate text-sm font-semibold text-ink">Sistema Académico</span>
          <span className="block truncate text-xs text-ink-muted">Control de asistencia</span>
        </span>
      )}
    </div>
  )
}
