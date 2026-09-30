import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders } from 'axios'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { asistenciaService } from '../../services/asistencia.service'
import { misCursosService } from '../../services/vinculos.service'
import { resumen as usuarioResumen } from '../../test/vinculosMocks'
import type { AsistenciaItem, ResumenAsistencia, SesionClase } from '../../types/asistencia.types'
import SesionClasePage from './SesionClasePage'

vi.mock('../../services/asistencia.service', () => ({
  asistenciaService: { sesiones: vi.fn(), abrir: vi.fn(), cerrar: vi.fn(), lista: vi.fn(), guardar: vi.fn() },
}))
vi.mock('../../services/vinculos.service', () => ({ misCursosService: { docente: vi.fn() } }))
vi.mock('../../services/qr.service', () => ({
  qrService: { token: vi.fn().mockResolvedValue({ token: 'tok', expira_en: '2026-09-28T13:00:15Z', vigencia_segundos: 15 }) },
}))

const servicio = vi.mocked(asistenciaService)

const RESUMEN_VACIO: ResumenAsistencia = { total: 0, presentes: 0, tardanzas: 0, ausentes: 0, justificados: 0, sin_marcar: 0 }

const sesion = (s: Partial<SesionClase> = {}): SesionClase => ({
  id: 'ses-1', seccion_id: 's-1', abierta_por_id: 'd-1', horario_id: null, fecha: '2026-09-28',
  hora_apertura: '2026-09-28T13:00:00Z', hora_cierre: null, estado: 'ABIERTA', resumen: RESUMEN_VACIO,
  modo_geo: 'DESACTIVADO', latitud_aula: null, longitud_aula: null, radio_permitido_metros: null, ...s,
})

const item = (id: string, nombres: string, a: Partial<AsistenciaItem> = {}): AsistenciaItem => ({
  estudiante: usuarioResumen({ id, nombres, apellidos: 'Test', email: `${id}@prueba.com` }),
  registro_id: `r-${id}`, estado: 'AUSENTE', metodo: null, fecha_hora_marcado: null, observaciones: null,
  distancia_metros_calculada: null, es_valido_geo: null, ...a,
})

const LISTA = [
  item('e-1', 'Ana'),
  item('e-2', 'Beto', { estado: 'PRESENTE', metodo: 'MANUAL_DOCENTE', fecha_hora_marcado: '2026-09-28T13:05:00Z' }),
  item('e-3', 'Carla', { estado: 'JUSTIFICADO', fecha_hora_marcado: '2026-09-28T13:06:00Z' }),
]

function renderPagina() {
  render(
    <MemoryRouter initialEntries={['/docente/secciones/s-1/asistencia']}>
      <Routes>
        <Route path="/docente/secciones/:seccionId/asistencia" element={<SesionClasePage />} />
      </Routes>
    </MemoryRouter>,
  )
}

const boton = (estado: string, nombre: string) => screen.getByRole('radio', { name: `${estado}: ${nombre} Test` })

describe('SesionClasePage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(misCursosService.docente).mockResolvedValue({
      periodo: { id: 'p-1', nombre: '2026-I', es_actual: true },
      secciones: [{
        seccion: { id: 's-1', codigo: 'SEC-01', capacidad_maxima: 30 },
        curso: { id: 'c-1', codigo: 'CS101', nombre: 'Programación I', carrera_id: 'ca-1' },
        periodo: { id: 'p-1', nombre: '2026-I', es_actual: true },
        es_titular: true, total_matriculados: 3, horarios: [],
      }],
    })
    servicio.sesiones.mockResolvedValue([sesion()])
    servicio.lista.mockResolvedValue({ sesion: sesion(), asistencias: LISTA })
  })

  it('sin sesión abierta ofrece abrirla y luego carga la lista', async () => {
    servicio.sesiones.mockResolvedValueOnce([sesion({ id: 'old', estado: 'FINALIZADA', resumen: { ...RESUMEN_VACIO, presentes: 5 } })])
    servicio.abrir.mockResolvedValue(sesion())
    renderPagina()

    expect(await screen.findByRole('heading', { name: 'Programación I · Sección SEC-01' })).toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'Sesiones anteriores' })).toHaveTextContent('5')
    await userEvent.click(screen.getByRole('button', { name: 'Abrir sesión de clase' }))

    expect(servicio.abrir).toHaveBeenCalledWith('s-1', {})
    expect(await screen.findByRole('list', { name: 'Lista de asistencia' })).toBeInTheDocument()
  })

  it('muestra indicadores en tiempo real y el justificado sin botones', async () => {
    renderPagina()
    const resumen = await screen.findByRole('region', { name: 'Resumen de asistencia' })
    const valor = (etiqueta: string) => within(resumen).getByText(etiqueta).parentElement!.textContent
    expect(valor('Presentes')).toBe('Presentes1')
    expect(valor('Sin marcar')).toBe('Sin marcar1')

    await userEvent.click(boton('Tardanza', 'Ana'))
    expect(valor('Tardanzas')).toBe('Tardanzas1')
    expect(valor('Sin marcar')).toBe('Sin marcar0')
    expect(screen.getByText('· 1 cambio sin guardar')).toBeInTheDocument()

    expect(screen.getByText('Justificado')).toBeInTheDocument()
    expect(screen.queryByRole('radio', { name: 'Presente: Carla Test' })).not.toBeInTheDocument()
  })

  it('volver al estado ya guardado descarta el cambio', async () => {
    renderPagina()
    await screen.findByRole('list', { name: 'Lista de asistencia' })
    await userEvent.click(boton('Ausente', 'Beto'))
    expect(screen.getByRole('button', { name: 'Guardar' })).toBeEnabled()
    await userEvent.click(boton('Presente', 'Beto'))
    expect(screen.getByRole('button', { name: 'Guardar' })).toBeDisabled()
    expect(boton('Presente', 'Beto')).toHaveAttribute('aria-checked', 'true')
  })

  it('guarda solo los cambios en una sola petición', async () => {
    servicio.guardar.mockResolvedValue({
      sesion: sesion(),
      asistencias: [item('e-1', 'Ana', { estado: 'PRESENTE', fecha_hora_marcado: '2026-09-28T13:10:00Z' }), LISTA[1], LISTA[2]],
    })
    renderPagina()
    await screen.findByRole('list', { name: 'Lista de asistencia' })
    await userEvent.click(boton('Presente', 'Ana'))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar' }))

    expect(servicio.guardar).toHaveBeenCalledWith('ses-1', [{ estudiante_id: 'e-1', estado: 'PRESENTE' }])
    expect(await screen.findByText('Asistencia guardada.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Guardar' })).toBeDisabled()
  })

  it('"Todos presentes" marca a todos salvo los justificados', async () => {
    servicio.guardar.mockResolvedValue({ sesion: sesion(), asistencias: LISTA })
    renderPagina()
    await screen.findByRole('list', { name: 'Lista de asistencia' })
    await userEvent.click(screen.getByRole('button', { name: 'Todos presentes' }))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar' }))
    expect(servicio.guardar).toHaveBeenCalledWith('ses-1', [
      { estudiante_id: 'e-1', estado: 'PRESENTE' },
      { estudiante_id: 'e-2', estado: 'PRESENTE' },
    ])
  })

  it('al cerrar guarda los pendientes, cierra y muestra el resumen', async () => {
    servicio.guardar.mockResolvedValue({ sesion: sesion(), asistencias: LISTA })
    servicio.cerrar.mockResolvedValue(
      sesion({ estado: 'FINALIZADA', resumen: { ...RESUMEN_VACIO, total: 3, presentes: 1, tardanzas: 1, justificados: 1 } }),
    )
    renderPagina()
    await screen.findByRole('list', { name: 'Lista de asistencia' })
    await userEvent.click(boton('Tardanza', 'Ana'))
    await userEvent.click(screen.getByRole('button', { name: 'Cerrar sesión de clase' }))

    const dialogo = screen.getByRole('dialog', { name: 'Cerrar sesión de clase' })
    expect(dialogo).toHaveTextContent('Se guardarán los 1 cambio(s) pendientes.')
    servicio.sesiones.mockResolvedValue([sesion({ estado: 'FINALIZADA' })])
    await userEvent.click(within(dialogo).getByRole('button', { name: 'Sí, cerrar sesión' }))

    expect(servicio.guardar).toHaveBeenCalledWith('ses-1', [{ estudiante_id: 'e-1', estado: 'TARDANZA' }])
    expect(servicio.cerrar).toHaveBeenCalledWith('ses-1')
    expect(await screen.findByText('Sesión cerrada: 1 presentes, 1 tardanzas y 0 ausentes.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Abrir sesión de clase' })).toBeInTheDocument()
  })

  it('muestra el error del backend (por ejemplo, sesión ya cerrada)', async () => {
    const config = { headers: new AxiosHeaders() }
    servicio.guardar.mockRejectedValue(
      new AxiosError('409', 'ERR_BAD_REQUEST', config, null, {
        status: 409, statusText: '', headers: {}, config,
        data: { detail: 'La sesión está cerrada; la asistencia ya no puede modificarse' },
      }),
    )
    renderPagina()
    await screen.findByRole('list', { name: 'Lista de asistencia' })
    await userEvent.click(boton('Presente', 'Ana'))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('La sesión está cerrada')
  })

  it('proyecta el QR y al cerrarlo refresca la lista (por los marcados con QR)', async () => {
    renderPagina()
    await screen.findByRole('list', { name: 'Lista de asistencia' })
    const llamadasIniciales = servicio.lista.mock.calls.length
    await userEvent.click(screen.getByRole('button', { name: 'Proyectar QR' }))

    expect(await screen.findByRole('dialog', { name: 'Código QR de asistencia' })).toBeInTheDocument()
    expect(await screen.findByTitle('Código QR de asistencia')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Cerrar' }))

    expect(screen.queryByRole('dialog', { name: 'Código QR de asistencia' })).not.toBeInTheDocument()
    expect(servicio.lista.mock.calls.length).toBeGreaterThan(llamadasIniciales)
  })

  it('muestra la geocerca de la sesión y el resultado de cada estudiante', async () => {
    const conGeo = sesion({ modo_geo: 'OBLIGATORIO', latitud_aula: -12.05, longitud_aula: -77.08, radio_permitido_metros: 50 })
    servicio.sesiones.mockResolvedValue([conGeo])
    servicio.lista.mockResolvedValue({
      sesion: conGeo,
      asistencias: [
        item('e-1', 'Ana', {
          estado: 'PRESENTE', metodo: 'QR_DINAMICO', fecha_hora_marcado: '2026-09-28T13:02:00Z',
          distancia_metros_calculada: 18.4, es_valido_geo: true,
        }),
        item('e-2', 'Beto', {
          estado: 'PRESENTE', metodo: 'QR_DINAMICO', fecha_hora_marcado: '2026-09-28T13:03:00Z',
          distancia_metros_calculada: 212.6, es_valido_geo: false,
        }),
      ],
    })
    renderPagina()
    expect(await screen.findByText(/Geolocalización obligatoria \(radio 50 m\)/)).toBeInTheDocument()
    expect(screen.getByText('Dentro del aula · 18 m')).toBeInTheDocument()
    expect(screen.getByText('Fuera de rango · 213 m')).toBeInTheDocument()
    expect(screen.getAllByText(/con QR$/)).toHaveLength(2)
  })
})
