import type { MarcarQRResultado, QRToken, UbicacionMarcado } from '../types/qr.types'
import api from './api'

const API = '/api/v1'

export const qrService = {
  /** Token vigente para proyectar (docente asignado, sesión abierta). */
  async token(sesionId: string): Promise<QRToken> {
    const { data } = await api.get<QRToken>(`${API}/sesiones/${sesionId}/qr-token`)
    return data
  },
  /** El estudiante registra su asistencia con el contenido del QR escaneado. */
  async marcar(token: string, ubicacion?: UbicacionMarcado | null): Promise<MarcarQRResultado> {
    const { data } = await api.post<MarcarQRResultado>(`${API}/asistencias/marcar-qr`, {
      token,
      ...(ubicacion ? { ubicacion } : {}),
    })
    return data
  },
}
