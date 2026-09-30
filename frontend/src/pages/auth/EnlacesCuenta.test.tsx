import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders } from 'axios'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { authService } from '../../services/auth.service'
import { renderConAuth } from '../../test/renderConAuth'
import type { EnlaceInfo } from '../../types/auth.types'
import ActivarCuentaPage from './ActivarCuentaPage'
import OlvidePasswordPage from './OlvidePasswordPage'
import RestablecerPasswordPage from './RestablecerPasswordPage'

vi.mock('../../services/auth.service', () => ({
  authService: {
    verificarToken: vi.fn(),
    activarCuenta: vi.fn(),
    olvidePassword: vi.fn(),
    restablecerPassword: vi.fn(),
  },
}))

const auth = vi.mocked(authService)
const TOKEN = 'tok_ABC-123_xyz'

function errorHttp(status: number, detail: string) {
  const config = { headers: new AxiosHeaders() }
  return new AxiosError(detail, 'ERR_BAD_REQUEST', config, null, { status, statusText: '', data: { detail }, headers: {}, config })
}

function info(parcial: Partial<EnlaceInfo> = {}): EnlaceInfo {
  return {
    tipo: 'INVITACION', nombres: 'Lucía', email: 'l***@prueba.com', institucion: 'Instituto Prueba',
    expira_en: '2026-10-02T15:00:00Z', ...parcial,
  }
}

/** Muestra la URL actual para comprobar que el token se quitó de la barra de direcciones. */
function Ubicacion() {
  const { pathname, hash } = useLocation()
  return <p data-testid="ubicacion">{pathname + hash}</p>
}

function renderEnRuta(ruta: string, elemento: React.ReactNode, path: string) {
  render(
    <MemoryRouter initialEntries={[ruta]}>
      <Ubicacion />
      <Routes>
        <Route path={path} element={elemento} />
        <Route path="/login" element={<p>Pantalla de login</p>} />
      </Routes>
    </MemoryRouter>,
  )
}

const escribir = async (password: string, confirmacion = password) => {
  await userEvent.type(screen.getByLabelText('Nueva contraseña'), password)
  await userEvent.type(screen.getByLabelText('Confirmar contraseña'), confirmacion)
}

beforeEach(() => vi.clearAllMocks())

describe('Activar cuenta', () => {
  it('verifica el enlace, quita el token de la URL y muestra a quién pertenece', async () => {
    auth.verificarToken.mockResolvedValue(info())
    renderEnRuta(`/activar-cuenta#token=${TOKEN}`, <ActivarCuentaPage />, '/activar-cuenta')

    expect(await screen.findByText(/Hola,/)).toHaveTextContent('Hola, Lucía. Define la contraseña para l***@prueba.com en Instituto Prueba.')
    expect(auth.verificarToken).toHaveBeenCalledWith(TOKEN)
    expect(screen.getByTestId('ubicacion')).toHaveTextContent(/^\/activar-cuenta$/) // sin #token
  })

  it('valida longitud y confirmación antes de enviar', async () => {
    auth.verificarToken.mockResolvedValue(info())
    renderEnRuta(`/activar-cuenta#token=${TOKEN}`, <ActivarCuentaPage />, '/activar-cuenta')
    await screen.findByText(/Hola,/)

    await escribir('corta')
    await userEvent.click(screen.getByRole('button', { name: 'Activar mi cuenta' }))
    expect(screen.getByText('Mínimo 8 caracteres.')).toBeInTheDocument()

    await userEvent.clear(screen.getByLabelText('Nueva contraseña'))
    await userEvent.clear(screen.getByLabelText('Confirmar contraseña'))
    await escribir('Clave-Larga-2026', 'Otra-Clave-2026')
    await userEvent.click(screen.getByRole('button', { name: 'Activar mi cuenta' }))
    expect(screen.getByText('Las contraseñas no coinciden.')).toBeInTheDocument()
    expect(auth.activarCuenta).not.toHaveBeenCalled()
  })

  it('activa y vuelve al login con el aviso', async () => {
    auth.verificarToken.mockResolvedValue(info())
    auth.activarCuenta.mockResolvedValue('Tu cuenta está activa. Ya puedes iniciar sesión.')
    renderConAuth(`/activar-cuenta#token=${TOKEN}`)
    await screen.findByText(/Hola,/)

    await escribir('Clave-Larga-2026')
    await userEvent.click(screen.getByRole('button', { name: 'Activar mi cuenta' }))
    expect(auth.activarCuenta).toHaveBeenCalledWith(TOKEN, 'Clave-Larga-2026')
    expect(await screen.findByRole('form', { name: 'Iniciar sesión' })).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('Tu cuenta está activa. Ya puedes iniciar sesión.')
  })

  it('enlace vencido o usado: mensaje claro y qué hacer', async () => {
    auth.verificarToken.mockRejectedValue(errorHttp(400, 'El enlace no es válido, ya fue utilizado o venció.'))
    renderEnRuta(`/activar-cuenta#token=${TOKEN}`, <ActivarCuentaPage />, '/activar-cuenta')
    expect(await screen.findByRole('alert')).toHaveTextContent('Este enlace no es válido, ya fue utilizado o venció.')
    expect(screen.getByText(/Pide al administrador de tu institución que te reenvíe la invitación/)).toBeInTheDocument()
    expect(screen.queryByLabelText('Nueva contraseña')).not.toBeInTheDocument()
  })

  it('sin token en la URL no llama al servidor', () => {
    renderEnRuta('/activar-cuenta', <ActivarCuentaPage />, '/activar-cuenta')
    expect(screen.getByRole('alert')).toHaveTextContent('Este enlace no es válido')
    expect(auth.verificarToken).not.toHaveBeenCalled()
  })

  it('un enlace de recuperación no sirve para activar', async () => {
    auth.verificarToken.mockResolvedValue(info({ tipo: 'RECUPERACION' }))
    renderEnRuta(`/activar-cuenta#token=${TOKEN}`, <ActivarCuentaPage />, '/activar-cuenta')
    expect(await screen.findByRole('alert')).toHaveTextContent('Este enlace no es válido')
  })

  it('si el enlace vence mientras completa el formulario, lo indica', async () => {
    auth.verificarToken.mockResolvedValue(info())
    auth.activarCuenta.mockRejectedValue(errorHttp(400, 'El enlace no es válido'))
    renderEnRuta(`/activar-cuenta#token=${TOKEN}`, <ActivarCuentaPage />, '/activar-cuenta')
    await screen.findByText(/Hola,/)
    await escribir('Clave-Larga-2026')
    await userEvent.click(screen.getByRole('button', { name: 'Activar mi cuenta' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Este enlace no es válido, ya fue utilizado o venció.')
  })

  it('demasiados intentos: muestra el mensaje del servidor', async () => {
    auth.verificarToken.mockRejectedValue(errorHttp(429, 'Demasiados intentos. Intente nuevamente en 15 minuto(s).'))
    renderEnRuta(`/activar-cuenta#token=${TOKEN}`, <ActivarCuentaPage />, '/activar-cuenta')
    expect(await screen.findByRole('alert')).toHaveTextContent('Demasiados intentos')
  })
})

describe('Restablecer contraseña', () => {
  it('define la nueva contraseña con el enlace', async () => {
    auth.verificarToken.mockResolvedValue(info({ tipo: 'RECUPERACION', institucion: null }))
    auth.restablecerPassword.mockResolvedValue('Tu contraseña se actualizó. Ya puedes iniciar sesión.')
    renderEnRuta(`/restablecer-password#token=${TOKEN}`, <RestablecerPasswordPage />, '/restablecer-password')
    expect(await screen.findByText(/Hola,/)).toHaveTextContent('Define la contraseña para l***@prueba.com.')
    await escribir('Clave-Larga-2026')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar nueva contraseña' }))
    expect(auth.restablecerPassword).toHaveBeenCalledWith(TOKEN, 'Clave-Larga-2026')
    expect(await screen.findByText('Pantalla de login')).toBeInTheDocument()
  })

  it('con un enlace inválido ofrece pedir uno nuevo', async () => {
    auth.verificarToken.mockRejectedValue(errorHttp(400, 'x'))
    renderEnRuta(`/restablecer-password#token=${TOKEN}`, <RestablecerPasswordPage />, '/restablecer-password')
    expect(await screen.findByRole('link', { name: 'Solicita uno nuevo' })).toHaveAttribute('href', '/olvide-password')
  })
})

describe('Olvidé mi contraseña', () => {
  it('valida el correo y muestra la respuesta genérica del servidor', async () => {
    auth.olvidePassword.mockResolvedValue('Si el correo corresponde a una cuenta activa, recibirás un enlace…')
    renderEnRuta('/olvide-password', <OlvidePasswordPage />, '/olvide-password')

    await userEvent.click(screen.getByRole('button', { name: 'Enviar enlace' }))
    expect(screen.getByText('Ingresa un correo electrónico válido.')).toBeInTheDocument()
    expect(auth.olvidePassword).not.toHaveBeenCalled()

    await userEvent.type(screen.getByLabelText('Correo electrónico'), ' ana@prueba.com ')
    await userEvent.click(screen.getByRole('button', { name: 'Enviar enlace' }))
    expect(auth.olvidePassword).toHaveBeenCalledWith('ana@prueba.com')
    expect(await screen.findByRole('status')).toHaveTextContent('Si el correo corresponde a una cuenta activa')
    expect(screen.queryByRole('button', { name: 'Enviar enlace' })).not.toBeInTheDocument()
  })

  it('muestra el límite de solicitudes', async () => {
    auth.olvidePassword.mockRejectedValue(errorHttp(429, 'Demasiados intentos. Intente nuevamente en 12 minuto(s).'))
    renderEnRuta('/olvide-password', <OlvidePasswordPage />, '/olvide-password')
    await userEvent.type(screen.getByLabelText('Correo electrónico'), 'ana@prueba.com')
    await userEvent.click(screen.getByRole('button', { name: 'Enviar enlace' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Demasiados intentos')
  })

  it('el login enlaza a la recuperación', () => {
    renderConAuth('/login')
    expect(screen.getByRole('link', { name: '¿Olvidaste tu contraseña?' })).toHaveAttribute('href', '/olvide-password')
  })
})
