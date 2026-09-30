import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { carrerasService, cursosService } from '../../services/academic.service'
import { carrera, curso, pagina } from '../../test/academicoMocks'
import CarrerasCursosPage from './CarrerasCursosPage'

vi.mock('../../services/academic.service', async (original) => ({
  // obtenerTodos real: recorre las páginas usando los servicios simulados
  obtenerTodos: (await original<typeof import('../../services/academic.service')>()).obtenerTodos,
  carrerasService: { listar: vi.fn(), crear: vi.fn(), actualizar: vi.fn(), eliminar: vi.fn() },
  cursosService: { listar: vi.fn(), crear: vi.fn(), actualizar: vi.fn(), eliminar: vi.fn() },
}))

const carreras = vi.mocked(carrerasService)
const cursos = vi.mocked(cursosService)

describe('CarrerasCursosPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    carreras.listar.mockResolvedValue(
      pagina([carrera(), carrera({ id: 'c-2', codigo: 'MED', nombre: 'Medicina', total_cursos: 0, esta_activa: false })]),
    )
    cursos.listar.mockResolvedValue(pagina([curso()]))
  })

  it('lista carreras con su estado y número de cursos', async () => {
    render(<CarrerasCursosPage />)
    expect(await screen.findByText('Ingeniería de Sistemas')).toBeInTheDocument()
    expect(screen.getByText('ING-SIS · 1 curso')).toBeInTheDocument()
    expect(screen.getByText('MED · 0 cursos')).toBeInTheDocument()
    expect(screen.getByText('Inactiva')).toBeInTheDocument()
  })

  it('despliega los cursos de una carrera (acordeón)', async () => {
    render(<CarrerasCursosPage />)
    const boton = await screen.findByRole('button', { name: /^Ingeniería de Sistemas/ })
    expect(boton).toHaveAttribute('aria-expanded', 'false')
    await userEvent.click(boton)
    expect(boton).toHaveAttribute('aria-expanded', 'true')
    expect(await screen.findByText('Programación I')).toBeInTheDocument()
    expect(cursos.listar).toHaveBeenCalledWith(expect.objectContaining({ carrera_id: 'c-1' }))
  })

  it('crea una carrera normalizando el código', async () => {
    carreras.crear.mockResolvedValue(carrera({ id: 'c-3', codigo: 'CIV', nombre: 'Ingeniería Civil' }))
    render(<CarrerasCursosPage />)
    await userEvent.click(await screen.findByRole('button', { name: 'Nueva carrera' }))
    await userEvent.type(screen.getByLabelText('Código'), 'civ')
    await userEvent.type(screen.getByLabelText('Nombre'), 'Ingeniería Civil')
    await userEvent.click(screen.getByRole('button', { name: 'Crear carrera' }))
    expect(carreras.crear).toHaveBeenCalledWith({ codigo: 'CIV', nombre: 'Ingeniería Civil', descripcion: null })
    expect(await screen.findByText('Carrera Ingeniería Civil creada.')).toBeInTheDocument()
  })

  it('valida el código de la carrera', async () => {
    render(<CarrerasCursosPage />)
    await userEvent.click(await screen.findByRole('button', { name: 'Nueva carrera' }))
    await userEvent.type(screen.getByLabelText('Código'), 'con espacio')
    await userEvent.click(screen.getByRole('button', { name: 'Crear carrera' }))
    expect(screen.getByText('Solo letras, números, puntos o guiones (ej. CS101).')).toBeInTheDocument()
    expect(screen.getByText('Ingresa el nombre.')).toBeInTheDocument()
    expect(carreras.crear).not.toHaveBeenCalled()
  })

  it('crea un curso dentro de la carrera desplegada', async () => {
    cursos.crear.mockResolvedValue(curso({ id: 'cu-2', codigo: 'MA101', nombre: 'Cálculo I' }))
    render(<CarrerasCursosPage />)
    await userEvent.click(await screen.findByRole('button', { name: /^Ingeniería de Sistemas/ }))
    await userEvent.click(await screen.findByRole('button', { name: 'Nuevo curso' }))

    const dialogo = screen.getByRole('dialog', { name: 'Nuevo curso' })
    await vi.waitFor(() => expect(within(dialogo).getByLabelText('Carrera')).toHaveValue('c-1'))
    await userEvent.type(within(dialogo).getByLabelText('Código'), 'ma101')
    await userEvent.type(within(dialogo).getByLabelText('Nombre'), 'Cálculo I')
    await userEvent.clear(within(dialogo).getByLabelText('Créditos'))
    await userEvent.type(within(dialogo).getByLabelText('Créditos'), '5')
    await userEvent.click(within(dialogo).getByRole('button', { name: 'Crear curso' }))

    expect(cursos.crear).toHaveBeenCalledWith({ carrera_id: 'c-1', codigo: 'MA101', nombre: 'Cálculo I', creditos: 5 })
    expect(await screen.findByText('Curso MA101 creado.')).toBeInTheDocument()
  })

  it('elimina una carrera tras confirmar', async () => {
    carreras.eliminar.mockResolvedValue(undefined)
    render(<CarrerasCursosPage />)
    await userEvent.click(await screen.findByRole('button', { name: 'Eliminar carrera Medicina' }))
    const dialogo = screen.getByRole('dialog', { name: 'Eliminar carrera' })
    await userEvent.click(within(dialogo).getByRole('button', { name: 'Sí, eliminar' }))
    expect(carreras.eliminar).toHaveBeenCalledWith('c-2')
    expect(await screen.findByText('Carrera Medicina eliminada.')).toBeInTheDocument()
  })
})
