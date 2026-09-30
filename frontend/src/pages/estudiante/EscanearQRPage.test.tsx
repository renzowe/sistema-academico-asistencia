import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders } from 'axios'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { qrService } from '../../services/qr.service'
import { errorGeo, quitarGeolocalizacion, simularGeolocalizacion, tokenConModo } from '../../test/qrMocks'
import type { MarcarQRResultado } from '../../types/qr.types'
import EscanearQRPage from './EscanearQRPage'

// --- Mock de la cámara (html5-qrcode) ----------------------------------------
const camara = vi.hoisted(() => {
  const estado = {
    camaras: [] as { id: string; label: string }[],
    fallarPermiso: false,
    alLeer: null as ((texto: string) => void) | null,
    iniciadaCon: [] as string[],
    detenciones: 0,
  }
  class Html5QrcodeFalso {
    isScanning = false
    static getCameras = async () => {
      if (estado.fallarPermiso) throw new Error('NotAllowedError')
      return estado.camaras
    }
    async start(camaraId: string, _config: unknown, alLeer: (texto: string) => void) {
      estado.iniciadaCon.push(camaraId)
      estado.alLeer = alLeer
      this.isScanning = true
    }
    async stop() {
      estado.detenciones += 1
      this.isScanning = false
    }
  }
  return { estado, Html5QrcodeFalso }
})
vi.mock('html5-qrcode', () => ({ Html5Qrcode: camara.Html5QrcodeFalso }))
vi.mock('../../services/qr.service', () => ({ qrService: { marcar: vi.fn() } }))

const servicio = vi.mocked(qrService)

const resultado = (r: Partial<MarcarQRResultado> = {}): MarcarQRResultado => ({
  sesion_id: 'ses-1', estado: 'PRESENTE', fecha_hora_marcado: '2026-09-28T13:02:00Z', ya_registrado: false,
  curso: { id: 'c-1', codigo: 'CS101', nombre: 'Programación I', carrera_id: 'ca-1' }, seccion_codigo: 'SEC-01',
  distancia_metros: null, es_valido_geo: null, ...r,
})

async function escanear(texto: string) {
  await act(async () => {
    camara.estado.alLeer?.(texto)
  })
}

describe('EscanearQRPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    Object.assign(camara.estado, {
      camaras: [
        { id: 'frontal', label: 'Front Camera' },
        { id: 'trasera', label: 'Back Camera' },
      ],
      fallarPermiso: false,
      alLeer: null,
      iniciadaCon: [],
      detenciones: 0,
    })
  })

  it('activa la cámara trasera por defecto y permite cambiarla', async () => {
    render(<EscanearQRPage />)
    await userEvent.click(screen.getByRole('button', { name: 'Activar cámara' }))
    expect(camara.estado.iniciadaCon).toEqual(['trasera'])
    expect(screen.getByText('Centra el código dentro del recuadro…')).toBeInTheDocument()

    await userEvent.selectOptions(screen.getByLabelText('Cámara'), 'frontal')
    expect(camara.estado.iniciadaCon).toEqual(['trasera', 'frontal'])
  })

  it('al leer un QR vigente registra la asistencia y detiene la cámara', async () => {
    servicio.marcar.mockResolvedValue(resultado())
    render(<EscanearQRPage />)
    await userEvent.click(screen.getByRole('button', { name: 'Activar cámara' }))
    await escanear('token-qr')

    expect(servicio.marcar).toHaveBeenCalledWith('token-qr', null)
    expect(camara.estado.detenciones).toBeGreaterThan(0)
    const estado = await screen.findByRole('status')
    expect(estado).toHaveTextContent('Asistencia registrada')
    expect(estado).toHaveTextContent('Programación I · Sección SEC-01')
    expect(estado).toHaveTextContent('Estado: Presente')
  })

  it('varios cuadros del mismo código envían una sola vez', async () => {
    servicio.marcar.mockResolvedValue(resultado())
    render(<EscanearQRPage />)
    await userEvent.click(screen.getByRole('button', { name: 'Activar cámara' }))
    await act(async () => {
      camara.estado.alLeer?.('token-qr')
      camara.estado.alLeer?.('token-qr')
    })
    expect(servicio.marcar).toHaveBeenCalledOnce()
  })

  it('informa tardanza o asistencia ya registrada', async () => {
    servicio.marcar.mockResolvedValue(resultado({ estado: 'TARDANZA', ya_registrado: true }))
    render(<EscanearQRPage />)
    await userEvent.click(screen.getByRole('button', { name: 'Activar cámara' }))
    await escanear('token-qr')
    const estado = await screen.findByRole('status')
    expect(estado).toHaveTextContent('Tu asistencia ya estaba registrada')
    expect(estado).toHaveTextContent('Estado: Tardanza')
  })

  it('muestra un mensaje claro si el código está vencido y permite reintentar', async () => {
    const config = { headers: new AxiosHeaders() }
    servicio.marcar.mockRejectedValue(
      new AxiosError('400', 'ERR_BAD_REQUEST', config, null, {
        status: 400, statusText: '', headers: {}, config,
        data: { detail: 'Código QR expirado, escanee el código actual' },
      }),
    )
    render(<EscanearQRPage />)
    await userEvent.click(screen.getByRole('button', { name: 'Activar cámara' }))
    await escanear('token-viejo')

    expect(await screen.findByRole('alert')).toHaveTextContent('Código QR expirado, escanee el código actual')
    await userEvent.click(screen.getByRole('button', { name: 'Escanear de nuevo' }))
    expect(camara.estado.iniciadaCon).toEqual(['trasera', 'trasera'])
  })

  it('explica qué hacer si se niega el permiso de cámara', async () => {
    camara.estado.fallarPermiso = true
    render(<EscanearQRPage />)
    await userEvent.click(screen.getByRole('button', { name: 'Activar cámara' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo acceder a la cámara')
    expect(servicio.marcar).not.toHaveBeenCalled()
  })
})

describe('EscanearQRPage con geolocalización', () => {
  const UBICACION = { coords: { latitude: -12.0558, longitude: -77.0844, accuracy: 12 } }

  beforeEach(() => {
    vi.clearAllMocks()
    Object.assign(camara.estado, {
      camaras: [{ id: 'trasera', label: 'Back Camera' }],
      fallarPermiso: false,
      alLeer: null,
      iniciadaCon: [],
      detenciones: 0,
    })
    servicio.marcar.mockResolvedValue(resultado({ distancia_metros: 33, es_valido_geo: true }))
  })

  afterEach(() => quitarGeolocalizacion())

  async function escanearCodigo(modo: string) {
    render(<EscanearQRPage />)
    await userEvent.click(screen.getByRole('button', { name: 'Activar cámara' }))
    await escanear(tokenConModo(modo))
  }

  it('modo desactivado: no pide la ubicación', async () => {
    const geo = simularGeolocalizacion((exito) => exito(UBICACION))
    await escanearCodigo('DESACTIVADO')
    expect(geo).not.toHaveBeenCalled()
    expect(servicio.marcar).toHaveBeenCalledWith(tokenConModo('DESACTIVADO'), null)
  })

  it('modo obligatorio: adjunta la ubicación y confirma que está dentro del aula', async () => {
    simularGeolocalizacion((exito) => exito(UBICACION))
    await escanearCodigo('OBLIGATORIO')
    expect(servicio.marcar).toHaveBeenCalledWith(tokenConModo('OBLIGATORIO'), {
      latitud: -12.0558,
      longitud: -77.0844,
      precision_metros: 12,
    })
    expect(await screen.findByText('Ubicación verificada dentro del aula.')).toBeInTheDocument()
  })

  it('modo obligatorio con permiso denegado: explica cómo resolverlo y no envía nada', async () => {
    simularGeolocalizacion((_exito, fallo) => fallo(errorGeo(1)))
    await escanearCodigo('OBLIGATORIO')
    const alerta = await screen.findByRole('alert')
    expect(alerta).toHaveTextContent('Esta clase exige tu ubicación.')
    expect(alerta).toHaveTextContent('No diste permiso para usar tu ubicación')
    expect(servicio.marcar).not.toHaveBeenCalled()
  })

  it('modo opcional sin ubicación: registra igual y lo indica', async () => {
    simularGeolocalizacion((_exito, fallo) => fallo(errorGeo(2)))
    servicio.marcar.mockResolvedValue(resultado())
    await escanearCodigo('OPCIONAL')
    expect(servicio.marcar).toHaveBeenCalledWith(tokenConModo('OPCIONAL'), null)
    expect(await screen.findByText('Se registró sin ubicación porque no se pudo obtener.')).toBeInTheDocument()
  })

  it('modo opcional fuera de rango: registra y avisa la distancia', async () => {
    simularGeolocalizacion((exito) => exito(UBICACION))
    servicio.marcar.mockResolvedValue(resultado({ distancia_metros: 212.4, es_valido_geo: false }))
    await escanearCodigo('OPCIONAL')
    expect(await screen.findByText(/fuera del rango del aula \(212 m\)/)).toBeInTheDocument()
  })

  it('modo obligatorio fuera del radio: muestra el rechazo del backend', async () => {
    simularGeolocalizacion((exito) => exito(UBICACION))
    const config = { headers: new AxiosHeaders() }
    servicio.marcar.mockRejectedValue(
      new AxiosError('400', 'ERR_BAD_REQUEST', config, null, {
        status: 400,
        statusText: '',
        headers: {},
        config,
        data: { detail: 'Ubicación fuera del rango permitido. Distancia calculada: 212 m, Radio máximo: 50 m' },
      }),
    )
    await escanearCodigo('OBLIGATORIO')
    expect(await screen.findByRole('alert')).toHaveTextContent('Distancia calculada: 212 m, Radio máximo: 50 m')
  })
})
