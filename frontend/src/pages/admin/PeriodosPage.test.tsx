import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { periodosService } from '../../services/academic.service'
import { pagina, periodo } from '../../test/academicoMocks'
import PeriodosPage from './PeriodosPage'

vi.mock('../../services/academic.service', () => ({
  periodosService: { listar: vi.fn(), crear: vi.fn(), actualizar: vi.fn(), eliminar: vi.fn(), marcarActual: vi.fn() },
}))

const servicio = vi.mocked(periodosService)

describe('PeriodosPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    servicio.listar.mockResolvedValue(
      pagina([
        periodo({ id: 'p-2', nombre: '2026-II', fecha_inicio: '2026-08-01', fecha_fin: '2026-12-15' }),
        periodo({ es_actual: true, total_secciones: 3 }),
      ]),
    )
  })

  it('lista periodos con fechas locales y el vigente destacado', async () => {
    render(<PeriodosPage />)
    const fila = (await screen.findByText('2026-I')).closest('tr')!
    expect(within(fila).getByText('Vigente')).toBeInTheDocument()
    expect(within(fila).getByText(/^01/)).toBeInTheDocument() // 1 de marzo, sin desfase UTC
    expect(within(fila).queryByRole('button', { name: /Marcar/ })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Marcar 2026-II como vigente' })).toBeInTheDocument()
  })

  it('valida que la fecha de fin sea posterior al inicio', async () => {
    render(<PeriodosPage />)
    await userEvent.click(await screen.findByRole('button', { name: 'Nuevo periodo' }))
    await userEvent.type(screen.getByLabelText('Nombre'), '2027-I')
    await userEvent.type(screen.getByLabelText('Fecha de inicio'), '2027-07-01')
    await userEvent.type(screen.getByLabelText('Fecha de fin'), '2027-03-01')
    await userEvent.click(screen.getByRole('button', { name: 'Crear periodo' }))
    expect(screen.getByText('Debe ser posterior a la fecha de inicio.')).toBeInTheDocument()
    expect(servicio.crear).not.toHaveBeenCalled()
  })

  it('crea un periodo y recarga el listado', async () => {
    servicio.crear.mockResolvedValue(periodo({ id: 'p-3', nombre: '2027-I' }))
    render(<PeriodosPage />)
    await userEvent.click(await screen.findByRole('button', { name: 'Nuevo periodo' }))
    await userEvent.type(screen.getByLabelText('Nombre'), ' 2027-I ')
    await userEvent.type(screen.getByLabelText('Fecha de inicio'), '2027-03-01')
    await userEvent.type(screen.getByLabelText('Fecha de fin'), '2027-07-31')
    await userEvent.click(screen.getByRole('button', { name: 'Crear periodo' }))

    expect(servicio.crear).toHaveBeenCalledWith({ nombre: '2027-I', fecha_inicio: '2027-03-01', fecha_fin: '2027-07-31' })
    expect(await screen.findByText('Periodo 2027-I creado.')).toBeInTheDocument()
    expect(servicio.listar).toHaveBeenCalledTimes(2)
  })

  it('marca un periodo como vigente tras confirmar', async () => {
    servicio.marcarActual.mockResolvedValue(periodo({ id: 'p-2', nombre: '2026-II', es_actual: true }))
    render(<PeriodosPage />)
    await userEvent.click(await screen.findByRole('button', { name: 'Marcar 2026-II como vigente' }))
    const dialogo = screen.getByRole('dialog', { name: 'Marcar periodo vigente' })
    await userEvent.click(within(dialogo).getByRole('button', { name: 'Sí, marcar vigente' }))
    expect(servicio.marcarActual).toHaveBeenCalledWith('p-2')
    expect(await screen.findByText('2026-II es ahora el periodo vigente.')).toBeInTheDocument()
  })

  it('muestra el error del backend al eliminar un periodo con secciones', async () => {
    const { AxiosError, AxiosHeaders } = await import('axios')
    const config = { headers: new AxiosHeaders() }
    servicio.eliminar.mockRejectedValue(
      new AxiosError('409', 'ERR_BAD_REQUEST', config, null, {
        status: 409, statusText: '', headers: {}, config,
        data: { detail: 'No se puede eliminar el periodo porque tiene secciones' },
      }),
    )
    render(<PeriodosPage />)
    await userEvent.click(await screen.findByRole('button', { name: 'Eliminar 2026-I' }))
    const dialogo = screen.getByRole('dialog', { name: 'Eliminar periodo' })
    await userEvent.click(within(dialogo).getByRole('button', { name: 'Sí, eliminar' }))
    expect(await within(dialogo).findByRole('alert')).toHaveTextContent('tiene secciones')
  })
})
