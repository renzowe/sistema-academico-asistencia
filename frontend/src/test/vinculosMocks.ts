import type { Usuario } from '../types/user.types'
import type { AsignacionDocente, Horario, Matricula, UsuarioResumen } from '../types/vinculos.types'

export const resumen = (u: Partial<UsuarioResumen> = {}): UsuarioResumen => ({
  id: 'e-1', nombres: 'Ana', apellidos: 'Pérez', email: 'ana@prueba.com',
  numero_documento: '70809010', esta_activo: true, ...u,
})

export const usuario = (u: Partial<Usuario> = {}): Usuario => ({
  id: 'e-2', institucion_id: 'i-1', email: 'luis@prueba.com', nombres: 'Luis', apellidos: 'Ramos',
  tipo_documento: 'DNI', numero_documento: '44556677', rol: 'ESTUDIANTE', esta_activo: true, estado_cuenta: 'ACTIVADA', activado_at: '2026-09-28T00:00:00Z', invitacion_expira_en: null,
  created_at: '2026-09-28T00:00:00Z', updated_at: '2026-09-28T00:00:00Z', ...u,
})

export const matricula = (m: Partial<Matricula> = {}): Matricula => ({
  id: 'm-1', seccion_id: 's-1', estado: 'MATRICULADO', fecha_matricula: '2026-09-28T00:00:00Z',
  estudiante: resumen(), ...m,
})

export const asignacion = (a: Partial<AsignacionDocente> = {}): AsignacionDocente => ({
  id: 'a-1', seccion_id: 's-1', es_titular: true, created_at: '2026-09-28T00:00:00Z',
  docente: resumen({ id: 'd-1', nombres: 'Carlos', apellidos: 'Vega', email: 'carlos@prueba.com' }),
  ...a,
})

export const horario = (h: Partial<Horario> = {}): Horario => ({
  id: 'h-1', seccion_id: 's-1', dia_semana: 1, hora_inicio: '08:00:00', hora_fin: '10:00:00',
  aula: 'A-101', latitud: null, longitud: null, radio_metros: null, ...h,
})
