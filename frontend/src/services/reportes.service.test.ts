import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import api from './api'
import { reportesService } from './reportes.service'

vi.mock('./api', () => ({ default: { get: vi.fn(), put: vi.fn() } }))

const http = vi.mocked(api)

describe('reportesService.exportarExcel', () => {
  const click = vi.fn()

  beforeEach(() => {
    vi.clearAllMocks()
    URL.createObjectURL = vi.fn(() => 'blob:local')
    URL.revokeObjectURL = vi.fn()
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(click)
  })

  afterEach(() => vi.restoreAllMocks())

  it('descarga el blob con el nombre de Content-Disposition (UTF-8)', async () => {
    http.get.mockResolvedValue({
      data: new Blob(['xlsx']),
      headers: { 'content-disposition': "attachment; filename*=UTF-8''asistencia_CS101_SEC-01_2026-I.xlsx" },
    })
    const nombre = await reportesService.exportarExcel('s-1', { desde: '2026-09-01' })

    expect(http.get).toHaveBeenCalledWith('/api/v1/reportes/secciones/s-1/exportar-excel', {
      params: { desde: '2026-09-01' },
      responseType: 'blob',
    })
    expect(nombre).toBe('asistencia_CS101_SEC-01_2026-I.xlsx')
    expect(click).toHaveBeenCalledOnce()
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:local')
  })

  it('usa un nombre por defecto si falta la cabecera', async () => {
    http.get.mockResolvedValue({ data: new Blob(['xlsx']), headers: {} })
    expect(await reportesService.exportarExcel('s-1')).toBe('asistencia.xlsx')
  })
})
