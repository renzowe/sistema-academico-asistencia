import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from './api'
import { justificacionesService } from './justificaciones.service'

vi.mock('./api', () => ({ default: { post: vi.fn(), get: vi.fn(), patch: vi.fn() } }))

const http = vi.mocked(api)

describe('justificacionesService', () => {
  beforeEach(() => vi.clearAllMocks())

  it('envía la solicitud como multipart con motivo y archivo', async () => {
    http.post.mockResolvedValue({ data: {} })
    const archivo = new File(['%PDF-1.4'], 'c.pdf', { type: 'application/pdf' })
    await justificacionesService.justificar('r-1', 'Cita médica programada', archivo)

    const [url, datos, config] = http.post.mock.calls[0]
    expect(url).toBe('/api/v1/asistencias/r-1/justificar')
    expect(datos).toBeInstanceOf(FormData)
    expect((datos as FormData).get('motivo')).toBe('Cita médica programada')
    expect((datos as FormData).get('archivo')).toBe(archivo)
    expect(config?.headers).toEqual({ 'Content-Type': 'multipart/form-data' })
  })

  it('sin archivo no envía el campo', async () => {
    http.post.mockResolvedValue({ data: {} })
    await justificacionesService.justificar('r-1', 'Cita médica programada')
    expect((http.post.mock.calls[0][1] as FormData).has('archivo')).toBe(false)
  })

  it('la bandeja pide todas o por estado', async () => {
    http.get.mockResolvedValue({ data: {} })
    await justificacionesService.bandeja('PENDIENTE')
    await justificacionesService.bandeja(null, 2)
    expect(http.get.mock.calls[0][1]).toEqual({ params: { estado: 'PENDIENTE', page: 1, page_size: 20 } })
    expect(http.get.mock.calls[1][1]).toEqual({ params: { todas: true, page: 2, page_size: 20 } })
  })
})
