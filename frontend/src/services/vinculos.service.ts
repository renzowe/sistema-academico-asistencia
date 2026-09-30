import type {
  AsignacionDocente,
  Horario,
  HorarioPayload,
  Matricula,
  MisCursos,
  SeccionDelDocente,
  SeccionDelEstudiante,
} from '../types/vinculos.types'
import api from './api'

const API = '/api/v1'

/** Docentes, matrículas y horarios de una sección (ADMIN_INSTITUCION). */
export const vinculosService = {
  async docentes(seccionId: string): Promise<AsignacionDocente[]> {
    const { data } = await api.get<AsignacionDocente[]>(`${API}/secciones/${seccionId}/docentes`)
    return data
  },
  async asignarDocente(seccionId: string, docenteId: string, esTitular: boolean): Promise<AsignacionDocente> {
    const { data } = await api.post<AsignacionDocente>(`${API}/secciones/${seccionId}/docentes`, {
      docente_id: docenteId,
      es_titular: esTitular,
    })
    return data
  },
  async quitarDocente(seccionId: string, docenteId: string): Promise<void> {
    await api.delete(`${API}/secciones/${seccionId}/docentes/${docenteId}`)
  },

  async estudiantes(seccionId: string, incluirRetirados = false): Promise<Matricula[]> {
    const { data } = await api.get<Matricula[]>(`${API}/secciones/${seccionId}/estudiantes`, {
      params: { incluir_retirados: incluirRetirados },
    })
    return data
  },
  async matricular(seccionId: string, estudianteId: string): Promise<Matricula> {
    const { data } = await api.post<Matricula>(`${API}/secciones/${seccionId}/matriculas`, {
      estudiante_id: estudianteId,
    })
    return data
  },
  async retirar(matriculaId: string): Promise<Matricula> {
    const { data } = await api.delete<Matricula>(`${API}/matriculas/${matriculaId}`)
    return data
  },

  async horarios(seccionId: string): Promise<Horario[]> {
    const { data } = await api.get<Horario[]>(`${API}/secciones/${seccionId}/horarios`)
    return data
  },
  async crearHorario(seccionId: string, payload: HorarioPayload): Promise<Horario> {
    const { data } = await api.post<Horario>(`${API}/secciones/${seccionId}/horarios`, payload)
    return data
  },
  async actualizarHorario(id: string, payload: HorarioPayload): Promise<Horario> {
    const { data } = await api.put<Horario>(`${API}/horarios/${id}`, payload)
    return data
  },
  async eliminarHorario(id: string): Promise<void> {
    await api.delete(`${API}/horarios/${id}`)
  },
}

/** Consultas propias del docente y del estudiante (periodo vigente por defecto). */
export const misCursosService = {
  async docente(periodoId?: string): Promise<MisCursos<SeccionDelDocente>> {
    const { data } = await api.get<MisCursos<SeccionDelDocente>>(`${API}/docentes/mis-cursos`, {
      params: periodoId ? { periodo_id: periodoId } : undefined,
    })
    return data
  },
  async estudiante(): Promise<MisCursos<SeccionDelEstudiante>> {
    const { data } = await api.get<MisCursos<SeccionDelEstudiante>>(`${API}/estudiantes/mis-cursos`)
    return data
  },
}
