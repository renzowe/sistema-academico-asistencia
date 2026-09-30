import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { auditoriaService } from '../services/auditoria.service'
import { institucionesService } from '../services/instituciones.service'
import type { EventoAuditoria } from '../types/auditoria.types'
import type { Pagina } from '../types/common.types'
import AuditoriaPage from './admin/AuditoriaPage'
import AuditoriaGlobalPage from './superadmin/AuditoriaGlobalPage'

vi.mock('../services/auditoria.service', () => ({ auditoriaService: { listar: vi.fn() } }))
vi.mock('../services/instituciones.service', () => ({ institucionesService: { listar: vi.fn() } }))

const auditoria = vi.mocked(auditoriaService)
const instituciones = vi.mocked(institucionesService)

function evento(cambios: Partial<EventoAuditoria>): EventoAuditoria {
  return {
    id: crypto.randomUUID(),
    // Sin zona: se interpreta como hora local (el agrupado por día no depende del huso del equipo)
    created_at: '2026-09-28T15:04:05',
    accion: 'USUARIO_CREADO',
    entidad_afectada: 'usuario',
    entidad_id: 'e-1',
    valores_anteriores: null,
    valores_nuevos: null,
    ip_address: '10.0.0.7',
    user_agent: 'Firefox/130',
    usuario: { id: 'u-1', nombre: 'Rosa Quispe', email: 'rosa@prueba.com', rol: 'ADMIN_INSTITUCION' },
    institucion: { id: 'i-1', nombre: 'SICAV1' },
    ...cambios,
  }
}

function pagina(items: EventoAuditoria[]): Pagina<EventoAuditoria> {
  return { items, total: items.length, page: 1, page_size: 20, pages: items.length ? 1 : 0 }
}

const REGULARIZACION = evento({
  accion: 'ASISTENCIA_REGULARIZADA',
  entidad_afectada: 'registro_asistencia',
  valores_anteriores: { estudiante: 'Pérez, Ana', estado: 'AUSENTE', observaciones: null },
  valores_nuevos: { estudiante: 'Pérez, Ana', estado: 'PRESENTE', observaciones: 'Constancia' },
})
const DEL_SUPERADMIN = evento({
  created_at: '2026-09-27T09:00:00',
  accion: 'INSTITUCION_REACTIVADA',
  entidad_afectada: 'institucion',
  usuario: { id: null, nombre: 'Superadministrador de la plataforma', email: null, rol: 'SUPERADMIN' },
  valores_anteriores: { esta_activa: false },
  valores_nuevos: { esta_activa: true },
})

describe('Auditoría del administrador', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    auditoria.listar.mockResolvedValue(pagina([REGULARIZACION, DEL_SUPERADMIN]))
  })

  it('muestra la línea de tiempo agrupada por día con acción, actor e IP', async () => {
    render(<AuditoriaPage />)
    const dias = await screen.findAllByRole('heading', { level: 2 })
    // es-PE escribe "setiembre"
    expect(dias.map((d) => d.textContent)).toEqual(['Lunes, 28 de setiembre de 2026', 'Domingo, 27 de setiembre de 2026'])
    expect(screen.getByText('Asistencia modificada tras el cierre', { selector: '.badge' })).toBeInTheDocument()
    expect(screen.getByText(/Rosa Quispe/)).toHaveTextContent('Rosa Quispe · Administrador · rosa@prueba.com')
    expect(screen.getByText(/Superadministrador de la plataforma/)).toBeInTheDocument()
    expect(screen.getAllByText(/IP 10\.0\.0\.7/)).toHaveLength(2)
    expect(auditoria.listar).toHaveBeenCalledWith({}, 1)
  })

  it('el detalle compara antes y después y marca con texto lo que cambió', async () => {
    render(<AuditoriaPage />)
    const [boton] = await screen.findAllByRole('button', { name: 'Ver detalle' })
    await userEvent.click(boton)
    expect(boton).toHaveAttribute('aria-expanded', 'true')

    const tabla = screen.getByRole('table', { name: 'Antes y después' })
    const fila = (campo: string) => within(tabla).getByRole('rowheader', { name: new RegExp(campo) }).closest('tr')!
    expect(fila('Estado')).toHaveTextContent('EstadoCambióAntes: AUSENTEDespués: PRESENTE')
    expect(fila('Estudiante')).not.toHaveTextContent('Cambió') // contexto, sin cambios
    expect(fila('Observaciones')).toHaveTextContent('—')
    expect(screen.getByText('Firefox/130')).toBeInTheDocument()
  })

  it('filtra por acción y fechas, y valida el rango', async () => {
    render(<AuditoriaPage />)
    await screen.findAllByRole('listitem')
    // El admin no ve acciones de plataforma ni el filtro de institución
    const selectAccion = screen.getByLabelText('Acción')
    expect(within(selectAccion).queryByText('Acceso del superadministrador')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Institución')).not.toBeInTheDocument()

    await userEvent.type(screen.getByLabelText('Desde'), '2026-09-30')
    await userEvent.type(screen.getByLabelText('Hasta'), '2026-09-01')
    await userEvent.click(screen.getByRole('button', { name: 'Aplicar filtros' }))
    expect(screen.getByRole('alert')).toHaveTextContent('La fecha inicial debe ser anterior o igual a la final.')
    expect(auditoria.listar).toHaveBeenCalledTimes(1)

    await userEvent.clear(screen.getByLabelText('Desde'))
    await userEvent.type(screen.getByLabelText('Desde'), '2026-09-01')
    await userEvent.clear(screen.getByLabelText('Hasta'))
    await userEvent.type(screen.getByLabelText('Hasta'), '2026-09-30')
    await userEvent.selectOptions(selectAccion, 'ASISTENCIA_REGULARIZADA')
    await userEvent.type(screen.getByLabelText('Realizado por'), ' rosa ')
    await userEvent.click(screen.getByRole('button', { name: 'Aplicar filtros' }))
    expect(auditoria.listar).toHaveBeenLastCalledWith(
      { desde: '2026-09-01', hasta: '2026-09-30', accion: 'ASISTENCIA_REGULARIZADA', q: 'rosa' },
      1,
    )

    auditoria.listar.mockResolvedValue(pagina([]))
    await userEvent.click(screen.getByRole('button', { name: 'Limpiar' }))
    expect(auditoria.listar).toHaveBeenLastCalledWith({}, 1)
    expect(await screen.findByText('Aún no hay eventos registrados.')).toBeInTheDocument()
  })
})

describe('Auditoría global (superadmin)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    auditoria.listar.mockResolvedValue(pagina([
      evento({ accion: 'LOGIN_BLOQUEADO', entidad_afectada: 'login', usuario: null, institucion: null,
        valores_nuevos: { email: 'x@y.com', limite_por: ['cuenta'] } }),
    ]))
    instituciones.listar.mockResolvedValue({
      items: [{ id: 'i-9', nombre: 'Universidad Andina' }] as never, total: 1, page: 1, page_size: 100, pages: 1,
    })
  })

  it('muestra eventos de plataforma y filtra por institución o solo plataforma', async () => {
    render(<AuditoriaGlobalPage />)
    expect(await screen.findByText('Login bloqueado por intentos fallidos')).toBeInTheDocument()
    expect(screen.getByText('Plataforma')).toBeInTheDocument()
    expect(screen.getByText('Sin usuario autenticado')).toBeInTheDocument()

    const alcance = screen.getByLabelText('Institución')
    await screen.findByRole('option', { name: 'Universidad Andina' })
    await userEvent.selectOptions(alcance, 'i-9')
    await userEvent.click(screen.getByRole('button', { name: 'Aplicar filtros' }))
    expect(auditoria.listar).toHaveBeenLastCalledWith({ institucion_id: 'i-9' }, 1)

    await userEvent.selectOptions(alcance, 'Solo eventos de plataforma')
    await userEvent.click(screen.getByRole('button', { name: 'Aplicar filtros' }))
    expect(auditoria.listar).toHaveBeenLastCalledWith({ solo_plataforma: true }, 1)
  })
})
