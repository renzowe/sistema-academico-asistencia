import type {
  Carrera,
  CarreraPayload,
  Curso,
  CursoPayload,
  FiltrosCarreras,
  FiltrosCursos,
  FiltrosPaginados,
  FiltrosSecciones,
  Periodo,
  PeriodoPayload,
  Seccion,
  SeccionPayload,
} from '../types/academico.types'
import type { Pagina } from '../types/common.types'
import api from './api'

const API = '/api/v1'

/** CRUD REST estándar de un recurso de la estructura académica. */
function recurso<T, P, F extends FiltrosPaginados>(ruta: string) {
  const base = `${API}/${ruta}`
  return {
    async listar(filtros: F): Promise<Pagina<T>> {
      const { data } = await api.get<Pagina<T>>(base, { params: filtros })
      return data
    },
    async obtener(id: string): Promise<T> {
      const { data } = await api.get<T>(`${base}/${id}`)
      return data
    },
    async crear(payload: P): Promise<T> {
      const { data } = await api.post<T>(base, payload)
      return data
    },
    async actualizar(id: string, payload: P): Promise<T> {
      const { data } = await api.put<T>(`${base}/${id}`, payload)
      return data
    },
    async eliminar(id: string): Promise<void> {
      await api.delete(`${base}/${id}`)
    },
  }
}

const TAMANO_MAXIMO = 100

/**
 * Recorre todas las páginas de un listado (para selectores). El backend
 * limita page_size a 100, así que se piden páginas sucesivas hasta completar.
 */
export async function obtenerTodos<T, F extends FiltrosPaginados>(
  listar: (filtros: F) => Promise<Pagina<T>>,
  filtros: Omit<F, 'page' | 'page_size'>,
): Promise<T[]> {
  const items: T[] = []
  for (let page = 1; ; page++) {
    const pagina = await listar({ ...filtros, page, page_size: TAMANO_MAXIMO } as F)
    items.push(...pagina.items)
    if (page >= pagina.pages) return items
  }
}

export const carrerasService = recurso<Carrera, CarreraPayload, FiltrosCarreras>('carreras')
export const cursosService = recurso<Curso, CursoPayload, FiltrosCursos>('cursos')
export const seccionesService = recurso<Seccion, SeccionPayload, FiltrosSecciones>('secciones')

export const periodosService = {
  ...recurso<Periodo, PeriodoPayload, FiltrosPaginados>('periodos'),
  /** Marca el periodo como vigente (el backend desmarca el anterior). */
  async marcarActual(id: string): Promise<Periodo> {
    const { data } = await api.patch<Periodo>(`${API}/periodos/${id}/actual`)
    return data
  },
}
