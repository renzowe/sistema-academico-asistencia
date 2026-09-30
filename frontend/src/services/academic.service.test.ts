import { describe, expect, it, vi } from 'vitest'
import { obtenerTodos } from './academic.service'

describe('obtenerTodos', () => {
  it('recorre todas las páginas con el tamaño máximo permitido', async () => {
    const listar = vi.fn(async ({ page }: { page: number; page_size: number; carrera_id?: string }) => ({
      items: page < 3 ? Array.from({ length: 100 }, (_, i) => `${page}-${i}`) : ['3-0'],
      total: 201,
      page,
      page_size: 100,
      pages: 3,
    }))
    const todos = await obtenerTodos(listar, { carrera_id: 'c-1' })
    expect(todos).toHaveLength(201)
    expect(listar).toHaveBeenCalledTimes(3)
    expect(listar).toHaveBeenLastCalledWith({ carrera_id: 'c-1', page: 3, page_size: 100 })
  })

  it('con cero resultados hace una sola petición', async () => {
    const listar = vi.fn(async () => ({ items: [], total: 0, page: 1, page_size: 100, pages: 0 }))
    expect(await obtenerTodos(listar, {})).toEqual([])
    expect(listar).toHaveBeenCalledOnce()
  })
})
