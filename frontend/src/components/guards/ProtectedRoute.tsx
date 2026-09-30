import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../../hooks/useAuth'
import FullScreenLoader from '../common/FullScreenLoader'

/**
 * Permite el paso solo a usuarios autenticados. Mientras se intenta restaurar
 * la sesión (refresh silencioso) muestra un loader; si no hay sesión, redirige
 * a /login recordando la ruta solicitada.
 */
export default function ProtectedRoute() {
  const { status } = useAuth()
  const location = useLocation()

  if (status === 'loading') {
    return <FullScreenLoader mensaje="Verificando sesión…" />
  }
  if (status === 'unauthenticated') {
    return <Navigate to="/login" replace state={{ from: location }} />
  }
  return <Outlet />
}
