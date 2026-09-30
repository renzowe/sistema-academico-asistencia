import type { ModoGeo } from '../types/user.types'

const MODOS: ModoGeo[] = ['DESACTIVADO', 'OPCIONAL', 'OBLIGATORIO']

/**
 * Lee (sin verificar) el modo de geolocalización incluido en el token del QR,
 * solo para decidir si pedir la ubicación. La validación real la hace el backend.
 */
export function modoGeoDelToken(token: string): ModoGeo {
  try {
    const carga = token.split('.')[1]
    const base64 = carga.replace(/-/g, '+').replace(/_/g, '/').padEnd(Math.ceil(carga.length / 4) * 4, '=')
    const modo = JSON.parse(atob(base64)).geo
    return MODOS.includes(modo) ? modo : 'DESACTIVADO'
  } catch {
    return 'DESACTIVADO'
  }
}
