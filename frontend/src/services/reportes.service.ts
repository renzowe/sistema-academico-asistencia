import type {
  KPIsInstitucion,
  ReporteDocente,
  ResumenEstudiante,
  SabanaSeccion,
} from '../types/reportes.types'
import type { ResumenInstitucional } from '../types/institucion.types'
import type { ConfiguracionInstitucion } from '../types/user.types'
import api from './api'

const API = '/api/v1'

export interface RangoFechas {
  desde?: string
  hasta?: string
}

/** Nombre del archivo desde Content-Disposition (filename*=UTF-8''…) */
function nombreDeArchivo(cabecera: string | undefined, porDefecto: string): string {
  const coincidencia = cabecera?.match(/filename\*=UTF-8''([^;]+)/i)
  return coincidencia ? decodeURIComponent(coincidencia[1]) : porDefecto
}

export const reportesService = {
  async sabana(seccionId: string, rango: RangoFechas = {}): Promise<SabanaSeccion> {
    const { data } = await api.get<SabanaSeccion>(`${API}/reportes/secciones/${seccionId}/sabana`, { params: rango })
    return data
  },

  /** Descarga el Excel con el token (no es un enlace público) y lo guarda con su nombre. */
  async exportarExcel(seccionId: string, rango: RangoFechas = {}): Promise<string> {
    const resp = await api.get<Blob>(`${API}/reportes/secciones/${seccionId}/exportar-excel`, {
      params: rango,
      responseType: 'blob',
    })
    const nombre = nombreDeArchivo(resp.headers['content-disposition'] as string | undefined, 'asistencia.xlsx')
    const url = URL.createObjectURL(resp.data)
    const enlace = document.createElement('a')
    enlace.href = url
    enlace.download = nombre
    document.body.appendChild(enlace)
    enlace.click()
    enlace.remove()
    URL.revokeObjectURL(url)
    return nombre
  },

  async resumenEstudiante(estudianteId: string): Promise<ResumenEstudiante> {
    const { data } = await api.get<ResumenEstudiante>(`${API}/reportes/estudiante/${estudianteId}/resumen`)
    return data
  },

  async kpis(): Promise<KPIsInstitucion> {
    const { data } = await api.get<KPIsInstitucion>(`${API}/reportes/institucion/kpis`)
    return data
  },

  async docente(): Promise<ReporteDocente> {
    const { data } = await api.get<ReporteDocente>(`${API}/reportes/docente/secciones`)
    return data
  },
}

/** Configuración de la propia institución (ADMIN_INSTITUCION). */
export const miInstitucionService = {
  /** Conteos del panel del administrador (tenant del usuario en sesión). */
  async resumen(): Promise<ResumenInstitucional> {
    const { data } = await api.get<ResumenInstitucional>(`${API}/institucion/resumen`)
    return data
  },
}

export const configuracionService = {
  async obtener(): Promise<ConfiguracionInstitucion> {
    const { data } = await api.get<ConfiguracionInstitucion>(`${API}/institucion/configuracion`)
    return data
  },
  async actualizar(config: ConfiguracionInstitucion): Promise<ConfiguracionInstitucion> {
    const { data } = await api.put<ConfiguracionInstitucion>(`${API}/institucion/configuracion`, config)
    return data
  },
}
