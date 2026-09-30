import { Compass } from 'lucide-react'
import { Link } from 'react-router-dom'

export default function NotFoundPage() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-canvas p-6">
      <div className="card max-w-md p-8 text-center animate-fade-in">
        <span className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-primary-50 text-primary-600" aria-hidden="true">
          <Compass className="h-6 w-6" />
        </span>
        <p className="text-sm font-semibold tabular-nums text-primary-600">404</p>
        <h1 className="mt-1 text-xl font-semibold text-ink">Página no encontrada</h1>
        <p className="mb-6 mt-2 text-sm text-ink-muted">La ruta que buscas no existe.</p>
        <Link to="/" className="btn-primary">
          Ir al inicio
        </Link>
      </div>
    </div>
  )
}
