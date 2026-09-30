import { describe, expect, it } from 'vitest'
import { formatearFecha } from './fechas'

describe('formatearFecha', () => {
  it('conserva el día de una fecha ISO sin desfase por zona horaria', () => {
    expect(formatearFecha('2026-03-01')).toMatch(/^01/)
    expect(formatearFecha('2026-12-31')).toMatch(/^31/)
  })
})
