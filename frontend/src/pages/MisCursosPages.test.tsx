import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { misCursosService } from '../services/vinculos.service'
import { horario } from '../test/vinculosMocks'
import type { SeccionDelDocente, SeccionDelEstudiante } from '../types/vinculos.types'
import DocenteMisCursosPage from './docente/MisCursosPage'
import EstudianteMisCursosPage from './estudiante/MisCursosPage'

vi.mock('../services/vinculos.service', () => ({
  misCursosService: { docente: vi.fn(), estudiante: vi.fn() },
}))

const servicio = vi.mocked(misCursosService)
const PERIODO = { id: 'p-1', nombre: '2026-I', es_actual: true }
const curso = (codigo: string, nombre: string) => ({ id: `c-${codigo}`, codigo, nombre, carrera_id: 'ca-1' })

describe('Mis cursos del docente', () => {
  beforeEach(() => vi.clearAllMocks())

  it('muestra tarjetas con rol, matriculados y horarios', async () => {
    const seccion: SeccionDelDocente = {
      seccion: { id: 's-1', codigo: 'SEC-01', capacidad_maxima: 30 },
      curso: curso('CS101', 'Programación I'),
      periodo: PERIODO,
      es_titular: true,
      total_matriculados: 12,
      horarios: [horario({ dia_semana: 3, hora_inicio: '14:00:00', hora_fin: '16:00:00', aula: 'Lab 2' }), horario()],
    }
    servicio.docente.mockResolvedValue({ periodo: PERIODO, secciones: [seccion] })
    render(<DocenteMisCursosPage />, { wrapper: MemoryRouter })

    const tarjeta = await screen.findByRole('article', { name: 'Programación I sección SEC-01' })
    expect(within(tarjeta).getByText('Titular')).toBeInTheDocument()
    expect(within(tarjeta).getByText('12 de 30 estudiantes matriculados')).toBeInTheDocument()
    // Ordenados por día: lunes antes que miércoles
    const dias = within(tarjeta).getAllByText(/^(Lunes|Miércoles)$/).map((e) => e.textContent)
    expect(dias).toEqual(['Lunes', 'Miércoles'])
    expect(screen.getByText('Periodo 2026-I')).toBeInTheDocument()
    expect(within(tarjeta).getByRole('link', { name: 'Tomar asistencia de Programación I sección SEC-01' }))
      .toHaveAttribute('href', '/docente/secciones/s-1/asistencia')
  })

  it('avisa si no hay periodo vigente o no tiene secciones', async () => {
    servicio.docente.mockResolvedValue({ periodo: null, secciones: [] })
    render(<DocenteMisCursosPage />, { wrapper: MemoryRouter })
    expect(await screen.findByText('La institución aún no tiene un periodo académico vigente.')).toBeInTheDocument()
  })
})

describe('Mis cursos del estudiante', () => {
  const programacion: SeccionDelEstudiante = {
    seccion: { id: 's-1', codigo: 'SEC-01', capacidad_maxima: 30 },
    curso: curso('CS101', 'Programación I'),
    periodo: PERIODO,
    fecha_matricula: '2026-03-01T00:00:00Z',
    docentes: [
      { nombres: 'Luis', apellidos: 'Ramos', es_titular: false },
      { nombres: 'Carlos', apellidos: 'Vega', es_titular: true },
    ],
    horarios: [horario({ id: 'h-1', dia_semana: 1 })],
  }
  const calculo: SeccionDelEstudiante = {
    ...programacion,
    seccion: { id: 's-2', codigo: 'G-A', capacidad_maxima: 40 },
    curso: curso('MA101', 'Cálculo I'),
    docentes: [],
    horarios: [horario({ id: 'h-2', seccion_id: 's-2', dia_semana: 1, hora_inicio: '10:00:00', hora_fin: '12:00:00' })],
  }

  beforeEach(() => {
    vi.clearAllMocks()
    servicio.estudiante.mockResolvedValue({ periodo: PERIODO, secciones: [programacion, calculo] })
  })

  it('arma el horario semanal por día y lista asignaturas con su docente titular', async () => {
    render(<EstudianteMisCursosPage />)
    const horarioSemanal = await screen.findByRole('region', { name: 'Horario semanal' })
    const bloques = within(horarioSemanal).getAllByRole('button')
    expect(bloques.map((b) => b.textContent)).toEqual([
      expect.stringContaining('08:00–10:00Programación I'),
      expect.stringContaining('10:00–12:00Cálculo I'),
    ])
    expect(within(horarioSemanal).queryByText('Domingo')).not.toBeInTheDocument() // sin clases el domingo

    const asignaturas = screen.getByRole('region', { name: 'Mis asignaturas' })
    expect(within(asignaturas).getByText('Docente: Carlos Vega')).toBeInTheDocument()
    expect(within(asignaturas).getByText('Docente por asignar')).toBeInTheDocument()
  })

  it('al elegir una asignatura resalta sus clases en el horario', async () => {
    render(<EstudianteMisCursosPage />)
    const asignaturas = await screen.findByRole('region', { name: 'Mis asignaturas' })
    await userEvent.click(within(asignaturas).getByRole('button', { name: /Cálculo I/ }))

    const horarioSemanal = screen.getByRole('region', { name: 'Horario semanal' })
    const [bloqueProgramacion, bloqueCalculo] = within(horarioSemanal).getAllByRole('button')
    expect(bloqueCalculo).toHaveAttribute('aria-pressed', 'true')
    expect(bloqueProgramacion).toHaveAttribute('aria-pressed', 'false')
    expect(bloqueProgramacion.className).toContain('opacity-40')
  })

  it('avisa si no está matriculado en el periodo', async () => {
    servicio.estudiante.mockResolvedValue({ periodo: PERIODO, secciones: [] })
    render(<EstudianteMisCursosPage />)
    expect(await screen.findByText('No estás matriculado en ninguna sección de este periodo.')).toBeInTheDocument()
  })
})
