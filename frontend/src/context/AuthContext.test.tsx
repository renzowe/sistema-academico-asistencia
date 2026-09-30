import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from '../App'
import { authService } from '../services/auth.service'
import { notifySessionExpired } from '../services/tokenStore'
import { usuarioDePrueba } from '../test/renderConAuth'
import type { RolUsuario } from '../types/user.types'
import { AuthProvider } from './AuthContext'

// AuthProvider real; solo se simula la capa HTTP
vi.mock('../services/auth.service', () => ({
  authService: { refresh: vi.fn(), login: vi.fn(), me: vi.fn(), logout: vi.fn() },
}))

vi.mock('../services/instituciones.service', () => ({
  institucionesService: {
    estadisticas: vi.fn().mockResolvedValue({ total: 1, activas: 1, suspendidas: 0, total_usuarios: 0 }),
  },
}))

const servicio = vi.mocked(authService)

function renderApp(ruta: string) {
  render(
    <MemoryRouter initialEntries={[ruta]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>,
  )
}

async function iniciarSesionComo(rol: RolUsuario) {
  servicio.me.mockResolvedValueOnce(usuarioDePrueba(rol))
  await userEvent.type(await screen.findByLabelText('Correo electrónico'), 'persona@prueba.com')
  await userEvent.type(screen.getByLabelText('Contraseña'), 'clave')
  await userEvent.click(screen.getByRole('button', { name: 'Ingresar' }))
}

async function cerrarSesion() {
  await userEvent.click(await screen.findByRole('button', { name: 'Cerrar sesión' }))
  await screen.findByRole('form', { name: 'Iniciar sesión' })
}

describe('Redirección tras login (AuthProvider real)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    servicio.refresh.mockRejectedValue(new Error('sin sesión')) // no hay cookie al iniciar
    servicio.login.mockResolvedValue(undefined)
    servicio.logout.mockResolvedValue(undefined)
  })

  it('sin sesión, conserva la ruta protegida solicitada', async () => {
    renderApp('/admin/configuracion')
    await iniciarSesionComo('ADMIN_INSTITUCION')
    expect(await screen.findByRole('heading', { name: 'Configuración institucional' })).toBeInTheDocument()
  })

  it('tras un logout explícito, otro rol entra a su propio dashboard (sin 403)', async () => {
    renderApp('/admin/configuracion')
    await iniciarSesionComo('ADMIN_INSTITUCION')
    await screen.findByRole('heading', { name: 'Configuración institucional' })

    await cerrarSesion()
    await iniciarSesionComo('ESTUDIANTE')

    expect(await screen.findByRole('heading', { name: 'Mi asistencia' })).toBeInTheDocument()
    expect(screen.queryByText('Acceso denegado')).not.toBeInTheDocument()
  })

  it('tras un logout explícito, el mismo rol va a su dashboard y no a la ruta anterior', async () => {
    renderApp('/admin/configuracion')
    await iniciarSesionComo('ADMIN_INSTITUCION')
    await screen.findByRole('heading', { name: 'Configuración institucional' })

    await cerrarSesion()
    await iniciarSesionComo('ADMIN_INSTITUCION')

    expect(await screen.findByRole('heading', { name: 'Panel institucional' })).toBeInTheDocument()
  })

  it.each([
    ['SUPERADMIN', 'Panel de la plataforma'],
    ['DOCENTE', 'Mis clases'],
  ] as const)('tras logout, %s entra a su dashboard', async (rol, titulo) => {
    renderApp('/estudiante/dashboard')
    await iniciarSesionComo('ESTUDIANTE')
    await screen.findByRole('heading', { name: 'Mi asistencia' })

    await cerrarSesion()
    await iniciarSesionComo(rol)

    expect(await screen.findByRole('heading', { name: titulo })).toBeInTheDocument()
  })

  it('tras volver a iniciar sesión, una expiración de sesión (no explícita) conserva la ruta', async () => {
    renderApp('/admin/dashboard')
    await iniciarSesionComo('ADMIN_INSTITUCION')
    await cerrarSesion()
    await iniciarSesionComo('ADMIN_INSTITUCION') // el login reinicia el indicador de logout
    await userEvent.click(await screen.findByRole('link', { name: 'Configuración' }))
    await screen.findByRole('heading', { name: 'Configuración institucional' })

    // El interceptor no pudo renovar el token: la sesión termina sin logout explícito
    act(() => notifySessionExpired())
    await iniciarSesionComo('ADMIN_INSTITUCION')

    expect(await screen.findByRole('heading', { name: 'Configuración institucional' })).toBeInTheDocument()
  })
})
