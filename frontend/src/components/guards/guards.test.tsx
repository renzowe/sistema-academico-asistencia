import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { renderConAuth, usuarioDePrueba } from '../../test/renderConAuth'

// Estas pruebas solo verifican la navegación: los datos de los paneles quedan "cargando"
const { pendiente } = vi.hoisted(() => ({ pendiente: () => vi.fn(() => new Promise<never>(() => {})) }))

vi.mock('../../services/reportes.service', () => ({
  reportesService: {
    resumenEstudiante: vi.fn().mockResolvedValue({
      estudiante: {}, periodo: null, politica: { umbral_inasistencia: 30, tardanzas_por_falta: 0 }, cursos: [],
    }),
    kpis: pendiente(),
    docente: pendiente(),
  },
  miInstitucionService: { resumen: pendiente() },
}))

vi.mock('../../services/instituciones.service', () => ({ institucionesService: { estadisticas: pendiente() } }))
vi.mock('../../services/auditoria.service', () => ({ auditoriaService: { listar: pendiente() } }))
vi.mock('../../services/vinculos.service', () => ({ misCursosService: { docente: pendiente() } }))
vi.mock('../../services/justificaciones.service', () => ({ justificacionesService: { bandeja: pendiente() } }))

describe('Guardias de navegación', () => {
  it('redirige a /login a un usuario no autenticado', () => {
    renderConAuth('/docente/dashboard', { status: 'unauthenticated' })
    expect(screen.getByRole('form', { name: 'Iniciar sesión' })).toBeInTheDocument()
  })

  it('muestra un loader mientras se restaura la sesión', () => {
    renderConAuth('/docente/dashboard', { status: 'loading' })
    expect(screen.getByText('Verificando sesión…')).toBeInTheDocument()
  })

  it('muestra acceso denegado (403) a un ESTUDIANTE en /admin/configuracion', () => {
    renderConAuth('/admin/configuracion', {
      status: 'authenticated',
      user: usuarioDePrueba('ESTUDIANTE'),
    })
    expect(screen.getByText('Acceso denegado')).toBeInTheDocument()
    expect(screen.getByText('403')).toBeInTheDocument()
  })

  it('permite el acceso al rol autorizado', () => {
    renderConAuth('/docente/dashboard', { status: 'authenticated', user: usuarioDePrueba('DOCENTE') })
    expect(screen.getByRole('heading', { name: 'Mis clases' })).toBeInTheDocument()
    expect(screen.getByText('SICAV1')).toBeInTheDocument() // badge de institución
  })

  it('redirige "/" al inicio del rol', () => {
    renderConAuth('/', { status: 'authenticated', user: usuarioDePrueba('SUPERADMIN') })
    expect(screen.getByRole('heading', { name: 'Panel de la plataforma' })).toBeInTheDocument()
    expect(screen.getByText('Plataforma')).toBeInTheDocument()
  })

  it('redirige al dashboard si un usuario autenticado abre /login', () => {
    renderConAuth('/login', { status: 'authenticated', user: usuarioDePrueba('ESTUDIANTE') })
    expect(screen.getByRole('heading', { name: 'Mi asistencia' })).toBeInTheDocument()
  })

  it('cerrar sesión llama a logout y vuelve a /login', async () => {
    const auth = renderConAuth('/admin/dashboard', {
      status: 'authenticated',
      user: usuarioDePrueba('ADMIN_INSTITUCION'),
    })
    await userEvent.click(screen.getByRole('button', { name: 'Cerrar sesión' }))
    expect(auth.logout).toHaveBeenCalledOnce()
    expect(await screen.findByRole('form', { name: 'Iniciar sesión' })).toBeInTheDocument()
  })
})
