import type { AccionAuditoria } from '../types/auditoria.types'

export type TonoAccion = 'neutro' | 'positivo' | 'alerta' | 'critico'

/** Texto y tono de cada acción. El tono solo refuerza: el texto siempre está presente. */
export const ACCIONES: Record<AccionAuditoria, { etiqueta: string; tono: TonoAccion }> = {
  LOGIN_SUPERADMIN: { etiqueta: 'Acceso del superadministrador', tono: 'neutro' },
  LOGIN_BLOQUEADO: { etiqueta: 'Login bloqueado por intentos fallidos', tono: 'critico' },
  INSTITUCION_CREADA: { etiqueta: 'Institución creada', tono: 'positivo' },
  INSTITUCION_ACTUALIZADA: { etiqueta: 'Institución editada', tono: 'neutro' },
  INSTITUCION_SUSPENDIDA: { etiqueta: 'Institución suspendida', tono: 'critico' },
  INSTITUCION_REACTIVADA: { etiqueta: 'Institución reactivada', tono: 'positivo' },
  CONFIGURACION_ACTUALIZADA: { etiqueta: 'Configuración modificada', tono: 'alerta' },
  USUARIO_CREADO: { etiqueta: 'Usuario creado', tono: 'positivo' },
  USUARIO_ACTUALIZADO: { etiqueta: 'Usuario editado', tono: 'neutro' },
  USUARIO_DESACTIVADO: { etiqueta: 'Usuario desactivado', tono: 'critico' },
  USUARIO_REACTIVADO: { etiqueta: 'Usuario reactivado', tono: 'positivo' },
  PASSWORD_RESTABLECIDA: { etiqueta: 'Contraseña restablecida', tono: 'alerta' },
  ASISTENCIA_REGULARIZADA: { etiqueta: 'Asistencia modificada tras el cierre', tono: 'alerta' },
  JUSTIFICACION_APROBADA: { etiqueta: 'Justificación aprobada', tono: 'positivo' },
  JUSTIFICACION_RECHAZADA: { etiqueta: 'Justificación rechazada', tono: 'neutro' },
  INVITACION_ENVIADA: { etiqueta: 'Invitación enviada', tono: 'neutro' },
  INVITACION_REENVIADA: { etiqueta: 'Invitación reenviada', tono: 'neutro' },
  CUENTA_ACTIVADA: { etiqueta: 'Cuenta activada', tono: 'positivo' },
  RECUPERACION_SOLICITADA: { etiqueta: 'Recuperación de contraseña solicitada', tono: 'alerta' },
}

/** Eventos de plataforma (sin institución): solo los ve el SUPERADMIN. */
export const ACCIONES_SOLO_PLATAFORMA: AccionAuditoria[] = ['LOGIN_SUPERADMIN', 'LOGIN_BLOQUEADO']

export function etiquetaAccion(accion: string): string {
  return ACCIONES[accion as AccionAuditoria]?.etiqueta ?? accion
}

/** Nombres legibles de los campos guardados en valores_anteriores / valores_nuevos. */
const CAMPOS: Record<string, string> = {
  estado: 'Estado',
  metodo: 'Método',
  observaciones: 'Observaciones',
  marcado_por_id: 'Marcado por (id)',
  sesion_id: 'Sesión (id)',
  fecha: 'Fecha de la clase',
  estudiante: 'Estudiante',
  estudiante_id: 'Estudiante (id)',
  asistencia_id: 'Asistencia (id)',
  estado_asistencia: 'Estado de la asistencia',
  comentario: 'Comentario',
  email: 'Correo',
  nombres: 'Nombres',
  apellidos: 'Apellidos',
  tipo_documento: 'Tipo de documento',
  numero_documento: 'Nº de documento',
  rol: 'Rol',
  esta_activo: 'Activo',
  esta_activa: 'Activa',
  sesiones_revocadas: 'Sesiones cerradas',
  expira_en: 'Vence',
  origen: 'Origen',
  reenvio: 'Reenvío',
  nombre: 'Nombre',
  slug: 'Slug',
  dominio: 'Dominio',
  logo_url: 'Logo',
  configuracion: 'Configuración',
  limite_por: 'Límite alcanzado por',
  ventana_segundos: 'Ventana (segundos)',
  tolerancia_tardanza_minutos: 'Tolerancia de tardanza (min)',
  umbral_inasistencia: 'Umbral de inasistencia (%)',
  modo_geo_por_defecto: 'Geolocalización por defecto',
  radio_geo_por_defecto_metros: 'Radio por defecto (m)',
  plazo_justificacion_dias: 'Plazo para justificar (días)',
  docente_resuelve_justificaciones: 'Docente resuelve justificaciones',
  tardanzas_por_falta: 'Tardanzas por falta',
}

export function etiquetaCampo(campo: string): string {
  return CAMPOS[campo] ?? campo
}

/** Valor legible: Sí/No, listas, objetos como JSON y "—" para vacío. */
export function formatearValor(valor: unknown): string {
  if (valor === null || valor === undefined || valor === '') return '—'
  if (typeof valor === 'boolean') return valor ? 'Sí' : 'No'
  if (Array.isArray(valor)) return valor.map(formatearValor).join(', ')
  if (typeof valor === 'object') return JSON.stringify(valor, null, 2)
  return String(valor)
}

const formatoHora = new Intl.DateTimeFormat('es-PE', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
const formatoDia = new Intl.DateTimeFormat('es-PE', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })

const formatoFechaHora = new Intl.DateTimeFormat('es-PE', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })

export function fechaHoraCorta(iso: string): string {
  return formatoFechaHora.format(new Date(iso))
}

export function horaLocal(iso: string): string {
  return formatoHora.format(new Date(iso))
}

/** Clave YYYY-MM-DD del día local del evento (para agrupar la línea de tiempo). */
export function diaLocal(iso: string): string {
  const d = new Date(iso)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

export function etiquetaDia(clave: string): string {
  const [anio, mes, dia] = clave.split('-').map(Number)
  const texto = formatoDia.format(new Date(anio, mes - 1, dia))
  return texto.charAt(0).toUpperCase() + texto.slice(1)
}
