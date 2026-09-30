import { act, renderHook } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { errorGeo, quitarGeolocalizacion, simularGeolocalizacion, type ExitoGeo } from '../test/qrMocks'
import { MENSAJES_GEO, obtenerPosicion, useGeolocation } from './useGeolocation'

describe('useGeolocation', () => {
  afterEach(() => quitarGeolocalizacion())

  it('pide alta precisión, 10 s de espera y sin caché', async () => {
    const llamada = simularGeolocalizacion((exito) =>
      exito({ coords: { latitude: -12.05, longitude: -77.08, accuracy: 18 } }),
    )
    await expect(obtenerPosicion()).resolves.toEqual({ latitud: -12.05, longitud: -77.08, precision_metros: 18 })
    expect(llamada.mock.calls[0][2]).toEqual({ enableHighAccuracy: true, timeout: 10_000, maximumAge: 0 })
  })

  it.each([
    [1, MENSAJES_GEO.permisoDenegado],
    [2, MENSAJES_GEO.noDisponible],
    [3, MENSAJES_GEO.tiempoAgotado],
  ])('traduce el error %i a un mensaje para el usuario', async (code, mensaje) => {
    simularGeolocalizacion((_exito, fallo) => fallo(errorGeo(code)))
    const { result } = renderHook(() => useGeolocation())
    await act(async () => {
      await expect(result.current.solicitar()).rejects.toThrow(mensaje)
    })
    expect(result.current.estado).toBe('error')
    expect(result.current.error).toBe(mensaje)
  })

  it('informa si el navegador no soporta geolocalización', async () => {
    await expect(obtenerPosicion()).rejects.toThrow(MENSAJES_GEO.noSoportado)
  })

  it('expone el estado de carga y la posición obtenida', async () => {
    let responder: ExitoGeo = () => {}
    simularGeolocalizacion((exito) => {
      responder = exito
    })
    const { result } = renderHook(() => useGeolocation())
    let promesa: Promise<unknown> = Promise.resolve()
    act(() => {
      promesa = result.current.solicitar()
    })
    expect(result.current.estado).toBe('cargando')
    await act(async () => {
      responder({ coords: { latitude: 1, longitude: 2, accuracy: 5 } })
      await promesa
    })
    expect(result.current.estado).toBe('listo')
    expect(result.current.posicion).toEqual({ latitud: 1, longitud: 2, precision_metros: 5 })
  })
})
