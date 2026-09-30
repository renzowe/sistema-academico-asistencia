import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { usuariosService } from '../../services/usuarios.service'
import type { Usuario } from '../../types/user.types'
import UsuariosListPage from './UsuariosListPage'

vi.mock('../../services/usuarios.service', () => ({
  usuariosService: {
    listar: vi.fn(),
    cambiarEstado: vi.fn(),
    reenviarInvitacion: vi.fn(),
    enviarRecuperacion: vi.fn(),
    crear: vi.fn(),
    actualizar: vi.fn(),
  },
}))

const servicio = vi.mocked(usuariosService)

function usuario(parcial: Partial<Usuario>): Usuario {
  return {
    id: 'u-1',
    institucion_id: 'i-1',
    email: 'luis@prueba.com',
    nombres: 'Luis',
    apellidos: 'Ramos',
    tipo_documento: 'DNI',
    numero_documento: '44556677',
    rol: 'DOCENTE',
    esta_activo: true,
    estado_cuenta: 'ACTIVADA',
    activado_at: '2026-09-28T00:00:00Z',
    invitacion_expira_en: null,
    created_at: '2026-09-28T00:00:00Z',
    updated_at: '2026-09-28T00:00:00Z',
    ...parcial,
  }
}

const pagina = (items: Usuario[]) => ({ items, total: items.length, page: 1, page_size: 10, pages: 1 })

describe('UsuariosListPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    servicio.listar.mockImplementation(async ({ rol }) =>
      rol === 'DOCENTE'
        ? pagina([usuario({})])
        : pagina([usuario({ id: 'u-2', nombres: 'Ana', apellidos: 'Pérez', email: 'ana@prueba.com', rol: 'ESTUDIANTE', esta_activo: false })]),
    )
  })

  it('muestra los docentes en la pestaña inicial', async () => {
    render(<UsuariosListPage />)
    const fila = (await screen.findByText('Ramos, Luis')).closest('tr')!
    expect(within(fila).getByText('luis@prueba.com')).toBeInTheDocument()
    expect(within(fila).getByText('DNI 44556677')).toBeInTheDocument()
    expect(within(fila).getByText('Activo')).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Docentes' })).toHaveAttribute('aria-selected', 'true')
    expect(servicio.listar).toHaveBeenCalledWith(expect.objectContaining({ rol: 'DOCENTE', page: 1 }))
  })

  it('cambia a la pestaña de estudiantes y ajusta el botón de alta', async () => {
    render(<UsuariosListPage />)
    await screen.findByText('Ramos, Luis')
    await userEvent.click(screen.getByRole('tab', { name: 'Estudiantes' }))

    expect(await screen.findByText('Pérez, Ana')).toBeInTheDocument()
    expect(screen.queryByText('Ramos, Luis')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Nuevo estudiante' })).toBeInTheDocument()
    expect(servicio.listar).toHaveBeenLastCalledWith(expect.objectContaining({ rol: 'ESTUDIANTE' }))
  })

  it('busca por texto y filtra por estado', async () => {
    render(<UsuariosListPage />)
    await screen.findByText('Ramos, Luis')

    await userEvent.selectOptions(screen.getByLabelText('Filtrar por estado'), 'inactivos')
    expect(servicio.listar).toHaveBeenLastCalledWith(expect.objectContaining({ esta_activo: false }))

    await userEvent.type(screen.getByLabelText('Buscar usuario'), '4455')
    await vi.waitFor(() =>
      expect(servicio.listar).toHaveBeenLastCalledWith(expect.objectContaining({ q: '4455' })),
    )
  })

  it('desactiva un usuario tras confirmar', async () => {
    servicio.cambiarEstado.mockResolvedValue(usuario({ esta_activo: false }))
    render(<UsuariosListPage />)

    await userEvent.click(await screen.findByRole('button', { name: 'Desactivar Luis Ramos' }))
    const dialogo = screen.getByRole('dialog', { name: 'Desactivar usuario' })
    expect(dialogo).toHaveTextContent('no podrá iniciar sesión')
    await userEvent.click(within(dialogo).getByRole('button', { name: 'Sí, desactivar' }))

    expect(servicio.cambiarEstado).toHaveBeenCalledWith('u-1', false)
    expect(await screen.findByText('Luis Ramos desactivado.')).toBeInTheDocument()
  })

  it('a una cuenta activada le envía un enlace de restablecimiento (sin ver la contraseña)', async () => {
    servicio.enviarRecuperacion.mockResolvedValue('Enlace de restablecimiento enviado a luis@prueba.com')
    render(<UsuariosListPage />)

    await userEvent.click(await screen.findByRole('button', { name: 'Enviar enlace de restablecimiento a Luis Ramos' }))
    const dialogo = screen.getByRole('dialog', { name: 'Enviar enlace de restablecimiento' })
    expect(dialogo).toHaveTextContent('Tú no verás la contraseña')
    expect(within(dialogo).queryByLabelText(/contraseña/i)).not.toBeInTheDocument()
    await userEvent.click(within(dialogo).getByRole('button', { name: 'Sí, enviar' }))

    expect(servicio.enviarRecuperacion).toHaveBeenCalledWith('u-1')
    expect(await screen.findByText('Enlace de restablecimiento enviado a luis@prueba.com.')).toBeInTheDocument()
  })

  it('muestra las cuentas pendientes y reenvía su invitación', async () => {
    const manana = new Date(Date.now() + 86_400_000).toISOString()
    servicio.listar.mockResolvedValue(pagina([
      usuario({ estado_cuenta: 'PENDIENTE_ACTIVACION', activado_at: null, invitacion_expira_en: manana }),
      usuario({ id: 'u-2', nombres: 'Eva', email: 'eva@prueba.com', estado_cuenta: 'PENDIENTE_ACTIVACION', activado_at: null }),
      usuario({ id: 'u-3', nombres: 'Iván', email: 'ivan@prueba.com', esta_activo: false }),
    ]))
    servicio.reenviarInvitacion.mockResolvedValue('Invitación reenviada a eva@prueba.com')
    render(<UsuariosListPage />)

    expect(await screen.findByText('Pendiente de activación')).toBeInTheDocument()
    expect(screen.getByText('Invitación vencida')).toBeInTheDocument()
    // Un usuario desactivado no recibe correos
    expect(screen.queryByRole('button', { name: /a Iván Ramos$/ })).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Reenviar invitación a Eva Ramos' }))
    const dialogo = screen.getByRole('dialog', { name: 'Reenviar invitación' })
    expect(dialogo).toHaveTextContent('El enlace enviado antes dejará de funcionar')
    await userEvent.click(within(dialogo).getByRole('button', { name: 'Sí, enviar' }))
    expect(servicio.reenviarInvitacion).toHaveBeenCalledWith('u-2')
    expect(await screen.findByText('Invitación reenviada a eva@prueba.com.')).toBeInTheDocument()
  })

  it('muestra el estado vacío según la pestaña', async () => {
    servicio.listar.mockResolvedValue(pagina([]))
    render(<UsuariosListPage />)
    expect(await screen.findByText('No se encontraron docentes.')).toBeInTheDocument()
  })
})
