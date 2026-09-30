import type { Pagina } from '../types/common.types'
import type {
  FiltrosInstituciones,
  InstitucionCreatePayload,
  InstitucionDetalle,
  InstitucionesEstadisticas,
  InstitucionPayload,
} from '../types/institucion.types'
import api from './api'

const BASE = '/api/v1/instituciones'

export const institucionesService = {
  async listar(filtros: FiltrosInstituciones): Promise<Pagina<InstitucionDetalle>> {
    const { data } = await api.get<Pagina<InstitucionDetalle>>(BASE, { params: filtros })
    return data
  },

  async estadisticas(): Promise<InstitucionesEstadisticas> {
    const { data } = await api.get<InstitucionesEstadisticas>(`${BASE}/estadisticas`)
    return data
  },

  async obtener(id: string): Promise<InstitucionDetalle> {
    const { data } = await api.get<InstitucionDetalle>(`${BASE}/${id}`)
    return data
  },

  async crear(payload: InstitucionCreatePayload): Promise<InstitucionDetalle> {
    const { data } = await api.post<InstitucionDetalle>(BASE, payload)
    return data
  },

  async actualizar(id: string, payload: InstitucionPayload): Promise<InstitucionDetalle> {
    const { data } = await api.put<InstitucionDetalle>(`${BASE}/${id}`, payload)
    return data
  },

  async cambiarEstado(id: string, esta_activa: boolean): Promise<InstitucionDetalle> {
    const { data } = await api.patch<InstitucionDetalle>(`${BASE}/${id}/status`, { esta_activa })
    return data
  },
}
