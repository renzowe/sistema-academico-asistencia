import { Loader2 } from 'lucide-react'

export default function FullScreenLoader({ mensaje = 'Cargando…' }: { mensaje?: string }) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-3 bg-canvas" role="status">
      <Loader2 className="h-6 w-6 animate-spin text-primary-600" aria-hidden="true" />
      <p className="text-sm text-ink-muted">{mensaje}</p>
    </div>
  )
}
