import { ShieldAlert } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useAuth } from '../../hooks/useAuth'
import { RUTA_INICIO_POR_ROL } from '../../utils/roles'

export default function AccessDeniedPage() {
  const { user } = useAuth()
  const inicio = user ? RUTA_INICIO_POR_ROL[user.rol] : '/login'

  return (
    <div className="flex min-h-[60vh] items-center justify-center p-6">
      <div className="card max-w-md p-8 text-center animate-fade-in">
        <span className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-red-50 text-red-600" aria-hidden="true">
          <ShieldAlert className="h-6 w-6" />
        </span>
        <p className="text-sm font-semibold tabular-nums text-red-600">403</p>
        <h1 className="mt-1 text-xl font-semibold text-ink">Acceso denegado</h1>
        <p className="mb-6 mt-2 text-sm text-ink-muted">No tienes permisos para acceder a esta sección.</p>
        <Link to={inicio} className="btn-primary">
          Volver a mi inicio
        </Link>
      </div>
    </div>
  )
}
