import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders } from 'axios'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { institucionesService } from '../../services/instituciones.service'
import type { InstitucionDetalle } from '../../types/institucion.types'
import InstitucionModal from './InstitucionModal'

vi.mock('../../services/instituciones.service', () => ({
  institucionesService: { crear: vi.fn(), actualizar: vi.fn() },
}))

const servicio = vi.mocked(institucionesService)

const existente: InstitucionDetalle = {
  id: 'inst-1',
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
  total_usuarios: 0,
  created_at: '2026-09-28T00:00:00Z',
  updated_at: '2026-09-28T00:00:00Z',
}

function renderModal(institucion: InstitucionDetalle | null = null) {
  const onGuardado = vi.fn()
  const onCerrar = vi.fn()
  render(
    <InstitucionModal abierto institucion={institucion} onCerrar={onCerrar} onGuardado={onGuardado} />,
  )
  return { onGuardado, onCerrar }
}

const input = (etiqueta: string) => screen.getByLabelText(etiqueta)

describe('InstitucionModal (alta)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('renderiza el formulario con la configuración por defecto', () => {
    renderModal()
    expect(screen.getByRole('dialog', { name: 'Nueva institución' })).toBeInTheDocument()
    expect(input('Tolerancia de tardanza (min)')).toHaveValue('10')
    expect(input('Umbral de inasistencia (%)')).toHaveValue('30')
    expect(input('Geolocalización por defecto')).toHaveValue('DESACTIVADO')
    expect(screen.getByRole('button', { name: 'Crear institución' })).toBeEnabled()
  })

  it('genera el slug a partir del nombre (sin tildes)', async () => {
    renderModal()
    await userEvent.type(input('Nombre'), 'Universidad Nacional de Música')
    expect(input('Identificador (slug)')).toHaveValue('universidad-nacional-de-musica')
  })

  it('deja de autogenerar el slug si se edita manualmente', async () => {
    renderModal()
    await userEvent.type(input('Identificador (slug)'), 'uni')
    await userEvent.type(input('Nombre'), 'Universidad')
    expect(input('Identificador (slug)')).toHaveValue('uni')
  })

  it('valida los campos antes de enviar', async () => {
    renderModal()
    await userEvent.clear(input('Umbral de inasistencia (%)'))
    await userEvent.type(input('Umbral de inasistencia (%)'), '150')
    await userEvent.type(input('Identificador (slug)'), 'Con Espacios')
    await userEvent.click(screen.getByRole('button', { name: 'Crear institución' }))

    expect(screen.getByText('Ingresa el nombre (mínimo 2 caracteres).')).toBeInTheDocument()
    expect(screen.getByText('Solo minúsculas, números y guiones (ej. uni-nacional).')).toBeInTheDocument()
    expect(screen.getByText('Entre 1 y 100 %.')).toBeInTheDocument()
    expect(servicio.crear).not.toHaveBeenCalled()
  })

  it('valida los datos del administrador inicial si se marca la opción', async () => {
    renderModal()
    await userEvent.type(input('Nombre'), 'Colegio Andino')
    await userEvent.click(screen.getByLabelText('Crear el primer administrador de la institución'))
    // Sin contraseña: el administrador la define con su invitación
    expect(screen.queryByLabelText(/contraseña/i)).not.toBeInTheDocument()
    expect(screen.getByText('Recibirá una invitación para activar su cuenta y definir su contraseña.')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Crear institución' }))

    expect(screen.getByText('Ingresa un correo válido.')).toBeInTheDocument()
    expect(screen.getByText('Ingresa los nombres.')).toBeInTheDocument()
    expect(servicio.crear).not.toHaveBeenCalled()
  })

  it('envía el payload completo con el administrador inicial', async () => {
    servicio.crear.mockResolvedValue({ ...existente, id: 'nueva', nombre: 'Colegio Andino' })
    const { onGuardado } = renderModal()

    await userEvent.type(input('Nombre'), 'Colegio Andino')
    await userEvent.type(input('URL del logo (opcional)'), 'https://andino.edu/logo.png')
    await userEvent.clear(input('Tolerancia de tardanza (min)'))
    await userEvent.type(input('Tolerancia de tardanza (min)'), '15')
    await userEvent.selectOptions(input('Geolocalización por defecto'), 'OPCIONAL')
    await userEvent.click(screen.getByLabelText('Crear el primer administrador de la institución'))
    await userEvent.type(input('Nombres'), 'Rosa')
    await userEvent.type(input('Apellidos'), 'Quispe')
    await userEvent.type(input('Correo electrónico'), 'rosa@andino.edu')
    await userEvent.click(screen.getByRole('button', { name: 'Crear institución' }))

    expect(servicio.crear).toHaveBeenCalledWith({
      nombre: 'Colegio Andino',
      slug: 'colegio-andino',
      dominio: null,
      logo_url: 'https://andino.edu/logo.png',
      configuracion: {
        tolerancia_tardanza_minutos: 15,
        umbral_inasistencia: 30,
        modo_geo_por_defecto: 'OPCIONAL',
        radio_geo_por_defecto_metros: 50,
        plazo_justificacion_dias: 7,
        docente_resuelve_justificaciones: true,
        tardanzas_por_falta: 0,
      },
      admin_inicial: {
        email: 'rosa@andino.edu',
        nombres: 'Rosa',
        apellidos: 'Quispe',
        tipo_documento: null,
        numero_documento: null,
      },
    })
    expect(onGuardado).toHaveBeenCalledOnce()
  })

  it('muestra el error del backend (slug duplicado)', async () => {
    const config = { headers: new AxiosHeaders() }
    servicio.crear.mockRejectedValue(
      new AxiosError('409', 'ERR_BAD_REQUEST', config, null, {
        status: 409,
        statusText: '',
        headers: {},
        config,
        data: { detail: "El slug 'sicav1' ya está en uso por otra institución" },
      }),
    )
    renderModal()
    await userEvent.type(input('Nombre'), 'SICAV1')
    await userEvent.click(screen.getByRole('button', { name: 'Crear institución' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('ya está en uso')
  })
})

describe('InstitucionModal (edición)', () => {
  it('precarga los datos, oculta el admin inicial y guarda con PUT', async () => {
    servicio.actualizar.mockResolvedValue(existente)
    renderModal(existente)

    expect(screen.getByRole('dialog', { name: 'Editar SICAV1' })).toBeInTheDocument()
    expect(input('Nombre')).toHaveValue('SICAV1')
    expect(screen.queryByText('Administrador inicial')).not.toBeInTheDocument()

    await userEvent.clear(input('Umbral de inasistencia (%)'))
    await userEvent.type(input('Umbral de inasistencia (%)'), '25')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))

    expect(servicio.actualizar).toHaveBeenCalledWith(
      'inst-1',
      expect.objectContaining({
        slug: 'sicav1',
        configuracion: expect.objectContaining({ umbral_inasistencia: 25 }),
      }),
    )
  })
})
