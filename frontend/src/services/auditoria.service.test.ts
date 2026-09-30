import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from './api'
import { auditoriaService } from './auditoria.service'

vi.mock('./api', () => ({ default: { get: vi.fn() } }))

const http = vi.mocked(api)

describe('auditoriaService.listar', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    http.get.mockResolvedValue({ data: { items: [], total: 0, page: 1, page_size: 20, pages: 0 } })
  })

  it('envía solo los filtros con valor, más la paginación', async () => {
    await auditoriaService.listar({ desde: '2026-09-01', q: '', accion: undefined, solo_plataforma: false }, 2)
    expect(http.get).toHaveBeenCalledWith('/api/v1/auditoria', {
      params: { desde: '2026-09-01', page: 2, page_size: 20 },
    })
  })
})
