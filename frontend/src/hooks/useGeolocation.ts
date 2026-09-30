import { useCallback, useState } from 'react'

export interface Posicion {
  latitud: number
  longitud: number
  /** Radio de incertidumbre reportado por el dispositivo, en metros */
  precision_metros: number
}

export type EstadoGeolocalizacion = 'inactivo' | 'cargando' | 'listo' | 'error'

/** Mensajes para el usuario según el motivo del fallo (GeolocationPositionError.code). */
export const MENSAJES_GEO = {
  noSoportado: 'Tu navegador no permite obtener la ubicación. Prueba con otro navegador o dispositivo.',
  permisoDenegado:
    'No diste permiso para usar tu ubicación. Actívalo en la configuración del navegador (ícono del candado junto a la dirección) e inténtalo de nuevo.',
  noDisponible:
    'No se pudo determinar tu ubicación. Activa el GPS o la ubicación del dispositivo y, si estás en interiores, acércate a una ventana.',
  tiempoAgotado: 'La ubicación tardó demasiado en obtenerse. Revisa que el GPS esté activo e inténtalo de nuevo.',
} as const

export class ErrorGeolocalizacion extends Error {}

// Plan (Fase 11): alta precisión, 10 s de espera y sin posiciones en caché
const OPCIONES: PositionOptions = { enableHighAccuracy: true, timeout: 10_000, maximumAge: 0 }

function mensajePara(error: GeolocationPositionError): string {
  switch (error.code) {
    case error.PERMISSION_DENIED:
      return MENSAJES_GEO.permisoDenegado
    case error.TIMEOUT:
      return MENSAJES_GEO.tiempoAgotado
    default:
      return MENSAJES_GEO.noDisponible
  }
}

/** Pide la ubicación una sola vez (sin seguimiento continuo en segundo plano). */
export function obtenerPosicion(): Promise<Posicion> {
  return new Promise((resolve, reject) => {
    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      reject(new ErrorGeolocalizacion(MENSAJES_GEO.noSoportado))
      return
    }
    navigator.geolocation.getCurrentPosition(
      ({ coords }) =>
        resolve({ latitud: coords.latitude, longitud: coords.longitude, precision_metros: coords.accuracy }),
      (error) => reject(new ErrorGeolocalizacion(mensajePara(error))),
      OPCIONES,
    )
  })
}

/**
 * Hook para solicitar la ubicación en el momento en que se necesita (por
 * ejemplo, al escanear el QR) con estado de carga y mensaje de error listo
 * para mostrar.
 */
export function useGeolocation() {
  const [estado, setEstado] = useState<EstadoGeolocalizacion>('inactivo')
  const [error, setError] = useState<string | null>(null)
  const [posicion, setPosicion] = useState<Posicion | null>(null)

  const solicitar = useCallback(async (): Promise<Posicion> => {
    setEstado('cargando')
    setError(null)
    try {
      const nueva = await obtenerPosicion()
      setPosicion(nueva)
      setEstado('listo')
      return nueva
    } catch (e) {
      const mensaje = e instanceof ErrorGeolocalizacion ? e.message : MENSAJES_GEO.noDisponible
      setError(mensaje)
      setEstado('error')
      throw new ErrorGeolocalizacion(mensaje)
    }
  }, [])

  return { estado, error, posicion, solicitar }
}
