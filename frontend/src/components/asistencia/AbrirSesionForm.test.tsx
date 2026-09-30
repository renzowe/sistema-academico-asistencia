import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { quitarGeolocalizacion, simularGeolocalizacion } from '../../test/qrMocks'
import AbrirSesionForm from './AbrirSesionForm'

function renderForm() {
  const onAbrir = vi.fn()
  render(<AbrirSesionForm procesando={false} onAbrir={onAbrir} />)
  return onAbrir
}

const abrir = () => userEvent.click(screen.getByRole('button', { name: 'Abrir sesión de clase' }))

describe('AbrirSesionForm', () => {
  afterEach(() => quitarGeolocalizacion())

  it('por defecto no envía opciones (aplica la política de la institución)', async () => {
    const onAbrir = renderForm()
    expect(screen.queryByLabelText('Latitud')).not.toBeInTheDocument()
    await abrir()
    expect(onAbrir).toHaveBeenCalledWith({})
  })

  it('geolocalización obligatoria con punto y radio', async () => {
    const onAbrir = renderForm()
    await userEvent.selectOptions(screen.getByLabelText('Geolocalización'), 'OBLIGATORIO')
    expect(screen.getByText('Solo se registra si el estudiante está dentro del radio.')).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Latitud'), '-12.0561')
    await userEvent.type(screen.getByLabelText('Longitud'), '-77.0844')
    await userEvent.type(screen.getByLabelText('Radio permitido (m)'), '40')
    await abrir()
    expect(onAbrir).toHaveBeenCalledWith({
      modo_geo: 'OBLIGATORIO', latitud_aula: -12.0561, longitud_aula: -77.0844, radio_permitido_metros: 40,
    })
  })

  it('sin coordenadas usa las del horario (solo envía el modo)', async () => {
    const onAbrir = renderForm()
    await userEvent.selectOptions(screen.getByLabelText('Geolocalización'), 'OPCIONAL')
    await abrir()
    expect(onAbrir).toHaveBeenCalledWith({ modo_geo: 'OPCIONAL' })
  })

  it('"Usar mi ubicación actual" completa el punto del aula', async () => {
    simularGeolocalizacion((exito) =>
      exito({ coords: { latitude: -12.05612345, longitude: -77.08441234, accuracy: 9 } }),
    )
    renderForm()
    await userEvent.selectOptions(screen.getByLabelText('Geolocalización'), 'OBLIGATORIO')
    await userEvent.click(screen.getByRole('button', { name: 'Usar mi ubicación actual' }))
    expect(screen.getByLabelText('Latitud')).toHaveValue('-12.056123')
    expect(screen.getByLabelText('Longitud')).toHaveValue('-77.084412')
    expect(screen.getByText('Precisión aproximada del dispositivo: ±9 m')).toBeInTheDocument()
  })

  it('muestra el motivo si no se puede obtener la ubicación del docente', async () => {
    simularGeolocalizacion((_exito, fallo) =>
      fallo({ code: 1, PERMISSION_DENIED: 1, POSITION_UNAVAILABLE: 2, TIMEOUT: 3 }),
    )
    renderForm()
    await userEvent.selectOptions(screen.getByLabelText('Geolocalización'), 'OPCIONAL')
    await userEvent.click(screen.getByRole('button', { name: 'Usar mi ubicación actual' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('No diste permiso para usar tu ubicación')
  })

  it('valida coordenadas incompletas y radio', async () => {
    const onAbrir = renderForm()
    await userEvent.selectOptions(screen.getByLabelText('Geolocalización'), 'OBLIGATORIO')
    await userEvent.type(screen.getByLabelText('Latitud'), '-12.05')
    await userEvent.type(screen.getByLabelText('Radio permitido (m)'), '0')
    await abrir()
    expect(screen.getByText('Indica latitud y longitud juntas, o ninguna.')).toBeInTheDocument()
    expect(screen.getByText('Entero entre 1 y 5000.')).toBeInTheDocument()
    expect(onAbrir).not.toHaveBeenCalled()
  })
})
