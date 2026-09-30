import { act, render, screen } from '@testing-library/react'
import { AxiosError, AxiosHeaders } from 'axios'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { qrService } from '../../services/qr.service'
import QRDisplayModal from './QRDisplayModal'

vi.mock('../../services/qr.service', () => ({ qrService: { token: vi.fn() } }))

const servicio = vi.mocked(qrService)
const token = (n: number) => ({ token: `token-${n}`, expira_en: '2026-09-28T13:00:15Z', vigencia_segundos: 15 })

function error(status: number, detail: string) {
  const config = { headers: new AxiosHeaders() }
  return new AxiosError(String(status), 'ERR_BAD_REQUEST', config, null, {
    status, statusText: '', headers: {}, config, data: { detail },
  })
}

describe('QRDisplayModal', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    vi.clearAllMocks()
    servicio.token.mockResolvedValueOnce(token(1)).mockResolvedValueOnce(token(2)).mockResolvedValue(token(3))
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('muestra el QR y lo rota un segundo antes de que venza', async () => {
    const onRotacion = vi.fn()
    render(<QRDisplayModal sesionId="ses-1" titulo="Programación I" onCerrar={vi.fn()} onRotacion={onRotacion} />)
    await act(async () => {})

    expect(screen.getByRole('dialog', { name: 'Código QR de asistencia' })).toBeInTheDocument()
    expect(screen.getByTitle('Código QR de asistencia')).toBeInTheDocument()
    expect(screen.getByText('El código cambia cada 15 segundos')).toBeInTheDocument()
    expect(servicio.token).toHaveBeenCalledTimes(1)
    expect(onRotacion).toHaveBeenCalledTimes(1)

    await act(async () => {
      await vi.advanceTimersByTimeAsync(13_900)
    })
    expect(servicio.token).toHaveBeenCalledTimes(1)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(200) // 14 s = 15 s de vigencia − 1 s de anticipo
    })
    expect(servicio.token).toHaveBeenCalledTimes(2)
    expect(servicio.token).toHaveBeenLastCalledWith('ses-1')
    expect(onRotacion).toHaveBeenCalledTimes(2)
  })

  it('con la sesión cerrada muestra el error y deja de reintentar', async () => {
    servicio.token.mockReset().mockRejectedValue(error(409, 'La sesión no está abierta'))
    render(<QRDisplayModal sesionId="ses-1" titulo="X" onCerrar={vi.fn()} />)
    await act(async () => {})
    expect(screen.getByRole('alert')).toHaveTextContent('La sesión no está abierta')
    await act(async () => {
      await vi.advanceTimersByTimeAsync(10_000)
    })
    expect(servicio.token).toHaveBeenCalledTimes(1)
  })

  it('ante un error transitorio reintenta', async () => {
    servicio.token.mockReset().mockRejectedValueOnce(error(500, 'Error')).mockResolvedValue(token(1))
    render(<QRDisplayModal sesionId="ses-1" titulo="X" onCerrar={vi.fn()} />)
    await act(async () => {})
    await act(async () => {
      await vi.advanceTimersByTimeAsync(3_000)
    })
    expect(servicio.token).toHaveBeenCalledTimes(2)
    expect(screen.getByTitle('Código QR de asistencia')).toBeInTheDocument()
  })

  it('se cierra con Escape y detiene la rotación al desmontar', async () => {
    const onCerrar = vi.fn()
    const { unmount } = render(<QRDisplayModal sesionId="ses-1" titulo="X" onCerrar={onCerrar} />)
    await act(async () => {})
    await act(async () => {
      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    })
    expect(onCerrar).toHaveBeenCalledOnce()
    unmount()
    await act(async () => {
      await vi.advanceTimersByTimeAsync(60_000)
    })
    expect(servicio.token).toHaveBeenCalledTimes(1)
  })
})
