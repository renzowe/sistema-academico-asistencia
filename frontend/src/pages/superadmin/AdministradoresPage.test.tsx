import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from '../../services/api'
import { institucionesService } from '../../services/instituciones.service'
import type { Usuario } from '../../types/user.types'
import AdministradoresPage from './AdministradoresPage'

vi.mock('../../services/instituciones.service', () => ({
  institucionesService: { obtener: vi.fn() },
}))

// Se simula la capa HTTP para verificar las rutas que usa administradoresService
vi.mock('../../services/api', async (original) => ({
  ...(await original<typeof import('../../services/api')>()),
  default: { get: vi.fn(), post: vi.fn(), patch: vi.fn() },
}))

const http = vi.mocked(api)
const BASE = '/api/v1/instituciones/i-1/administradores'

const admin: Usuario = {
  id: 'a-1',
  institucion_id: 'i-1',
  email: 'rosa@sicav1.edu',
  nombres: 'Rosa',
  apellidos: 'Quispe',
  tipo_documento: null,
  numero_documento: null,
  rol: 'ADMIN_INSTITUCION',
  esta_activo: true,
  estado_cuenta: 'ACTIVADA',
  activado_at: '2026-09-28T00:00:00Z',
  invitacion_expira_en: null,
  created_at: '2026-09-28T00:00:00Z',
  updated_at: '2026-09-28T00:00:00Z',
}

function renderPagina() {
  render(
    <MemoryRouter initialEntries={['/superadmin/instituciones/i-1/administradores']}>
      <Routes>
        <Route path="/superadmin/instituciones/:institucionId/administradores" element={<AdministradoresPage />} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('AdministradoresPage (SUPERADMIN)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(institucionesService.obtener).mockResolvedValue({
      id: 'i-1',
      nombre: 'SICAV1',
      slug: 'sicav1',
      dominio: null,
      logo_url: null,
      esta_activa: true,
      configuracion: {
        tolerancia_tardanza_minutos: 10,
        umbral_inasistencia: 30,
        modo_geo_por_defecto: 'DESACTIVADO',
        radio_geo_por_defecto_metros: 50,
        plazo_justificacion_dias: 7,
        docente_resuelve_justificaciones: true,
        tardanzas_por_falta: 0,
      },
      total_usuarios: 1,
      created_at: '2026-09-28T00:00:00Z',
      updated_at: '2026-09-28T00:00:00Z',
    })
    http.get.mockResolvedValue({ data: { items: [admin], total: 1, page: 1, page_size: 10, pages: 1 } })
  })

  it('lista los administradores de la institución de la URL', async () => {
    renderPagina()
    expect(await screen.findByRole('heading', { name: 'Administradores de SICAV1' })).toBeInTheDocument()
    expect(await screen.findByText('Quispe, Rosa')).toBeInTheDocument()
    expect(http.get).toHaveBeenCalledWith(BASE, { params: expect.objectContaining({ page: 1 }) })
  })

  it('no ofrece edición de datos (solo enlace por correo y estado)', async () => {
    renderPagina()
    const fila = (await screen.findByText('Quispe, Rosa')).closest('tr')!
    expect(within(fila).queryByRole('button', { name: /Editar/ })).not.toBeInTheDocument()
    expect(within(fila).getByRole('button', { name: 'Enviar enlace de restablecimiento a Rosa Quispe' })).toBeInTheDocument()
    expect(within(fila).getByRole('button', { name: 'Desactivar Rosa Quispe' })).toBeInTheDocument()
  })

  it('crea un administrador sin enviar rol (lo fija el backend)', async () => {
    http.post.mockResolvedValue({
      data: { ...admin, id: 'a-2', nombres: 'Luis', apellidos: 'Ramos', email: 'luis@sicav1.edu', estado_cuenta: 'PENDIENTE_ACTIVACION' },
    })
    renderPagina()
    await screen.findByText('Quispe, Rosa')

    await userEvent.click(screen.getByRole('button', { name: 'Nuevo administrador' }))
    const dialogo = screen.getByRole('dialog', { name: 'Nuevo administrador' })
    await userEvent.type(within(dialogo).getByLabelText('Nombres'), 'Luis')
    await userEvent.type(within(dialogo).getByLabelText('Apellidos'), 'Ramos')
    await userEvent.type(within(dialogo).getByLabelText('Correo electrónico'), 'luis@sicav1.edu')
    await userEvent.click(within(dialogo).getByRole('button', { name: 'Crear administrador' }))

    expect(http.post).toHaveBeenCalledWith(BASE, {
      email: 'luis@sicav1.edu',
      nombres: 'Luis',
      apellidos: 'Ramos',
      tipo_documento: 'DNI',
      numero_documento: null,
    })
    expect(
      await screen.findByText('Usuario Luis Ramos creado. Se envió una invitación a luis@sicav1.edu para que active su cuenta.'),
    ).toBeInTheDocument()
  })

  it('envía el enlace y desactiva usando las rutas de la institución', async () => {
    http.post.mockResolvedValue({ data: { detail: 'Enlace de restablecimiento enviado a rosa@sicav1.edu' } })
    http.patch.mockResolvedValue({ data: { ...admin, esta_activo: false } })
    renderPagina()

    await userEvent.click(await screen.findByRole('button', { name: 'Enviar enlace de restablecimiento a Rosa Quispe' }))
    await userEvent.click(screen.getByRole('button', { name: 'Sí, enviar' }))
    expect(http.post).toHaveBeenCalledWith(`${BASE}/a-1/recuperacion`)
    expect(await screen.findByText('Enlace de restablecimiento enviado a rosa@sicav1.edu.')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Desactivar Rosa Quispe' }))
    await userEvent.click(screen.getByRole('button', { name: 'Sí, desactivar' }))
    expect(http.patch).toHaveBeenCalledWith(`${BASE}/a-1/status`, { esta_activo: false })
  })

  it('reenvía la invitación de un administrador pendiente', async () => {
    http.get.mockResolvedValue({
      data: { items: [{ ...admin, estado_cuenta: 'PENDIENTE_ACTIVACION', activado_at: null }], total: 1, page: 1, page_size: 10, pages: 1 },
    })
    http.post.mockResolvedValue({ data: { detail: 'Invitación reenviada a rosa@sicav1.edu' } })
    renderPagina()

    await userEvent.click(await screen.findByRole('button', { name: 'Reenviar invitación a Rosa Quispe' }))
    await userEvent.click(screen.getByRole('button', { name: 'Sí, enviar' }))
    expect(http.post).toHaveBeenCalledWith(`${BASE}/a-1/invitacion`)
  })
})
