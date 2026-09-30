/** Respuesta paginada del backend (app/schemas/common.py). */
export interface Pagina<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  pages: number
}
