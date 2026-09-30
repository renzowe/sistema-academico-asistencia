import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AuthContext } from '../context/authContextValue'
import { auditoriaService } from '../services/auditoria.service'
import { institucionesService } from '../services/instituciones.service'
import { justificacionesService } from '../services/justificaciones.service'
import { miInstitucionService, reportesService } from '../services/reportes.service'
import { misCursosService } from '../services/vinculos.service'
import { indicadores, seccionIndicadores } from '../test/reportesMocks'
import { usuarioDePrueba } from '../test/renderConAuth'
import type { RolUsuario } from '../types/user.types'
import AdminDashboard from './admin/AdminDashboard'
import DocenteDashboard from './docente/DocenteDashboard'
import SuperadminDashboard from './superadmin/SuperadminDashboard'

vi.mock('../services/instituciones.service', () => ({ institucionesService: { estadisticas: vi.fn() } }))
vi.mock('../services/auditoria.service', () => ({ auditoriaService: { listar: vi.fn() } }))
vi.mock('../services/reportes.service', () => ({
  reportesService: { kpis: vi.fn(), docente: vi.fn() },
  miInstitucionService: { resumen: vi.fn() },
}))
vi.mock('../services/vinculos.service', () => ({ misCursosService: { docente: vi.fn() } }))
vi.mock('../services/justificaciones.service', () => ({ justificacionesService: { bandeja: vi.fn() } }))

const PERIODO = { id: 'p-1', nombre: '2026-I', es_actual: true }
const POLITICA = { umbral_inasistencia: 30, tardanzas_por_falta: 0 }

function renderComo(rol: RolUsuario, ui: React.ReactNode) {
  render(
    <AuthContext.Provider
      value={{ status: 'authenticated', user: usuarioDePrueba(rol), cierreExplicito: false, login: vi.fn(), logout: vi.fn() }}
    >
      <MemoryRouter>{ui}</MemoryRouter>
    </AuthContext.Provider>,
  )
}

function sinTextosDeDesarrollo() {
  expect(document.body).not.toHaveTextContent(/Fase \d|Próximos módulos/)
}

beforeEach(() => vi.clearAllMocks())

describe('Panel del SUPERADMIN', () => {
  beforeEach(() => {
    vi.mocked(institucionesService.estadisticas).mockResolvedValue({
      total: 5, activas: 4, suspendidas: 1, total_usuarios: 1250,
      administradores: 6, docentes: 44, estudiantes: 950,
      activas_sin_administrador: 1, sesiones_ultimos_7_dias: 87, instituciones_con_actividad: 3,
    })
    vi.mocked(auditoriaService.listar).mockResolvedValue({
      items: [{
        id: 'a-1', created_at: '2026-09-28T10:15:00', accion: 'INSTITUCION_SUSPENDIDA', entidad_afectada: 'institucion',
        entidad_id: 'i-2', valores_anteriores: null, valores_nuevos: null, ip_address: null, user_agent: null,
        usuario: { id: 's-1', nombre: 'Ana Pérez', email: 'a@p.com', rol: 'SUPERADMIN' },
        institucion: { id: 'i-2', nombre: 'Instituto Norte' },
      }],
      total: 1, page: 1, page_size: 5, pages: 1,
    })
  })

  it('mantiene las tarjetas de instituciones y añade usuarios por rol, uso y actividad', async () => {
    renderComo('SUPERADMIN', <SuperadminDashboard />)
    const instituciones = await screen.findByRole('region', { name: 'Instituciones' })
    expect(within(instituciones).getByText('Instituciones registradas').parentElement).toHaveTextContent('5')
    expect(within(instituciones).getByText('Suspendidas').parentElement).toHaveTextContent('1')

    const uso = screen.getByRole('region', { name: 'Usuarios y uso' })
    expect(uso).toHaveTextContent('Docentes44')
    expect(uso).toHaveTextContent('Estudiantes950')
    expect(uso).toHaveTextContent('Clases (últimos 7 días)87En 3 de 4 instituciones activas')

    expect(screen.getByRole('status')).toHaveTextContent('Hay 1 institución activa sin ningún administrador activo')

    const actividad = screen.getByRole('region', { name: 'Actividad reciente' })
    expect(await within(actividad).findByText('Institución suspendida')).toBeInTheDocument()
    expect(actividad).toHaveTextContent('Instituto Norte · Ana Pérez')
    expect(within(actividad).getByRole('link', { name: 'Ver auditoría' })).toHaveAttribute('href', '/superadmin/auditoria')
    expect(auditoriaService.listar).toHaveBeenCalledWith({}, 1, 5)
    sinTextosDeDesarrollo()
  })
})

describe('Panel del ADMIN_INSTITUCION', () => {
  beforeEach(() => {
    vi.mocked(miInstitucionService.resumen).mockResolvedValue({
      periodo: { id: 'p-1', nombre: '2026-I', fecha_inicio: '2026-03-01', fecha_fin: '2026-07-31' },
      estudiantes_activos: 320, docentes_activos: 18, carreras_activas: 3, cursos: 24,
      secciones: 30, matriculas: 910, justificaciones_pendientes: 4,
    })
    vi.mocked(reportesService.kpis).mockResolvedValue({
      periodo: PERIODO, politica: POLITICA, sesiones_cerradas: 42,
      indicadores: indicadores({ porcentaje_asistencia: 88.1, porcentaje_inasistencia: 9.5, total_sesiones: 42 }),
      matriculas_en_riesgo: 3,
      secciones: [
        seccionIndicadores({ seccion_id: 's-1', indicadores: indicadores({ porcentaje_inasistencia: 12, total_sesiones: 8 }) }),
        seccionIndicadores({ seccion_id: 's-2', seccion_codigo: 'SEC-02', indicadores: indicadores({ porcentaje_inasistencia: 35, total_sesiones: 8 }) }),
        seccionIndicadores({ seccion_id: 's-3', seccion_codigo: 'SEC-03', indicadores: indicadores({ total_sesiones: 0 }) }),
      ],
    })
  })

  it('muestra periodo vigente, conteos enlazados, asistencia y secciones críticas', async () => {
    renderComo('ADMIN_INSTITUCION', <AdminDashboard />)
    expect(await screen.findByText(/Periodo 2026-I \(01 mar\.? 2026 – 31 jul\.? 2026\)/)).toBeInTheDocument()

    const conteos = screen.getByRole('region', { name: 'Comunidad y estructura académica' })
    expect(within(conteos).getByRole('link', { name: /Estudiantes activos\s*320/ })).toHaveAttribute('href', '/admin/usuarios')
    expect(within(conteos).getByRole('link', { name: /Cursos\s*24\s*3 carreras activas/ })).toHaveAttribute('href', '/admin/carreras')
    expect(within(conteos).getByRole('link', { name: /Matrículas del periodo\s*910/ })).toBeInTheDocument()
    expect(within(conteos).getByRole('link', { name: /Justificaciones pendientes\s*4\s*Por revisar/ })).toHaveAttribute('href', '/admin/justificaciones')

    const asistencia = await screen.findByRole('region', { name: 'Asistencia del periodo' })
    expect(asistencia).toHaveTextContent('Asistencia global88.1 %')
    expect(asistencia).toHaveTextContent('Matrículas en riesgo3')

    // Ordenadas por inasistencia; sin clases cerradas no aparecen
    const ranking = screen.getByRole('region', { name: 'Secciones con mayor inasistencia' })
    const enlaces = within(ranking).getAllByRole('link')
    expect(enlaces.map((a) => a.getAttribute('href'))).toEqual(['/admin/secciones/s-2/reporte', '/admin/secciones/s-1/reporte'])
    expect(within(ranking).getAllByText('⚠ sobre el umbral')).toHaveLength(1)
    sinTextosDeDesarrollo()
  })

  it('sin periodo vigente lo indica y enlaza a Periodos', async () => {
    vi.mocked(miInstitucionService.resumen).mockResolvedValue({
      periodo: null, estudiantes_activos: 0, docentes_activos: 0, carreras_activas: 0, cursos: 0,
      secciones: 0, matriculas: 0, justificaciones_pendientes: 0,
    })
    vi.mocked(reportesService.kpis).mockResolvedValue({
      periodo: null, politica: POLITICA, sesiones_cerradas: 0, indicadores: indicadores(), matriculas_en_riesgo: 0, secciones: [],
    })
    renderComo('ADMIN_INSTITUCION', <AdminDashboard />)
    const aviso = await screen.findByRole('status')
    expect(aviso).toHaveTextContent('No hay un periodo académico vigente')
    expect(within(aviso).getByRole('link', { name: 'Configurar periodos' })).toHaveAttribute('href', '/admin/periodos')
    expect(screen.queryByRole('region', { name: 'Asistencia del periodo' })).not.toBeInTheDocument()
  })
})

describe('Panel del DOCENTE', () => {
  const horario = (id: string, dia: number, inicio: string, fin: string) => ({
    id, seccion_id: 'x', dia_semana: dia, hora_inicio: inicio, hora_fin: fin, aula: 'A-101', latitud: null, longitud: null,
  })
  const seccion = (id: string, codigo: string, nombre: string, horarios: ReturnType<typeof horario>[]) => ({
    seccion: { id, codigo }, curso: { id: `c-${id}`, codigo: `CS-${id}`, nombre, carrera_id: 'ca' }, periodo: PERIODO,
    es_titular: true, total_matriculados: 20, horarios,
  })

  beforeEach(() => {
    // Lunes 28/09/2026, 10:30 hora local
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date(2026, 8, 28, 10, 30))
    vi.mocked(misCursosService.docente).mockResolvedValue({
      periodo: PERIODO,
      secciones: [
        seccion('s-1', 'SEC-01', 'Programación I', [horario('h-1', 1, '14:00:00', '16:00:00'), horario('h-2', 3, '08:00:00', '10:00:00')]),
        seccion('s-2', 'SEC-02', 'Cálculo I', [horario('h-3', 1, '10:00:00', '12:00:00')]),
        seccion('s-3', 'SEC-03', 'Física', [horario('h-4', 1, '07:00:00', '09:00:00')]),
      ],
    } as never)
    vi.mocked(reportesService.docente).mockResolvedValue({
      periodo: PERIODO, politica: POLITICA,
      secciones: [
        seccionIndicadores({ seccion_id: 's-1', estudiantes_en_riesgo: 2, indicadores: indicadores({ porcentaje_inasistencia: 31, total_sesiones: 5 }) }),
        seccionIndicadores({ seccion_id: 's-2', estudiantes_en_riesgo: 1, indicadores: indicadores({ porcentaje_inasistencia: 5, total_sesiones: 5 }) }),
      ],
    })
    vi.mocked(justificacionesService.bandeja).mockResolvedValue({ items: [], total: 3, page: 1, page_size: 1, pages: 3 })
  })

  afterEach(() => vi.useRealTimers())

  it('prioriza las clases de hoy, en orden y con acceso a tomar asistencia', async () => {
    renderComo('DOCENTE', <DocenteDashboard />)
    const hoy = screen.getByRole('region', { name: 'Clases de hoy · Lunes' })
    const clases = await within(hoy).findAllByRole('listitem')
    expect(clases.map((li) => li.querySelector('p')?.textContent)).toEqual([
      '07:00–09:00 · Física',
      '10:00–12:00 · Cálculo I',
      '14:00–16:00 · Programación I',
    ])
    expect(clases[0]).toHaveTextContent('Terminó')
    expect(clases[1]).toHaveTextContent('En curso')
    expect(clases[2]).toHaveTextContent('Próxima')
    expect(within(clases[1]).getByRole('link', { name: 'Tomar asistencia de Cálculo I sección SEC-02' }))
      .toHaveAttribute('href', '/docente/secciones/s-2/asistencia')
  })

  it('resume secciones, riesgo y justificaciones pendientes sin cargar listados', async () => {
    renderComo('DOCENTE', <DocenteDashboard />)
    const resumen = screen.getByRole('region', { name: 'Resumen' })
    expect(await within(resumen).findByRole('link', { name: /Secciones asignadas\s*3/ })).toHaveAttribute('href', '/docente/mis-cursos')
    expect(resumen).toHaveTextContent('Estudiantes matriculados60')
    expect(await within(resumen).findByRole('link', { name: /Estudiantes en riesgo\s*3/ })).toHaveAttribute('href', '/docente/reportes')
    expect(within(resumen).getByRole('link', { name: /Justificaciones pendientes\s*3/ })).toHaveAttribute('href', '/docente/justificaciones')
    expect(justificacionesService.bandeja).toHaveBeenCalledWith('PENDIENTE', 1, 1)

    const asistencia = screen.getByRole('region', { name: 'Asistencia de mis secciones' })
    expect(within(asistencia).getAllByRole('link')[0]).toHaveAttribute('href', '/docente/secciones/s-1/reporte')
    sinTextosDeDesarrollo()
  })

  it('sin clases hoy lo indica', async () => {
    vi.setSystemTime(new Date(2026, 8, 29, 9, 0)) // martes
    renderComo('DOCENTE', <DocenteDashboard />)
    expect(await screen.findByText('No tienes clases programadas para hoy.')).toBeInTheDocument()
  })
})
