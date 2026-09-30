import type { EventoAuditoria, FiltrosAuditoria } from '../types/auditoria.types'
import type { Pagina } from '../types/common.types'
import api from './api'

export const auditoriaService = {
  /** Bitácora de solo lectura. El backend limita el alcance según el rol (tenant o global). */
  async listar(filtros: FiltrosAuditoria, page = 1, pageSize = 20): Promise<Pagina<EventoAuditoria>> {
    const params = Object.fromEntries(Object.entries(filtros).filter(([, v]) => v !== undefined && v !== '' && v !== false))
    const { data } = await api.get<Pagina<EventoAuditoria>>('/api/v1/auditoria', {
      params: { ...params, page, page_size: pageSize },
    })
    return data
  },
}
