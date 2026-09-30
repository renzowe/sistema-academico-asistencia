import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { authService } from '../services/auth.service'
import { onSessionExpired, tokenStore } from '../services/tokenStore'
import type { UsuarioMe } from '../types/auth.types'
import { AuthContext, type AuthStatus } from './authContextValue'

/**
 * Mantiene la sesión SOLO en memoria: el usuario en el estado de React y el
 * access token en tokenStore. Al montar intenta restaurar la sesión con la
 * cookie HttpOnly (/auth/refresh) sin usar localStorage ni sessionStorage.
 */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>('loading')
  const [user, setUser] = useState<UsuarioMe | null>(null)
  const [cierreExplicito, setCierreExplicito] = useState(false)

  const limpiarSesion = useCallback(() => {
    tokenStore.clear()
    setUser(null)
    setStatus('unauthenticated')
  }, [])

  // Restauración silenciosa de la sesión al iniciar la aplicación
  useEffect(() => {
    let cancelado = false
    ;(async () => {
      try {
        await authService.refresh()
        const perfil = await authService.me()
        if (!cancelado) {
          setUser(perfil)
          setStatus('authenticated')
        }
      } catch {
        if (!cancelado) limpiarSesion()
      }
    })()
    return () => {
      cancelado = true
    }
  }, [limpiarSesion])

  // Si el interceptor no logra renovar el token, se cierra la sesión local;
  // ProtectedRoute redirige entonces a /login.
  useEffect(() => {
    onSessionExpired(limpiarSesion)
    return () => onSessionExpired(null)
  }, [limpiarSesion])

  const login = useCallback(async (email: string, password: string) => {
    await authService.login({ email, password })
    const perfil = await authService.me()
    setUser(perfil)
    setStatus('authenticated')
    setCierreExplicito(false)
    return perfil
  }, [])

  const logout = useCallback(async () => {
    try {
      await authService.logout()
    } finally {
      // Se marca en el mismo render en que se limpia la sesión, para que la
      // ruta que ProtectedRoute guarda al redirigir no se reutilice tras el login.
      setCierreExplicito(true)
      limpiarSesion()
    }
  }, [limpiarSesion])

  const value = useMemo(
    () => ({ status, user, cierreExplicito, login, logout }),
    [status, user, cierreExplicito, login, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
