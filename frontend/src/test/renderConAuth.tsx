import { render } from '@testing-library/react'
import { useState } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { vi } from 'vitest'
import { AppRoutes } from '../App'
import { AuthContext, type AuthContextValue, type AuthStatus } from '../context/authContextValue'
import type { UsuarioMe } from '../types/auth.types'
import type { RolUsuario } from '../types/user.types'

export function usuarioDePrueba(rol: RolUsuario): UsuarioMe {
  return {
    id: 'u-1',
    institucion_id: rol === 'SUPERADMIN' ? null : 'i-1',
    email: 'persona@prueba.com',
    nombres: 'Ana',
    apellidos: 'Pérez',
    tipo_documento: null,
    numero_documento: null,
    rol,
    esta_activo: true,
    estado_cuenta: 'ACTIVADA',
    activado_at: '2026-01-01T00:00:00Z',
    invitacion_expira_en: null,
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
    institucion:
      rol === 'SUPERADMIN' ? null : { id: 'i-1', nombre: 'SICAV1', slug: 'sicav1', logo_url: null },
  }
}

interface EstadoInicial {
  status?: AuthStatus
  user?: UsuarioMe | null
  login?: AuthContextValue['login']
}

/**
 * Renderiza el árbol de rutas real con un AuthContext simulado. El logout
 * simulado limpia el estado igual que el AuthProvider real.
 */
export function renderConAuth(ruta: string, inicial: EstadoInicial = {}) {
  const logout = vi.fn()
  const login = inicial.login ?? vi.fn()

  function ProveedorSimulado({ children }: { children: React.ReactNode }) {
    const [status, setStatus] = useState<AuthStatus>(inicial.status ?? 'unauthenticated')
    const [user, setUser] = useState<UsuarioMe | null>(inicial.user ?? null)
    const [cierreExplicito, setCierreExplicito] = useState(false)
    logout.mockImplementation(async () => {
      setCierreExplicito(true)
      setUser(null)
      setStatus('unauthenticated')
    })
    const loginConEstado: AuthContextValue['login'] = async (email, password) => {
      const perfil = await login(email, password)
      setUser(perfil)
      setStatus('authenticated')
      setCierreExplicito(false)
      return perfil
    }
    return (
      <AuthContext.Provider
        value={{ status, user, cierreExplicito, login: loginConEstado, logout }}
      >
        {children}
      </AuthContext.Provider>
    )
  }

  render(
    <ProveedorSimulado>
      <MemoryRouter initialEntries={[ruta]}>
        <AppRoutes />
      </MemoryRouter>
    </ProveedorSimulado>,
  )
  return { login, logout }
}
