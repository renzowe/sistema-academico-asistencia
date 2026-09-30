import { createContext } from 'react'
import type { UsuarioMe } from '../types/auth.types'

export type AuthStatus = 'loading' | 'authenticated' | 'unauthenticated'

export interface AuthContextValue {
  status: AuthStatus
  user: UsuarioMe | null
  /**
   * true si la última sesión terminó con un logout explícito. En ese caso el
   * siguiente login ignora la ruta previa (state.from) y va al inicio del rol.
   */
  cierreExplicito: boolean
  login: (email: string, password: string) => Promise<UsuarioMe>
  logout: () => Promise<void>
}

/** Contexto de sesión; el valor lo provee <AuthProvider> (AuthContext.tsx). */
export const AuthContext = createContext<AuthContextValue | null>(null)
