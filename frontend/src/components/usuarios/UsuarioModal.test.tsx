import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders } from 'axios'
import { describe, expect, it, vi } from 'vitest'
import type { Usuario } from '../../types/user.types'
import UsuarioModal from './UsuarioModal'

const docente: Usuario = {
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
}

function renderModal({ usuario = null as Usuario | null, etiqueta = 'docente' } = {}) {
  const servicio = { crear: vi.fn(), actualizar: vi.fn() }
  const onGuardado = vi.fn()
  render(
    <UsuarioModal
      abierto
      etiqueta={etiqueta}
      usuario={usuario}
      servicio={servicio}
      onCerrar={vi.fn()}
      onGuardado={onGuardado}
    />,
  )
  return { servicio, onGuardado }
}

const input = (etiqueta: string) => screen.getByLabelText(etiqueta)

async function completarAlta() {
  await userEvent.type(input('Nombres'), ' Ana ')
  await userEvent.type(input('Apellidos'), 'Pérez')
  await userEvent.type(input('Correo electrónico'), 'ana@prueba.com')
  await userEvent.type(input('N.º de documento (opcional)'), '70809010')
}

describe('UsuarioModal', () => {
  it('usa la etiqueta del tipo de usuario en el título y el botón', () => {
    renderModal({ etiqueta: 'administrador' })
    expect(screen.getByRole('dialog', { name: 'Nuevo administrador' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Crear administrador' })).toBeInTheDocument()
  })

  it('el alta no pide contraseña: avisa que se enviará una invitación', () => {
    renderModal()
    expect(screen.queryByLabelText(/contraseña/i)).not.toBeInTheDocument()
    expect(screen.getByText(/Se enviará una invitación a este correo para que el docente active su cuenta/)).toBeInTheDocument()
  })

  it('valida campos obligatorios y correo', async () => {
    const { servicio } = renderModal()
    await userEvent.type(input('Correo electrónico'), 'no-es-correo')
    await userEvent.click(screen.getByRole('button', { name: 'Crear docente' }))

    expect(screen.getByText('Ingresa los nombres.')).toBeInTheDocument()
    expect(screen.getByText('Ingresa los apellidos.')).toBeInTheDocument()
    expect(screen.getByText('Ingresa un correo válido.')).toBeInTheDocument()
    expect(servicio.crear).not.toHaveBeenCalled()
  })

  it('envía solo los datos personales al servicio (el rol lo fija quien crea)', async () => {
    const { servicio, onGuardado } = renderModal()
    servicio.crear.mockResolvedValue(docente)
    await completarAlta()
    await userEvent.click(screen.getByRole('button', { name: 'Crear docente' }))

    expect(servicio.crear).toHaveBeenCalledWith({
      email: 'ana@prueba.com',
      nombres: 'Ana',
      apellidos: 'Pérez',
      tipo_documento: 'DNI',
      numero_documento: '70809010',
    })
    expect(onGuardado).toHaveBeenCalledWith(docente)
  })

  it('muestra el error de email duplicado del backend', async () => {
    const { servicio } = renderModal()
    const config = { headers: new AxiosHeaders() }
    servicio.crear.mockRejectedValue(
      new AxiosError('409', 'ERR_BAD_REQUEST', config, null, {
        status: 409,
        statusText: '',
        headers: {},
        config,
        data: { detail: "El correo 'ana@prueba.com' ya está registrado en la plataforma" },
      }),
    )
    await completarAlta()
    await userEvent.click(screen.getByRole('button', { name: 'Crear docente' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('ya está registrado en la plataforma')
  })

  it('en edición precarga los datos, no pide contraseña y usa actualizar', async () => {
    const { servicio } = renderModal({ usuario: docente })
    servicio.actualizar.mockResolvedValue(docente)

    expect(screen.getByRole('dialog', { name: 'Editar docente' })).toBeInTheDocument()
    expect(input('Nombres')).toHaveValue('Luis')
    expect(screen.queryByText(/Se enviará una invitación/)).not.toBeInTheDocument()

    await userEvent.clear(input('Correo electrónico'))
    await userEvent.type(input('Correo electrónico'), 'nuevo@prueba.com')
    expect(screen.getByText('Al cambiar el correo se anulan los enlaces ya enviados a la dirección anterior.')).toBeInTheDocument()
    await userEvent.clear(input('Correo electrónico'))
    await userEvent.type(input('Correo electrónico'), 'luis@prueba.com')

    await userEvent.clear(input('N.º de documento (opcional)'))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))

    expect(servicio.actualizar).toHaveBeenCalledWith('u-1', {
      email: 'luis@prueba.com',
      nombres: 'Luis',
      apellidos: 'Ramos',
      tipo_documento: 'DNI',
      numero_documento: null,
    })
  })
})
