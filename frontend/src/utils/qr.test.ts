import { describe, expect, it } from 'vitest'
import { tokenConModo } from '../test/qrMocks'
import { modoGeoDelToken } from './qr'

describe('modoGeoDelToken', () => {
  it('lee el modo de geolocalización del token', () => {
    expect(modoGeoDelToken(tokenConModo('OBLIGATORIO'))).toBe('OBLIGATORIO')
    expect(modoGeoDelToken(tokenConModo('OPCIONAL'))).toBe('OPCIONAL')
  })

  it('ante un token ilegible o un modo desconocido asume DESACTIVADO', () => {
    expect(modoGeoDelToken('no-es-un-jwt')).toBe('DESACTIVADO')
    expect(modoGeoDelToken(tokenConModo('SIEMPRE'))).toBe('DESACTIVADO')
  })
})
