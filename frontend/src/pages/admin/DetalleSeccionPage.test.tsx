import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders } from 'axios'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { seccionesService } from '../../services/academic.service'
import { usuariosService } from '../../services/usuarios.service'
import { vinculosService } from '../../services/vinculos.service'
import { pagina, seccion } from '../../test/academicoMocks'
import { asignacion, horario, matricula, usuario } from '../../test/vinculosMocks'
import DetalleSeccionPage from './DetalleSeccionPage'

vi.mock('../../services/academic.service', () => ({ seccionesService: { obtener: vi.fn() } }))
vi.mock('../../services/usuarios.service', () => ({ usuariosService: { listar: vi.fn() } }))
vi.mock('../../services/vinculos.service', () => ({
  vinculosService: {
    estudiantes: vi.fn(), matricular: vi.fn(), retirar: vi.fn(),
    docentes: vi.fn(), asignarDocente: vi.fn(), quitarDocente: vi.fn(),
    horarios: vi.fn(), crearHorario: vi.fn(), actualizarHorario: vi.fn(), eliminarHorario: vi.fn(),
  },
}))

const vinculos = vi.mocked(vinculosService)
const usuarios = vi.mocked(usuariosService)

function renderPagina() {
  render(
    <MemoryRouter initialEntries={['/admin/secciones/s-1']}>
      <Routes>
        <Route path="/admin/secciones/:seccionId" element={<DetalleSeccionPage />} />
      </Routes>
    </MemoryRouter>,
  )
}

function error409(detail: string) {
  const config = { headers: new AxiosHeaders() }
  return new AxiosError('409', 'ERR_BAD_REQUEST', config, null, {
    status: 409, statusText: '', headers: {}, config, data: { detail },
  })
}

async function buscar(etiqueta: string, texto: string) {
  await userEvent.type(screen.getByLabelText(etiqueta), texto)
}

describe('DetalleSeccionPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(seccionesService.obtener).mockResolvedValue(seccion({ capacidad_maxima: 30 }))
    vinculos.estudiantes.mockResolvedValue([matricula()])
    vinculos.docentes.mockResolvedValue([asignacion()])
    vinculos.horarios.mockResolvedValue([horario()])
    usuarios.listar.mockResolvedValue(pagina([usuario()]))
  })

  it('muestra la cabecera con curso, periodo y cupo ocupado', async () => {
    renderPagina()
    expect(await screen.findByRole('heading', { name: 'Programación I · Sección SEC-01' })).toBeInTheDocument()
    expect(await screen.findByText(/Cupo 1\/30/)).toBeInTheDocument()
    expect(screen.getByText('Pérez, Ana')).toBeInTheDocument()
  })

  it('matricula a un estudiante buscado por nombre', async () => {
    vinculos.matricular.mockResolvedValue(matricula({ id: 'm-2' }))
    renderPagina()
    await screen.findByText('Pérez, Ana')

    await buscar('Matricular estudiante', 'lu')
    await userEvent.click(await screen.findByRole('button', { name: 'Seleccionar Luis Ramos' }))

    expect(usuarios.listar).toHaveBeenCalledWith(expect.objectContaining({ rol: 'ESTUDIANTE', q: 'lu', esta_activo: true }))
    expect(vinculos.matricular).toHaveBeenCalledWith('s-1', 'e-2')
    expect(await screen.findByText('Luis Ramos fue matriculado(a).')).toBeInTheDocument()
    expect(vinculos.estudiantes).toHaveBeenCalledTimes(2) // recarga
  })

  it('marca como "Ya agregado" a quien ya está matriculado', async () => {
    usuarios.listar.mockResolvedValue(pagina([usuario({ id: 'e-1', nombres: 'Ana', apellidos: 'Pérez' })]))
    renderPagina()
    await screen.findByText('Pérez, Ana')
    await buscar('Matricular estudiante', 'an')
    expect(await screen.findByRole('button', { name: 'Seleccionar Ana Pérez' })).toBeDisabled()
  })

  it('muestra el error del backend al matricular (sección llena, duplicado…)', async () => {
    vinculos.matricular.mockRejectedValue(error409('La sección alcanzó su capacidad máxima (30)'))
    renderPagina()
    await screen.findByText('Pérez, Ana')
    await buscar('Matricular estudiante', 'lu')
    await userEvent.click(await screen.findByRole('button', { name: 'Seleccionar Luis Ramos' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('capacidad máxima')
  })

  it('retira a un estudiante tras confirmar', async () => {
    vinculos.retirar.mockResolvedValue(matricula({ estado: 'RETIRADO' }))
    renderPagina()
    await userEvent.click(await screen.findByRole('button', { name: 'Retirar a Ana Pérez' }))
    const dialogo = screen.getByRole('dialog', { name: 'Retirar estudiante' })
    await userEvent.click(within(dialogo).getByRole('button', { name: 'Sí, retirar' }))
    expect(vinculos.retirar).toHaveBeenCalledWith('m-1')
    expect(await screen.findByText('Ana Pérez fue retirado(a) de la sección.')).toBeInTheDocument()
  })

  it('pestaña docentes: con titular existente, el nuevo se asigna como auxiliar', async () => {
    vinculos.asignarDocente.mockResolvedValue(asignacion({ id: 'a-2', es_titular: false }))
    usuarios.listar.mockResolvedValue(pagina([usuario({ id: 'd-2', rol: 'DOCENTE', nombres: 'Rosa', apellidos: 'Quispe' })]))
    renderPagina()
    await userEvent.click(await screen.findByRole('tab', { name: 'Docentes asignados' }))

    expect(await screen.findByText('Titular')).toBeInTheDocument()
    expect(screen.getByLabelText(/Asignar como titular/)).toBeDisabled()

    await buscar('Asignar docente', 'ro')
    await userEvent.click(await screen.findByRole('button', { name: 'Seleccionar Rosa Quispe' }))
    expect(usuarios.listar).toHaveBeenCalledWith(expect.objectContaining({ rol: 'DOCENTE' }))
    expect(vinculos.asignarDocente).toHaveBeenCalledWith('s-1', 'd-2', false)
    expect(await screen.findByText('Rosa Quispe fue asignado(a) como auxiliar.')).toBeInTheDocument()
  })

  it('pestaña docentes: sin titular, se puede asignar como titular', async () => {
    vinculos.docentes.mockResolvedValue([])
    vinculos.asignarDocente.mockResolvedValue(asignacion())
    usuarios.listar.mockResolvedValue(pagina([usuario({ id: 'd-2', rol: 'DOCENTE', nombres: 'Rosa', apellidos: 'Quispe' })]))
    renderPagina()
    await userEvent.click(await screen.findByRole('tab', { name: 'Docentes asignados' }))
    await screen.findByText('La sección aún no tiene docentes asignados.')

    await userEvent.click(screen.getByLabelText(/Asignar como titular/))
    await buscar('Asignar docente', 'ro')
    await userEvent.click(await screen.findByRole('button', { name: 'Seleccionar Rosa Quispe' }))
    expect(vinculos.asignarDocente).toHaveBeenCalledWith('s-1', 'd-2', true)
  })

  it('pestaña horarios: lista y crea un bloque con coordenadas', async () => {
    vinculos.crearHorario.mockResolvedValue(horario({ id: 'h-2', dia_semana: 3, hora_inicio: '14:00:00', hora_fin: '15:30:00' }))
    renderPagina()
    await userEvent.click(await screen.findByRole('tab', { name: 'Horarios semanales' }))
    const fila = (await screen.findByText('Lunes')).closest('tr')!
    expect(within(fila).getByText('08:00–10:00')).toBeInTheDocument()
    expect(within(fila).getByText('Sin coordenadas')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Nuevo horario' }))
    const dialogo = screen.getByRole('dialog', { name: 'Nuevo horario' })
    await userEvent.selectOptions(within(dialogo).getByLabelText('Día'), '3')
    await userEvent.clear(within(dialogo).getByLabelText('Hora de inicio'))
    await userEvent.type(within(dialogo).getByLabelText('Hora de inicio'), '14:00')
    await userEvent.clear(within(dialogo).getByLabelText('Hora de fin'))
    await userEvent.type(within(dialogo).getByLabelText('Hora de fin'), '15:30')
    await userEvent.type(within(dialogo).getByLabelText('Aula (opcional)'), 'Lab 2')
    await userEvent.type(within(dialogo).getByLabelText('Latitud'), '-12.0561')
    await userEvent.type(within(dialogo).getByLabelText('Longitud'), '-77.0844')
    await userEvent.type(within(dialogo).getByLabelText('Radio (m)'), '40')
    await userEvent.click(within(dialogo).getByRole('button', { name: 'Crear horario' }))

    expect(vinculos.crearHorario).toHaveBeenCalledWith('s-1', {
      dia_semana: 3, hora_inicio: '14:00', hora_fin: '15:30', aula: 'Lab 2',
      latitud: -12.0561, longitud: -77.0844, radio_metros: 40,
    })
    expect(await screen.findByText('Horario del miércoles 14:00–15:30 guardado.')).toBeInTheDocument()
  })

  it('pestaña horarios: valida horas y coordenadas incompletas', async () => {
    renderPagina()
    await userEvent.click(await screen.findByRole('tab', { name: 'Horarios semanales' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Nuevo horario' }))
    const dialogo = screen.getByRole('dialog', { name: 'Nuevo horario' })
    await userEvent.clear(within(dialogo).getByLabelText('Hora de fin'))
    await userEvent.type(within(dialogo).getByLabelText('Hora de fin'), '07:00')
    await userEvent.type(within(dialogo).getByLabelText('Latitud'), '-12.05')
    await userEvent.type(within(dialogo).getByLabelText('Radio (m)'), '30')
    await userEvent.click(within(dialogo).getByRole('button', { name: 'Crear horario' }))

    expect(within(dialogo).getByText('La hora de fin debe ser posterior al inicio.')).toBeInTheDocument()
    expect(within(dialogo).getByText('Indica latitud y longitud juntas, o ninguna.')).toBeInTheDocument()
    expect(within(dialogo).getByText('El radio requiere coordenadas.')).toBeInTheDocument()
    expect(vinculos.crearHorario).not.toHaveBeenCalled()
  })

  it('pestaña horarios: muestra el cruce detectado por el backend', async () => {
    vinculos.crearHorario.mockRejectedValue(error409('El horario se cruza con el bloque del lunes 08:00–10:00 de esta sección'))
    renderPagina()
    await userEvent.click(await screen.findByRole('tab', { name: 'Horarios semanales' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Nuevo horario' }))
    const dialogo = screen.getByRole('dialog', { name: 'Nuevo horario' })
    await userEvent.click(within(dialogo).getByRole('button', { name: 'Crear horario' }))
    expect(await within(dialogo).findByRole('alert')).toHaveTextContent('se cruza')
  })
})
