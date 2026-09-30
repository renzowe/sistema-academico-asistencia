import type {
  AbrirSesionPayload,
  EstadoSesion,
  ListaAsistencia,
  MarcaAsistencia,
  SesionClase,
} from '../types/asistencia.types'
import api from './api'

const API = '/api/v1'

export const asistenciaService = {
  async sesiones(seccionId: string, estado?: EstadoSesion): Promise<SesionClase[]> {
    const { data } = await api.get<SesionClase[]>(`${API}/secciones/${seccionId}/sesiones`, {
      params: estado ? { estado } : undefined,
    })
    return data
  },
  /** Abre la sesión; el backend precarga a los matriculados como AUSENTE sin marcar. */
  async abrir(seccionId: string, opciones: AbrirSesionPayload = {}): Promise<SesionClase> {
    const { data } = await api.post<SesionClase>(`${API}/secciones/${seccionId}/sesiones`, opciones)
    return data
  },
  async cerrar(sesionId: string): Promise<SesionClase> {
    const { data } = await api.patch<SesionClase>(`${API}/sesiones/${sesionId}/cerrar`)
    return data
  },
  async lista(sesionId: string): Promise<ListaAsistencia> {
    const { data } = await api.get<ListaAsistencia>(`${API}/sesiones/${sesionId}/asistencias`)
    return data
  },
  /** Guarda varias marcas a la vez (todo o nada). */
  async guardar(sesionId: string, registros: MarcaAsistencia[]): Promise<ListaAsistencia> {
    const { data } = await api.post<ListaAsistencia>(`${API}/sesiones/${sesionId}/asistencias/masivo`, { registros })
    return data
  },
}
