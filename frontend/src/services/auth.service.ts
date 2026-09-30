import type { EnlaceInfo, LoginRequest, TokenResponse, UsuarioMe } from '../types/auth.types'
import api, { AUTH_PREFIX, refreshAccessToken } from './api'
import { tokenStore } from './tokenStore'

export const authService = {
  /** Inicia sesión: guarda el access token en memoria; la cookie la fija el backend. */
  async login(credenciales: LoginRequest): Promise<void> {
    const { data } = await api.post<TokenResponse>(`${AUTH_PREFIX}/login`, credenciales)
    tokenStore.set(data.access_token)
  },

  /** Renueva el access token con la cookie HttpOnly (compartido con el interceptor). */
  refresh(): Promise<string> {
    return refreshAccessToken()
  },

  async me(): Promise<UsuarioMe> {
    const { data } = await api.get<UsuarioMe>(`${AUTH_PREFIX}/me`)
    return data
  },

  // --- Activación de cuenta y recuperación de contraseña (enlaces por correo) ---

  /** Valida el enlace sin consumirlo y devuelve a quién pertenece (correo enmascarado). */
  async verificarToken(token: string): Promise<EnlaceInfo> {
    const { data } = await api.post<EnlaceInfo>(`${AUTH_PREFIX}/verificar-token`, { token })
    return data
  },

  async activarCuenta(token: string, password: string): Promise<string> {
    const { data } = await api.post<{ detail: string }>(`${AUTH_PREFIX}/activar`, { token, password })
    return data.detail
  },

  /** Siempre responde el mismo mensaje genérico (exista o no el correo). */
  async olvidePassword(email: string): Promise<string> {
    const { data } = await api.post<{ detail: string }>(`${AUTH_PREFIX}/olvide-password`, { email })
    return data.detail
  },

  async restablecerPassword(token: string, password: string): Promise<string> {
    const { data } = await api.post<{ detail: string }>(`${AUTH_PREFIX}/restablecer-password`, { token, password })
    return data.detail
  },

  /** Revoca el refresh token en el backend y limpia la memoria aunque la llamada falle. */
  async logout(): Promise<void> {
    try {
      await api.post(`${AUTH_PREFIX}/logout`)
    } finally {
      tokenStore.clear()
    }
  },
}
