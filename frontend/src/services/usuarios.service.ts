import type { Pagina } from '../types/common.types'
import type { Usuario } from '../types/user.types'
import type { FiltrosUsuarios, UsuarioCreatePayload, UsuarioDatosPayload } from '../types/usuario.types'
import api from './api'

const BASE = '/api/v1/usuarios'

/** Usuarios de la institución del admin en sesión (el backend fija el tenant). */
export const usuariosService = {
  async listar(filtros: FiltrosUsuarios): Promise<Pagina<Usuario>> {
    const { data } = await api.get<Pagina<Usuario>>(BASE, { params: filtros })
    return data
  },

  async obtener(id: string): Promise<Usuario> {
    const { data } = await api.get<Usuario>(`${BASE}/${id}`)
    return data
  },

  async crear(payload: UsuarioCreatePayload): Promise<Usuario> {
    const { data } = await api.post<Usuario>(BASE, payload)
    return data
  },

  async actualizar(id: string, payload: UsuarioDatosPayload): Promise<Usuario> {
    const { data } = await api.put<Usuario>(`${BASE}/${id}`, payload)
    return data
  },

  async cambiarEstado(id: string, esta_activo: boolean): Promise<Usuario> {
    const { data } = await api.patch<Usuario>(`${BASE}/${id}/status`, { esta_activo })
    return data
  },

  async reenviarInvitacion(id: string): Promise<string> {
    const { data } = await api.post<{ detail: string }>(`${BASE}/${id}/invitacion`)
    return data.detail
  },

  async enviarRecuperacion(id: string): Promise<string> {
    const { data } = await api.post<{ detail: string }>(`${BASE}/${id}/recuperacion`)
    return data.detail
  },
}
