import type { Pagina } from '../types/common.types'
import type {
  DecisionJustificacion,
  EstadoJustificacion,
  Justificacion,
  MisAsistencias,
} from '../types/justificacion.types'
import api from './api'

const API = '/api/v1'

export const justificacionesService = {
  /** El estudiante solicita la justificación (multipart: motivo y comprobante opcional). */
  async justificar(asistenciaId: string, motivo: string, archivo?: File | null): Promise<Justificacion> {
    const datos = new FormData()
    datos.append('motivo', motivo)
    if (archivo) datos.append('archivo', archivo)
    const { data } = await api.post<Justificacion>(`${API}/asistencias/${asistenciaId}/justificar`, datos, {
      // axios completa el boundary del multipart
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return data
  },

  async misSolicitudes(): Promise<Justificacion[]> {
    const { data } = await api.get<Justificacion[]>(`${API}/justificaciones/mis-solicitudes`)
    return data
  },

  async misAsistencias(): Promise<MisAsistencias> {
    const { data } = await api.get<MisAsistencias>(`${API}/estudiantes/mis-asistencias`)
    return data
  },

  /** Bandeja de docente/admin. Sin estado: todas. */
  async bandeja(estado: EstadoJustificacion | null, page = 1, pageSize = 20): Promise<Pagina<Justificacion>> {
    const { data } = await api.get<Pagina<Justificacion>>(`${API}/justificaciones/pendientes`, {
      params: estado ? { estado, page, page_size: pageSize } : { todas: true, page, page_size: pageSize },
    })
    return data
  },

  async resolver(id: string, decision: DecisionJustificacion, comentario?: string): Promise<Justificacion> {
    const { data } = await api.patch<Justificacion>(`${API}/justificaciones/${id}/resolver`, {
      decision,
      ...(comentario ? { comentario } : {}),
    })
    return data
  },

  /**
   * Abre el comprobante en una pestaña nueva. Se descarga con el token (no es un
   * enlace público) y se muestra desde una URL local temporal.
   */
  async abrirDocumento(id: string): Promise<void> {
    // La pestaña se abre antes de la petición para que el navegador no la bloquee
    const ventana = window.open('', '_blank')
    try {
      const { data } = await api.get<Blob>(`${API}/justificaciones/${id}/documento`, { responseType: 'blob' })
      const url = URL.createObjectURL(data)
      if (ventana) ventana.location.href = url
      else window.open(url, '_blank')
      // Se libera la URL cuando la pestaña ya tuvo tiempo de cargarla
      setTimeout(() => URL.revokeObjectURL(url), 60_000)
    } catch (e) {
      ventana?.close()
      throw e
    }
  },
}
