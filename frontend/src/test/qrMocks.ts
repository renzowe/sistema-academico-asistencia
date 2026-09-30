import { vi } from 'vitest'

/** JWT de prueba (firma falsa): solo importa la carga útil en base64url. */
export function tokenConModo(geo: string): string {
  const base64url = (o: object) =>
    btoa(JSON.stringify(o)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
  return `${base64url({ alg: 'HS256' })}.${base64url({ type: 'qr', geo })}.firma`
}

export type ExitoGeo = (p: { coords: { latitude: number; longitude: number; accuracy: number } }) => void
type FalloGeo = (e: { code: number; PERMISSION_DENIED: 1; POSITION_UNAVAILABLE: 2; TIMEOUT: 3 }) => void

/** Sustituye navigator.geolocation por una implementación controlada por la prueba. */
export function simularGeolocalizacion(
  comportamiento: (exito: ExitoGeo, fallo: FalloGeo, opciones?: PositionOptions) => void,
) {
  const getCurrentPosition = vi.fn(comportamiento)
  Object.defineProperty(navigator, 'geolocation', { value: { getCurrentPosition }, configurable: true })
  return getCurrentPosition
}

/** GeolocationPositionError simulado: 1 permiso denegado, 2 no disponible, 3 tiempo agotado. */
export const errorGeo = (code: number) => ({
  code,
  PERMISSION_DENIED: 1 as const,
  POSITION_UNAVAILABLE: 2 as const,
  TIMEOUT: 3 as const,
})

export function quitarGeolocalizacion() {
  Object.defineProperty(navigator, 'geolocation', { value: undefined, configurable: true })
}
