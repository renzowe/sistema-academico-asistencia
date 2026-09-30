import type { Pagina } from '../types/common.types'
import type { Usuario } from '../types/user.types'
import type { ServicioGestionUsuarios } from '../types/usuario.types'
import api from './api'

/**
 * ADMIN_INSTITUCION de una institución, gestionados por el SUPERADMIN
 * (/api/v1/instituciones/{id}/administradores).
 */
export function administradoresService(institucionId: string): ServicioGestionUsuarios {
  const base = `/api/v1/instituciones/${institucionId}/administradores`
  return {
    async listar(filtros) {
      const { data } = await api.get<Pagina<Usuario>>(base, { params: filtros })
      return data
    },
    async crear(payload) {
      const { data } = await api.post<Usuario>(base, payload)
      return data
    },
    async cambiarEstado(id, esta_activo) {
      const { data } = await api.patch<Usuario>(`${base}/${id}/status`, { esta_activo })
      return data
    },
    async reenviarInvitacion(id) {
      const { data } = await api.post<{ detail: string }>(`${base}/${id}/invitacion`)
      return data.detail
    },
    async enviarRecuperacion(id) {
      const { data } = await api.post<{ detail: string }>(`${base}/${id}/recuperacion`)
      return data.detail
    },
  }
}
