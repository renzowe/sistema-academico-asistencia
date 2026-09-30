import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { carrerasService, cursosService, periodosService, seccionesService } from '../../services/academic.service'
import { carrera, curso, pagina, periodo, seccion } from '../../test/academicoMocks'
import SeccionesPage from './SeccionesPage'

vi.mock('../../services/academic.service', async (original) => ({
  obtenerTodos: (await original<typeof import('../../services/academic.service')>()).obtenerTodos,
  periodosService: { listar: vi.fn() },
  carrerasService: { listar: vi.fn() },
  cursosService: { listar: vi.fn() },
  seccionesService: { listar: vi.fn(), crear: vi.fn(), actualizar: vi.fn(), eliminar: vi.fn() },
}))

const secciones = vi.mocked(seccionesService)

/** El listado incluye enlaces (<Link>), que requieren un router. */
const renderPagina = () =>
  render(
    <MemoryRouter>
      <SeccionesPage />
    </MemoryRouter>,
  )

describe('SeccionesPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(periodosService.listar).mockResolvedValue(
      pagina([periodo({ id: 'p-2', nombre: '2026-II' }), periodo({ es_actual: true })]),
    )
    vi.mocked(carrerasService.listar).mockResolvedValue(pagina([carrera()]))
    vi.mocked(cursosService.listar).mockResolvedValue(pagina([curso()]))
    secciones.listar.mockResolvedValue(pagina([seccion()]))
  })

  it('filtra por el periodo vigente al abrir', async () => {
    renderPagina()
    expect(await screen.findByText('SEC-01')).toBeInTheDocument()
    expect(screen.getByLabelText('Periodo')).toHaveValue('p-1')
    expect(secciones.listar).toHaveBeenCalledTimes(1)
    expect(secciones.listar).toHaveBeenCalledWith(expect.objectContaining({ periodo_id: 'p-1', page: 1 }))
  })

  it('el filtro de curso depende de la carrera', async () => {
    renderPagina()
    await screen.findByText('SEC-01')
    expect(screen.getByLabelText('Curso')).toBeDisabled()

    await userEvent.selectOptions(screen.getByLabelText('Carrera'), 'c-1')
    expect(screen.getByLabelText('Curso')).toBeEnabled()
    await screen.findByRole('option', { name: 'CS101 — Programación I' })
    await userEvent.selectOptions(screen.getByLabelText('Curso'), 'cu-1')
    expect(secciones.listar).toHaveBeenLastCalledWith(
      expect.objectContaining({ carrera_id: 'c-1', curso_id: 'cu-1', periodo_id: 'p-1' }),
    )
  })

  it('crea una sección eligiendo periodo, carrera y curso', async () => {
    secciones.crear.mockResolvedValue(seccion({ id: 's-2', codigo: 'SEC-02' }))
    renderPagina()
    await screen.findByText('SEC-01')
    await userEvent.click(screen.getByRole('button', { name: 'Nueva sección' }))
    const dialogo = screen.getByRole('dialog', { name: 'Nueva sección' })

    expect(within(dialogo).getByLabelText('Periodo')).toHaveValue('p-1') // hereda el filtro
    await userEvent.click(within(dialogo).getByRole('button', { name: 'Crear sección' }))
    expect(within(dialogo).getByText('Elige el curso.')).toBeInTheDocument()
    expect(within(dialogo).getByText('Ingresa el código.')).toBeInTheDocument()

    await userEvent.selectOptions(within(dialogo).getByLabelText('Carrera'), 'c-1')
    await within(dialogo).findByRole('option', { name: 'CS101 — Programación I' })
    await userEvent.selectOptions(within(dialogo).getByLabelText('Curso'), 'cu-1')
    await userEvent.type(within(dialogo).getByLabelText('Código de sección'), 'sec-02')
    await userEvent.clear(within(dialogo).getByLabelText('Capacidad máxima'))
    await userEvent.type(within(dialogo).getByLabelText('Capacidad máxima'), '35')
    await userEvent.click(within(dialogo).getByRole('button', { name: 'Crear sección' }))

    expect(secciones.crear).toHaveBeenCalledWith({
      periodo_id: 'p-1', curso_id: 'cu-1', codigo: 'SEC-02', capacidad_maxima: 35,
    })
    expect(await screen.findByText('Sección SEC-02 de CS101 creada.')).toBeInTheDocument()
  })

  it('valida la capacidad', async () => {
    renderPagina()
    await screen.findByText('SEC-01')
    await userEvent.click(screen.getByRole('button', { name: 'Editar sección SEC-01 de CS101' }))
    const dialogo = screen.getByRole('dialog', { name: 'Editar sección SEC-01' })
    await userEvent.clear(within(dialogo).getByLabelText('Capacidad máxima'))
    await userEvent.type(within(dialogo).getByLabelText('Capacidad máxima'), '0')
    await userEvent.click(within(dialogo).getByRole('button', { name: 'Guardar cambios' }))
    expect(within(dialogo).getByText('Entre 1 y 1000.')).toBeInTheDocument()
    expect(secciones.actualizar).not.toHaveBeenCalled()
  })

  it('enlaza al detalle de la sección para gestionar sus vínculos', async () => {
    renderPagina()
    const enlace = await screen.findByRole('link', { name: 'Gestionar sección SEC-01 de CS101' })
    expect(enlace).toHaveAttribute('href', '/admin/secciones/s-1')
  })
})
