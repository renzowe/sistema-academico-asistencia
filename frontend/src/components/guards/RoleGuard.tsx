import { Outlet } from 'react-router-dom'
import { useAuth } from '../../hooks/useAuth'
import AccessDeniedPage from '../../pages/errors/AccessDeniedPage'
import type { RolUsuario } from '../../types/user.types'

/**
 * Restringe un grupo de rutas a ciertos roles. Debe ir dentro de ProtectedRoute.
 * Si el rol no está autorizado muestra la pantalla de acceso denegado (403).
 * Es solo una ayuda de navegación: la autorización real la aplica el backend.
 */
export default function RoleGuard({ roles }: { roles: RolUsuario[] }) {
  const { user } = useAuth()

  if (!user || !roles.includes(user.rol)) {
    return <AccessDeniedPage />
  }
  return <Outlet />
}
