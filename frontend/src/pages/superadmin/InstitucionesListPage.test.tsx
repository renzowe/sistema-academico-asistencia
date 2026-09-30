import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { institucionesService } from '../../services/instituciones.service'
import type { InstitucionDetalle } from '../../types/institucion.types'
import InstitucionesListPage from './InstitucionesListPage'

vi.mock('../../services/instituciones.service', () => ({
  institucionesService: { listar: vi.fn(), cambiarEstado: vi.fn(), crear: vi.fn(), actualizar: vi.fn() },
}))

const servicio = vi.mocked(institucionesService)

function institucion(parcial: Partial<InstitucionDetalle>): InstitucionDetalle {
  return {
    id: 'i-1',
    nombre: 'SICAV1',
    slug: 'sicav1',
    dominio: null,
    logo_url: null,
    esta_activa: true,
    configuracion: {
      tolerancia_tardanza_minutos: 10,
      umbral_inasistencia: 30,
      modo_geo_por_defecto: 'DESACTIVADO',
      radio_geo_por_defecto_metros: 50,
      plazo_justificacion_dias: 7,
      docente_resuelve_justificaciones: true,
      tardanzas_por_falta: 0,
    },
    total_usuarios: 3,
    created_at: '2026-09-28T00:00:00Z',
    updated_at: '2026-09-28T00:00:00Z',
    ...parcial,
  }
}

/** El listado incluye enlaces (<Link>), que requieren un router. */
const renderPagina = () =>
  render(
    <MemoryRouter>
      <InstitucionesListPage />
    </MemoryRouter>,
  )

const pagina = (items: InstitucionDetalle[], total = items.length) => ({
  items,
  total,
  page: 1,
  page_size: 10,
  pages: Math.ceil(total / 10),
})

describe('InstitucionesListPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    servicio.listar.mockResolvedValue(
      pagina([
        institucion({}),
        institucion({ id: 'i-2', nombre: 'Colegio Andino', slug: 'colegio-andino', esta_activa: false }),
      ]),
    )
  })

  it('lista las instituciones con su estado', async () => {
    renderPagina()
    const fila = (await screen.findByText('Colegio Andino')).closest('tr')!
    expect(within(fila).getByText('Suspendida')).toBeInTheDocument()
    expect(within(screen.getByText('SICAV1').closest('tr')!).getByText('Activa')).toBeInTheDocument()
    expect(screen.getByText(/Página 1 de 1 · 2 resultados/)).toBeInTheDocument()
    expect(servicio.listar).toHaveBeenCalledWith({ page: 1, page_size: 10, q: undefined, esta_activa: undefined })
  })

  it('filtra por estado y busca por texto', async () => {
    renderPagina()
    await screen.findByText('SICAV1')

    await userEvent.selectOptions(screen.getByLabelText('Filtrar por estado'), 'suspendidas')
    expect(servicio.listar).toHaveBeenLastCalledWith(expect.objectContaining({ esta_activa: false, page: 1 }))

    await userEvent.type(screen.getByLabelText('Buscar institución'), 'andino')
    await vi.waitFor(() =>
      expect(servicio.listar).toHaveBeenLastCalledWith(expect.objectContaining({ q: 'andino' })),
    )
  })

  it('suspende una institución tras confirmar', async () => {
    servicio.cambiarEstado.mockResolvedValue(institucion({ esta_activa: false }))
    renderPagina()

    await userEvent.click(await screen.findByRole('button', { name: 'Suspender SICAV1' }))
    const dialogo = screen.getByRole('dialog', { name: 'Suspender institución' })
    expect(dialogo).toHaveTextContent('se cerrarán las sesiones de sus 3 usuario(s)')

    await userEvent.click(within(dialogo).getByRole('button', { name: 'Sí, suspender' }))
    expect(servicio.cambiarEstado).toHaveBeenCalledWith('i-1', false)
    expect(await screen.findByText('Institución "SICAV1" suspendida.')).toBeInTheDocument()
    expect(servicio.listar).toHaveBeenCalledTimes(2) // recarga tras el cambio
  })

  it('abre el formulario de edición con los datos de la fila', async () => {
    renderPagina()
    await userEvent.click(await screen.findByRole('button', { name: 'Editar SICAV1' }))
    expect(screen.getByRole('dialog', { name: 'Editar SICAV1' })).toBeInTheDocument()
  })

  it('muestra el estado vacío', async () => {
    servicio.listar.mockResolvedValue(pagina([]))
    renderPagina()
    expect(await screen.findByText('No se encontraron instituciones.')).toBeInTheDocument()
  })

  it('enlaza a la gestión de administradores de cada institución', async () => {
    renderPagina()
    const enlace = await screen.findByRole('link', { name: 'Administradores de SICAV1' })
    expect(enlace).toHaveAttribute('href', '/superadmin/instituciones/i-1/administradores')
  })
})
