import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { configuracionService, reportesService } from '../services/reportes.service'
import { renderConAuth, usuarioDePrueba } from '../test/renderConAuth'
import { indicadores, sabana, seccionIndicadores } from '../test/reportesMocks'
import AdminConfiguracion from './admin/AdminConfiguracion'
import ReporteSeccionAdminPage from './admin/ReporteSeccionAdminPage'
import ReportesInstitucionPage from './admin/ReportesInstitucionPage'

vi.mock('../services/reportes.service', () => ({
  reportesService: {
    sabana: vi.fn(), exportarExcel: vi.fn(), kpis: vi.fn(), docente: vi.fn(), resumenEstudiante: vi.fn(),
  },
  configuracionService: { obtener: vi.fn(), actualizar: vi.fn() },
}))

const reportes = vi.mocked(reportesService)
const configuracion = vi.mocked(configuracionService)
const POLITICA = { umbral_inasistencia: 30, tardanzas_por_falta: 0 }
const PERIODO = { id: 'p-1', nombre: '2026-I', es_actual: true }

function renderSabana() {
  render(
    <MemoryRouter initialEntries={['/admin/secciones/s-1/reporte']}>
      <Routes>
        <Route path="/admin/secciones/:seccionId/reporte" element={<ReporteSeccionAdminPage />} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('Reporte de sección (sábana)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    reportes.sabana.mockResolvedValue(sabana())
  })

  it('muestra la matriz con letras por estado, porcentajes y condición', async () => {
    renderSabana()
    expect(await screen.findByRole('heading', { name: 'Reporte · Programación I · Sección SEC-01' })).toBeInTheDocument()
    const tabla = screen.getByRole('table', { name: 'Asistencia por estudiante y fecha' })
    const [, filaAna, filaBeto] = within(tabla).getAllByRole('row')
    expect(within(filaAna).getByRole('rowheader')).toHaveTextContent('Pérez, Ana')
    expect(within(filaAna).getByTitle(/^Presente/)).toHaveTextContent('P')
    expect(within(filaAna).getByTitle(/^Ausente/)).toHaveTextContent('A')
    expect(within(filaAna).getByText('⚠ En riesgo')).toBeInTheDocument()
    expect(within(filaBeto).getByTitle('Sin registro')).toBeInTheDocument()
    expect(screen.getByText('1 de 2')).toBeInTheDocument() // estudiantes en riesgo
    expect(reportes.sabana).toHaveBeenCalledWith('s-1', {})
  })

  it('filtra por rango de fechas y valida el orden', async () => {
    renderSabana()
    await screen.findByRole('table')
    await userEvent.type(screen.getByLabelText('Desde'), '2026-09-10')
    await userEvent.type(screen.getByLabelText('Hasta'), '2026-09-01')
    await userEvent.click(screen.getByRole('button', { name: 'Aplicar' }))
    expect(screen.getByRole('alert')).toHaveTextContent('La fecha inicial debe ser anterior o igual a la final.')

    await userEvent.clear(screen.getByLabelText('Hasta'))
    await userEvent.type(screen.getByLabelText('Hasta'), '2026-09-30')
    await userEvent.click(screen.getByRole('button', { name: 'Aplicar' }))
    expect(reportes.sabana).toHaveBeenLastCalledWith('s-1', { desde: '2026-09-10', hasta: '2026-09-30' })
  })

  it('exporta a Excel con el mismo rango', async () => {
    reportes.exportarExcel.mockResolvedValue('asistencia_CS101_SEC-01_2026-I.xlsx')
    renderSabana()
    await screen.findByRole('table')
    await userEvent.click(screen.getByRole('button', { name: 'Exportar a Excel' }))
    expect(reportes.exportarExcel).toHaveBeenCalledWith('s-1', {})
    expect(await screen.findByText('Descargado: asistencia_CS101_SEC-01_2026-I.xlsx')).toBeInTheDocument()
  })
})

describe('Reportes de la institución', () => {
  it('muestra KPIs, el comparativo y enlaces al detalle', async () => {
    reportes.kpis.mockResolvedValue({
      periodo: PERIODO, politica: POLITICA, sesiones_cerradas: 42,
      indicadores: indicadores({ porcentaje_asistencia: 88.1, porcentaje_inasistencia: 9.5 }),
      matriculas_en_riesgo: 3,
      secciones: [seccionIndicadores({ indicadores: indicadores({ porcentaje_inasistencia: 35, total_sesiones: 10 }) })],
    })
    render(<ReportesInstitucionPage />, { wrapper: MemoryRouter })
    const kpis = await screen.findByRole('region', { name: 'Indicadores de la institución' })
    expect(kpis).toHaveTextContent('Sesiones cerradas42')
    expect(kpis).toHaveTextContent('Asistencia global88.1 %')
    expect(kpis).toHaveTextContent('Matrículas en riesgo3')
    expect(screen.getByRole('img', { name: /CS101 · SEC-01: 35 % de inasistencia, sobre el umbral/ })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ver reporte de CS101 · SEC-01' })).toHaveAttribute('href', '/admin/secciones/s-1/reporte')
  })
})

describe('Panel del estudiante', () => {
  it('muestra indicadores circulares por curso y avisa del riesgo', async () => {
    reportes.resumenEstudiante.mockResolvedValue({
      estudiante: { id: 'u-1', nombres: 'Ana', apellidos: 'Pérez', email: 'a@b.c', numero_documento: null, esta_activo: true },
      periodo: PERIODO, politica: POLITICA,
      cursos: [
        { seccion_id: 's-1', seccion_codigo: 'SEC-01', curso: seccionIndicadores().curso,
          indicadores: indicadores({ porcentaje_asistencia: 60, porcentaje_inasistencia: 40, en_riesgo: true, faltas_computables: 4 }) },
        { seccion_id: 's-2', seccion_codigo: 'G-A', curso: { id: 'c-2', codigo: 'MA101', nombre: 'Cálculo I', carrera_id: 'ca-1' },
          indicadores: indicadores({ total_sesiones: 0 }) },
      ],
    })
    renderConAuth('/estudiante/dashboard', { status: 'authenticated', user: usuarioDePrueba('ESTUDIANTE') })
    expect(await screen.findByRole('figure', { name: 'Programación I: 60 % de asistencia, en riesgo' })).toBeInTheDocument()
    expect(screen.getByRole('figure', { name: 'Cálculo I: sin clases cerradas' })).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('Alcanzaste el límite de inasistencia en Programación I')
    expect(reportes.resumenEstudiante).toHaveBeenCalledWith('u-1')
  })
})

describe('Configuración institucional (admin)', () => {
  const CONFIG = {
    tolerancia_tardanza_minutos: 20, umbral_inasistencia: 30, modo_geo_por_defecto: 'DESACTIVADO' as const,
    radio_geo_por_defecto_metros: 50, plazo_justificacion_dias: 7, docente_resuelve_justificaciones: true,
    tardanzas_por_falta: 0,
  }

  beforeEach(() => {
    vi.clearAllMocks()
    configuracion.obtener.mockResolvedValue(CONFIG)
  })

  it('carga, valida y guarda las políticas', async () => {
    configuracion.actualizar.mockImplementation(async (c) => c)
    render(<AdminConfiguracion />)
    const umbral = await screen.findByLabelText('Umbral de inasistencia (%)')
    expect(umbral).toHaveValue('30')
    expect(screen.getByLabelText('Tolerancia de tardanza (min)')).toHaveValue('20')

    await userEvent.clear(umbral)
    await userEvent.type(umbral, '0')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar configuración' }))
    expect(screen.getByText('Entre 1 y 100 %.')).toBeInTheDocument()
    expect(configuracion.actualizar).not.toHaveBeenCalled()

    await userEvent.clear(umbral)
    await userEvent.type(umbral, '25')
    await userEvent.clear(screen.getByLabelText('Tardanzas que equivalen a una falta'))
    await userEvent.type(screen.getByLabelText('Tardanzas que equivalen a una falta'), '3')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar configuración' }))
    expect(configuracion.actualizar).toHaveBeenCalledWith({ ...CONFIG, umbral_inasistencia: 25, tardanzas_por_falta: 3 })
    expect(await screen.findByText(/Configuración guardada/)).toBeInTheDocument()
  })
})
