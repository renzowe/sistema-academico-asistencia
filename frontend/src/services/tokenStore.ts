/**
 * Almacén del access token EN MEMORIA (variable de módulo).
 *
 * - Nunca se escribe en localStorage/sessionStorage (plan, sección 8.2).
 * - Vive fuera de React para que los interceptores de Axios lo lean de forma
 *   síncrona; AuthContext es quien lo actualiza.
 * - Al recargar la página se pierde y la sesión se restaura con /auth/refresh
 *   usando la cookie HttpOnly.
 */
let accessToken: string | null = null
let sessionExpiredHandler: (() => void) | null = null

export const tokenStore = {
  get: (): string | null => accessToken,
  set: (token: string | null): void => {
    accessToken = token
  },
  clear: (): void => {
    accessToken = null
  },
}

/** AuthContext registra aquí qué hacer cuando la sesión no puede renovarse. */
export function onSessionExpired(handler: (() => void) | null): void {
  sessionExpiredHandler = handler
}

export function notifySessionExpired(): void {
  sessionExpiredHandler?.()
}
