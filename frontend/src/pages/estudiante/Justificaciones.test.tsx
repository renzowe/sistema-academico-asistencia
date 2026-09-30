import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders } from 'axios'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { justificacionesService } from '../../services/justificaciones.service'
import { justificacion, miAsistencia } from '../../test/justificacionMocks'
import HistorialAsistenciasPage from './HistorialAsistenciasPage'
import MisJustificacionesPage from './MisJustificacionesPage'

vi.mock('../../services/justificaciones.service', () => ({
  justificacionesService: {
    misAsistencias: vi.fn(), justificar: vi.fn(), misSolicitudes: vi.fn(),
    abrirDocumento: vi.fn().mockResolvedValue(undefined),
  },
}))

const servicio = vi.mocked(justificacionesService)
const PERIODO = { id: 'p-1', nombre: '2026-I', es_actual: true }

const renderHistorial = () => render(<HistorialAsistenciasPage />, { wrapper: MemoryRouter })

describe('HistorialAsistenciasPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    servicio.misAsistencias.mockResolvedValue({
      periodo: PERIODO,
      items: [
        miAsistencia(),
        miAsistencia({ registro_id: 'r-2', estado: 'PRESENTE', puede_justificar: false, plazo_hasta: null }),
        miAsistencia({ registro_id: 'r-3', estado: 'TARDANZA', puede_justificar: false, plazo_hasta: '2026-09-01' }),
        miAsistencia({ registro_id: 'r-4', estado: 'AUSENTE', puede_justificar: false, justificacion: { id: 'j-9', estado: 'RECHAZADA' } }),
      ],
    })
  })

  it('muestra el estado de cada clase y cuándo se puede justificar', async () => {
    renderHistorial()
    const filas = (await screen.findAllByRole('row')).slice(1)
    expect(within(filas[0]).getByRole('button', { name: /Solicitar justificación/ })).toBeInTheDocument()
    expect(within(filas[1]).getByText('Presente')).toBeInTheDocument()
    expect(within(filas[1]).queryByRole('button')).not.toBeInTheDocument()
    expect(within(filas[2]).getByText('Plazo vencido')).toBeInTheDocument()
    expect(within(filas[3]).getByText('Rechazada')).toBeInTheDocument()
  })

  it('envía la solicitud con motivo y comprobante y recarga el historial', async () => {
    servicio.justificar.mockResolvedValue(justificacion())
    renderHistorial()
    await userEvent.click(await screen.findByRole('button', { name: /Solicitar justificación/ }))

    const dialogo = screen.getByRole('dialog', { name: 'Solicitar justificación' })
    expect(dialogo).toHaveTextContent('Puedes solicitarla hasta el')
    const archivo = new File(['%PDF-1.4'], 'certificado.pdf', { type: 'application/pdf' })
    await userEvent.type(within(dialogo).getByLabelText('Motivo'), 'Cita médica programada')
    await userEvent.upload(within(dialogo).getByLabelText('Comprobante (opcional)'), archivo)
    await userEvent.click(within(dialogo).getByRole('button', { name: 'Enviar solicitud' }))

    expect(servicio.justificar).toHaveBeenCalledWith('r-1', 'Cita médica programada', archivo)
    expect(await screen.findByText(/Solicitud enviada/)).toBeInTheDocument()
    expect(servicio.misAsistencias).toHaveBeenCalledTimes(2)
  })

  it('valida motivo corto y tipo de archivo antes de enviar', async () => {
    renderHistorial()
    await userEvent.click(await screen.findByRole('button', { name: /Solicitar justificación/ }))
    const dialogo = screen.getByRole('dialog', { name: 'Solicitar justificación' })
    await userEvent.type(within(dialogo).getByLabelText('Motivo'), 'corto')
    // applyAccept: false simula un navegador que deja elegir cualquier archivo
    await userEvent.upload(
      within(dialogo).getByLabelText('Comprobante (opcional)'),
      new File(['hola'], 'notas.txt', { type: 'text/plain' }),
      { applyAccept: false },
    )
    await userEvent.click(within(dialogo).getByRole('button', { name: 'Enviar solicitud' }))
    expect(within(dialogo).getByText('Describe el motivo con al menos 10 caracteres.')).toBeInTheDocument()
    expect(within(dialogo).getByText('Adjunta un PDF o una imagen JPG, PNG o WEBP.')).toBeInTheDocument()
    expect(servicio.justificar).not.toHaveBeenCalled()
  })

  it('muestra el error del backend (por ejemplo, plazo vencido)', async () => {
    const config = { headers: new AxiosHeaders() }
    servicio.justificar.mockRejectedValue(
      new AxiosError('409', 'ERR_BAD_REQUEST', config, null, {
        status: 409, statusText: '', headers: {}, config,
        data: { detail: 'Venció el plazo para justificar esta clase (hasta el 05/10/2026)' },
      }),
    )
    renderHistorial()
    await userEvent.click(await screen.findByRole('button', { name: /Solicitar justificación/ }))
    const dialogo = screen.getByRole('dialog', { name: 'Solicitar justificación' })
    await userEvent.type(within(dialogo).getByLabelText('Motivo'), 'Cita médica programada')
    await userEvent.click(within(dialogo).getByRole('button', { name: 'Enviar solicitud' }))
    expect(await within(dialogo).findByRole('alert')).toHaveTextContent('Venció el plazo')
  })
})

describe('MisJustificacionesPage', () => {
  beforeEach(() => vi.clearAllMocks())

  it('lista las solicitudes y muestra el motivo del rechazo', async () => {
    servicio.misSolicitudes.mockResolvedValue([
      justificacion(),
      justificacion({
        id: 'j-2', estado: 'RECHAZADA', tiene_documento: false, revisado_por_nombre: 'Carlos Vega',
        comentario_resolucion: 'El certificado no corresponde a la fecha',
      }),
    ])
    render(<MisJustificacionesPage />, { wrapper: MemoryRouter })

    const tarjetas = await screen.findAllByRole('listitem')
    expect(within(tarjetas[0]).getByText('Pendiente')).toBeInTheDocument()
    expect(within(tarjetas[1]).getByText('Rechazada por Carlos Vega: El certificado no corresponde a la fecha')).toBeInTheDocument()

    await userEvent.click(within(tarjetas[0]).getByRole('button', { name: /Ver comprobante/ }))
    expect(servicio.abrirDocumento).toHaveBeenCalledWith('j-1')
  })
})
