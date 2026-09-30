/**
 * Contratos de autenticación con el backend (app/api/v1/endpoints/auth.py).
 *
 * - El access token llega en el cuerpo y se guarda SOLO en memoria (AuthContext).
 *   Prohibido persistirlo en localStorage/sessionStorage.
 * - El refresh token viaja únicamente en la cookie HttpOnly `refresh_token`;
 *   JavaScript nunca lo lee, por eso no aparece en estos tipos.
 */
import type { RolUsuario, Usuario } from './user.types'

/** POST /api/v1/auth/login */
export interface LoginRequest {
  email: string
  password: string
}

/** Respuesta de POST /auth/login y POST /auth/refresh */
export interface TokenResponse {
  access_token: string
  token_type: 'bearer'
  /** Vigencia del access token en segundos */
  expires_in: number
}

export interface InstitucionResumen {
  id: string
  nombre: string
  slug: string
  logo_url: string | null
}

/** Respuesta de GET /api/v1/auth/me */
export interface UsuarioMe extends Usuario {
  institucion: InstitucionResumen | null
}

/** Claims del access token (JWT firmado por el backend) */
export interface AccessTokenClaims {
  sub: string
  role: RolUsuario
  institucion_id: string | null
  type: 'access'
  iat: number
  exp: number
}

/** Formato de error de FastAPI ({"detail": "..."}) */
export interface ApiError {
  detail: string
}

/** Datos mínimos de un enlace de activación/recuperación (POST /auth/verificar-token). */
export interface EnlaceInfo {
  tipo: 'INVITACION' | 'RECUPERACION'
  nombres: string
  /** Enmascarado: a***@dominio */
  email: string
  institucion: string | null
  expira_en: string
}
