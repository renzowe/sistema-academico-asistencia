import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios'
import type { TokenResponse } from '../types/auth.types'
import { notifySessionExpired, tokenStore } from './tokenStore'

const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'
export const AUTH_PREFIX = '/api/v1/auth'

/**
 * Instancia principal de Axios para el backend FastAPI.
 * withCredentials: true es obligatorio para que el navegador envíe la cookie
 * HttpOnly del refresh token (solo viaja a /api/v1/auth por su Path).
 */
const api = axios.create({
  baseURL: API_URL,
  withCredentials: true,
  headers: { 'Content-Type': 'application/json' },
  timeout: 15000,
})

/**
 * Cliente sin interceptores, usado exclusivamente para /auth/refresh:
 * evita que un 401 del propio refresh dispare otro refresh (bucle).
 */
export const refreshClient = axios.create({
  baseURL: API_URL,
  withCredentials: true,
  timeout: 15000,
})

// ─── Renovación del access token (single-flight + coordinación entre pestañas) ──

let refreshEnCurso: Promise<string> | null = null

async function solicitarRefresh(): Promise<string> {
  const { data } = await refreshClient.post<TokenResponse>(`${AUTH_PREFIX}/refresh`)
  tokenStore.set(data.access_token)
  return data.access_token
}

/**
 * Obtiene un nuevo access token usando la cookie HttpOnly.
 *
 * - Dentro de una pestaña: todas las peticiones que reciben 401 a la vez
 *   comparten la MISMA promesa (cola implícita), así se hace un solo refresh.
 * - Entre pestañas: el backend rota el refresh token en cada uso y trata la
 *   reutilización de un token rotado como posible robo (revoca la familia de
 *   la sesión). Como todas las pestañas comparten la cookie, se serializan los
 *   refresh con Web Locks para que cada uno use la cookie más reciente.
 */
export function refreshAccessToken(): Promise<string> {
  if (!refreshEnCurso) {
    const ejecutar = () => solicitarRefresh()
    const conBloqueo: Promise<string> =
      typeof navigator !== 'undefined' && navigator.locks
        ? new Promise<string>((resolve, reject) => {
            // El bloqueo se mantiene hasta que termina el refresh
            navigator.locks
              .request('auth-refresh', () => ejecutar().then(resolve, reject))
              .catch(reject)
          })
        : ejecutar()
    refreshEnCurso = conBloqueo.finally(() => {
      refreshEnCurso = null
    })
  }
  return refreshEnCurso
}

// ─── Interceptores ─────────────────────────────────────────────────────────────

api.interceptors.request.use((config) => {
  const token = tokenStore.get()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

type ConfigReintentable = InternalAxiosRequestConfig & { _reintentado?: boolean }

/** Endpoints cuyo 401 no significa "access token expirado". */
const RUTAS_SIN_REFRESH = [`${AUTH_PREFIX}/login`, `${AUTH_PREFIX}/refresh`, `${AUTH_PREFIX}/logout`]

/**
 * En las descargas (responseType: 'blob') el cuerpo de un error JSON llega como Blob:
 * se convierte a objeto para que mensajeDeError pueda leer su "detail".
 */
async function errorBlobAJson(error: AxiosError): Promise<void> {
  const datos = error.response?.data
  if (datos instanceof Blob && datos.type.includes('json')) {
    try {
      error.response!.data = JSON.parse(await datos.text())
    } catch {
      /* cuerpo no válido: se conserva el genérico */
    }
  }
}

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    await errorBlobAJson(error)
    const original = error.config as ConfigReintentable | undefined
    const esRutaAuth = RUTAS_SIN_REFRESH.some((ruta) => original?.url?.endsWith(ruta))

    if (error.response?.status !== 401 || !original || original._reintentado || esRutaAuth) {
      return Promise.reject(error)
    }

    original._reintentado = true
    try {
      const nuevoToken = await refreshAccessToken()
      original.headers.Authorization = `Bearer ${nuevoToken}`
      return api(original)
    } catch {
      // Cookie ausente, expirada o revocada: la sesión terminó
      tokenStore.clear()
      notifySessionExpired()
      return Promise.reject(error)
    }
  },
)

/** Extrae el mensaje de error del backend ({"detail": "..."}) o uno genérico. */
export function mensajeDeError(error: unknown, porDefecto = 'Ocurrió un error inesperado'): string {
  if (axios.isAxiosError(error)) {
    if (!error.response) return 'No se pudo conectar con el servidor. Verifica tu conexión.'
    const detail = (error.response.data as { detail?: unknown } | undefined)?.detail
    if (typeof detail === 'string') return detail
    // 422 de FastAPI: [{ loc: [...], msg: "..." }, ...]
    if (Array.isArray(detail) && detail.length > 0) {
      const { loc, msg } = detail[0] as { loc?: unknown[]; msg?: string }
      const campo = Array.isArray(loc) ? loc[loc.length - 1] : undefined
      if (msg) return campo !== undefined ? `${String(campo)}: ${msg}` : msg
    }
  }
  return porDefecto
}

export default api
