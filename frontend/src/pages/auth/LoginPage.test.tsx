import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders } from 'axios'
import { describe, expect, it, vi } from 'vitest'
import { renderConAuth, usuarioDePrueba } from '../../test/renderConAuth'

function errorHttp(status: number, detail: string) {
  const config = { headers: new AxiosHeaders() }
  return new AxiosError(detail, 'ERR_BAD_REQUEST', config, null, {
    status,
    statusText: '',
    data: { detail },
    headers: {},
    config,
  })
}

const campoEmail = () => screen.getByLabelText('Correo electrónico')
const campoPassword = () => screen.getByLabelText('Contraseña')
const botonIngresar = () => screen.getByRole('button', { name: 'Ingresar' })

describe('LoginPage', () => {
  it('renderiza el formulario de login', () => {
    renderConAuth('/login')
    expect(campoEmail()).toHaveAttribute('type', 'email')
    expect(campoPassword()).toHaveAttribute('type', 'password')
    expect(botonIngresar()).toBeEnabled()
  })

  it('valida campos vacíos sin llamar al backend', async () => {
    const { login } = renderConAuth('/login')
    await userEvent.click(botonIngresar())
    expect(screen.getByText('Ingresa tu correo electrónico.')).toBeInTheDocument()
    expect(screen.getByText('Ingresa tu contraseña.')).toBeInTheDocument()
    expect(login).not.toHaveBeenCalled()
  })

  it('valida el formato del correo', async () => {
    const { login } = renderConAuth('/login')
    await userEvent.type(campoEmail(), 'no-es-correo')
    await userEvent.type(campoPassword(), 'x')
    await userEvent.click(botonIngresar())
    expect(screen.getByText('Ingresa un correo electrónico válido.')).toBeInTheDocument()
    expect(login).not.toHaveBeenCalled()
  })

  it('muestra un mensaje amigable ante credenciales inválidas (401)', async () => {
    const login = vi.fn().mockRejectedValue(errorHttp(401, 'Credenciales inválidas'))
    renderConAuth('/login', { login })
    await userEvent.type(campoEmail(), 'docente@prueba.com')
    await userEvent.type(campoPassword(), 'incorrecta')
    await userEvent.click(botonIngresar())
    expect(await screen.findByRole('alert')).toHaveTextContent('Correo o contraseña incorrectos.')
  })

  it('muestra el detalle del backend si la cuenta está inactiva (403)', async () => {
    const login = vi
      .fn()
      .mockRejectedValue(errorHttp(403, 'La cuenta o la institución se encuentra inactiva'))
    renderConAuth('/login', { login })
    await userEvent.type(campoEmail(), 'docente@prueba.com')
    await userEvent.type(campoPassword(), 'clave')
    await userEvent.click(botonIngresar())
    expect(await screen.findByRole('alert')).toHaveTextContent('se encuentra inactiva')
  })

  it('con login correcto redirige al dashboard del rol', async () => {
    const login = vi.fn().mockResolvedValue(usuarioDePrueba('DOCENTE'))
    renderConAuth('/login', { login })
    await userEvent.type(campoEmail(), '  Docente@Prueba.com ')
    await userEvent.type(campoPassword(), 'clave')
    await userEvent.click(botonIngresar())
    expect(login).toHaveBeenCalledWith('Docente@Prueba.com', 'clave')
    expect(await screen.findByRole('heading', { name: 'Mis clases' })).toBeInTheDocument()
  })

  it('tras el login vuelve a la ruta protegida solicitada originalmente', async () => {
    const login = vi.fn().mockResolvedValue(usuarioDePrueba('ADMIN_INSTITUCION'))
    renderConAuth('/admin/configuracion', { login })
    await userEvent.type(campoEmail(), 'admin@prueba.com')
    await userEvent.type(campoPassword(), 'clave')
    await userEvent.click(botonIngresar())
    expect(
      await screen.findByRole('heading', { name: 'Configuración institucional' }),
    ).toBeInTheDocument()
  })
})
