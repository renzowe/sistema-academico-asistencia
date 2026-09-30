import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { renderConAuth, usuarioDePrueba } from '../test/renderConAuth'
import type { RolUsuario } from '../types/user.types'
import { NAVEGACION_POR_ROL, RUTA_INICIO_POR_ROL } from '../utils/roles'

/**
 * Fase 15 · Flujo de interfaz con los 4 roles: iniciar sesión → llegar a su
 * panel → ver solo su menú → cualquier ruta de otro rol muestra "Acceso denegado".
 * Los datos de los paneles quedan "cargando": aquí se prueba la navegación.
 */
const { pendiente } = vi.hoisted(() => ({ pendiente: () => vi.fn(() => new Promise<never>(() => {})) }))

vi.mock('../services/reportes.service', () => ({
  reportesService: { resumenEstudiante: pendiente(), kpis: pendiente(), docente: pendiente() },
  miInstitucionService: { resumen: pendiente() },
}))
vi.mock('../services/instituciones.service', () => ({ institucionesService: { estadisticas: pendiente() } }))
vi.mock('../services/auditoria.service', () => ({ auditoriaService: { listar: pendiente() } }))
vi.mock('../services/vinculos.service', () => ({ misCursosService: { docente: pendiente() } }))
vi.mock('../services/justificaciones.service', () => ({ justificacionesService: { bandeja: pendiente() } }))

const ROLES: RolUsuario[] = ['SUPERADMIN', 'ADMIN_INSTITUCION', 'DOCENTE', 'ESTUDIANTE']

const TITULO_PANEL: Record<RolUsuario, string> = {
  SUPERADMIN: 'Panel de la plataforma',
  ADMIN_INSTITUCION: 'Panel institucional',
  DOCENTE: 'Mis clases',
  ESTUDIANTE: 'Mi asistencia',
}

describe.each(ROLES)('Flujo del rol %s', (rol) => {
  it('inicia sesión, llega a su panel y ve solo su menú', async () => {
    const login = vi.fn().mockResolvedValue(usuarioDePrueba(rol))
    renderConAuth('/login', { login })

    await userEvent.type(screen.getByLabelText('Correo electrónico'), 'persona@prueba.com')
    await userEvent.type(screen.getByLabelText('Contraseña'), 'Clave-Segura-123')
    await userEvent.click(screen.getByRole('button', { name: 'Ingresar' }))

    expect(await screen.findByRole('heading', { level: 1, name: TITULO_PANEL[rol] })).toBeInTheDocument()
    expect(login).toHaveBeenCalledWith('persona@prueba.com', 'Clave-Segura-123')

    const menu = screen.getByRole('navigation', { name: 'Navegación principal' })
    const enlaces = within(menu).getAllByRole('link')
    expect(enlaces.map((a) => [a.textContent, a.getAttribute('href')])).toEqual(
      NAVEGACION_POR_ROL[rol].map((item) => [item.etiqueta, item.ruta]),
    )
    expect(NAVEGACION_POR_ROL[rol][0].ruta).toBe(RUTA_INICIO_POR_ROL[rol])
  })

  const ajenas = [
    ...new Set(
      ROLES.filter((otro) => otro !== rol)
        .flatMap((otro) => NAVEGACION_POR_ROL[otro].map((item) => item.ruta))
        .filter((ruta) => !NAVEGACION_POR_ROL[rol].some((propia) => propia.ruta === ruta)),
    ),
  ]

  it.each(ajenas)(`bloquea la ruta ajena %s`, (ruta) => {
    renderConAuth(ruta, { status: 'authenticated', user: usuarioDePrueba(rol) })
    expect(screen.getByRole('heading', { name: 'Acceso denegado' })).toBeInTheDocument()
  })
})
