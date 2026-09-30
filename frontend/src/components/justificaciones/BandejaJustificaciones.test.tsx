import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { justificacionesService } from '../../services/justificaciones.service'
import { justificacion } from '../../test/justificacionMocks'
import BandejaJustificaciones from './BandejaJustificaciones'

vi.mock('../../services/justificaciones.service', () => ({
  justificacionesService: { bandeja: vi.fn(), resolver: vi.fn(), abrirDocumento: vi.fn().mockResolvedValue(undefined) },
}))

const servicio = vi.mocked(justificacionesService)
const pagina = (items: ReturnType<typeof justificacion>[]) => ({ items, total: items.length, page: 1, page_size: 20, pages: items.length ? 1 : 0 })

describe('BandejaJustificaciones', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    servicio.bandeja.mockResolvedValue(pagina([justificacion()]))
  })

  it('muestra las pendientes con datos del alumno, curso, fecha y motivo', async () => {
    render(<BandejaJustificaciones descripcion="Solicitudes" />)
    const solicitud = (await screen.findAllByRole('listitem'))[0]
    expect(solicitud).toHaveTextContent('Pérez, Ana')
    expect(solicitud).toHaveTextContent('CS101 Programación I · SEC-01 · Clase del')
    expect(solicitud).toHaveTextContent('Cita médica programada')
    expect(servicio.bandeja).toHaveBeenCalledWith('PENDIENTE', 1)

    await userEvent.click(within(solicitud).getByRole('button', { name: 'Ver comprobante de Ana Pérez' }))
    expect(servicio.abrirDocumento).toHaveBeenCalledWith('j-1')
  })

  it('aprueba con comentario opcional y recarga', async () => {
    servicio.resolver.mockResolvedValue(justificacion({ estado: 'APROBADA' }))
    render(<BandejaJustificaciones descripcion="Solicitudes" />)
    await userEvent.click(await screen.findByRole('button', { name: 'Aprobar justificación de Ana Pérez' }))
    const dialogo = screen.getByRole('dialog', { name: 'Aprobar justificación' })
    expect(dialogo).toHaveTextContent('pasará de «Ausente» a «Justificado»')
    await userEvent.click(within(dialogo).getByRole('button', { name: 'Sí, aprobar' }))

    expect(servicio.resolver).toHaveBeenCalledWith('j-1', 'APROBADA', undefined)
    expect(await screen.findByText('Justificación de Ana Pérez aprobada.')).toBeInTheDocument()
    expect(servicio.bandeja).toHaveBeenCalledTimes(2)
  })

  it('rechazar exige un motivo para el estudiante', async () => {
    servicio.resolver.mockResolvedValue(justificacion({ estado: 'RECHAZADA' }))
    render(<BandejaJustificaciones descripcion="Solicitudes" />)
    await userEvent.click(await screen.findByRole('button', { name: 'Rechazar justificación de Ana Pérez' }))
    const dialogo = screen.getByRole('dialog', { name: 'Rechazar justificación' })

    await userEvent.click(within(dialogo).getByRole('button', { name: 'Sí, rechazar' }))
    expect(within(dialogo).getByText('Indica el motivo del rechazo; el estudiante podrá leerlo.')).toBeInTheDocument()
    expect(servicio.resolver).not.toHaveBeenCalled()

    await userEvent.type(within(dialogo).getByLabelText('Motivo del rechazo'), 'Documento ilegible')
    await userEvent.click(within(dialogo).getByRole('button', { name: 'Sí, rechazar' }))
    expect(servicio.resolver).toHaveBeenCalledWith('j-1', 'RECHAZADA', 'Documento ilegible')
  })

  it('sin permiso para resolver no ofrece acciones', async () => {
    servicio.bandeja.mockResolvedValue(pagina([justificacion({ puede_resolver: false })]))
    render(<BandejaJustificaciones descripcion="Solicitudes" />)
    expect(await screen.findByText('La resuelve la administración de la institución.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Aprobar/ })).not.toBeInTheDocument()
  })

  it('cambia de pestaña para ver resueltas o todas', async () => {
    render(<BandejaJustificaciones descripcion="Solicitudes" />)
    await screen.findAllByRole('listitem')
    await userEvent.click(screen.getByRole('tab', { name: 'Rechazadas' }))
    expect(servicio.bandeja).toHaveBeenLastCalledWith('RECHAZADA', 1)
    await userEvent.click(screen.getByRole('tab', { name: 'Todas' }))
    expect(servicio.bandeja).toHaveBeenLastCalledWith(null, 1)
  })
})
