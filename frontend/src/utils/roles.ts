import {
  BarChart3,
  BookOpen,
  Building2,
  CalendarCheck,
  CalendarRange,
  FileCheck2,
  FileText,
  History,
  Layers,
  LayoutDashboard,
  ScanLine,
  ScrollText,
  Settings,
  Users,
  type LucideIcon,
} from 'lucide-react'
import type { RolUsuario } from '../types/user.types'
import type { RolGestionable } from '../types/usuario.types'

/** Ruta de inicio de cada rol tras el login. */
export const RUTA_INICIO_POR_ROL: Record<RolUsuario, string> = {
  SUPERADMIN: '/superadmin/dashboard',
  ADMIN_INSTITUCION: '/admin/dashboard',
  DOCENTE: '/docente/dashboard',
  ESTUDIANTE: '/estudiante/dashboard',
}

export const ETIQUETA_ROL: Record<RolUsuario, string> = {
  SUPERADMIN: 'Superadministrador',
  ADMIN_INSTITUCION: 'Administrador',
  DOCENTE: 'Docente',
  ESTUDIANTE: 'Estudiante',
}

export interface ItemNavegacion {
  etiqueta: string
  ruta: string
  icono: LucideIcon
  /** Grupo del menú; los ítems consecutivos con el mismo grupo se muestran juntos */
  grupo: string
}

/** Menú lateral por rol (el orden es el de la barra lateral). */
export const NAVEGACION_POR_ROL: Record<RolUsuario, ItemNavegacion[]> = {
  SUPERADMIN: [
    { etiqueta: 'Panel general', ruta: '/superadmin/dashboard', icono: LayoutDashboard, grupo: 'General' },
    { etiqueta: 'Instituciones', ruta: '/superadmin/instituciones', icono: Building2, grupo: 'Gestión' },
    { etiqueta: 'Auditoría', ruta: '/superadmin/auditoria', icono: ScrollText, grupo: 'Gestión' },
  ],
  ADMIN_INSTITUCION: [
    { etiqueta: 'Panel', ruta: '/admin/dashboard', icono: LayoutDashboard, grupo: 'General' },
    { etiqueta: 'Usuarios', ruta: '/admin/usuarios', icono: Users, grupo: 'Comunidad' },
    { etiqueta: 'Periodos', ruta: '/admin/periodos', icono: CalendarRange, grupo: 'Estructura académica' },
    { etiqueta: 'Carreras y cursos', ruta: '/admin/carreras', icono: BookOpen, grupo: 'Estructura académica' },
    { etiqueta: 'Secciones', ruta: '/admin/secciones', icono: Layers, grupo: 'Estructura académica' },
    { etiqueta: 'Justificaciones', ruta: '/admin/justificaciones', icono: FileCheck2, grupo: 'Asistencia' },
    { etiqueta: 'Reportes', ruta: '/admin/reportes', icono: BarChart3, grupo: 'Asistencia' },
    { etiqueta: 'Auditoría', ruta: '/admin/auditoria', icono: ScrollText, grupo: 'Administración' },
    { etiqueta: 'Configuración', ruta: '/admin/configuracion', icono: Settings, grupo: 'Administración' },
  ],
  DOCENTE: [
    { etiqueta: 'Mis clases', ruta: '/docente/dashboard', icono: CalendarCheck, grupo: 'General' },
    { etiqueta: 'Mis cursos', ruta: '/docente/mis-cursos', icono: BookOpen, grupo: 'General' },
    { etiqueta: 'Justificaciones', ruta: '/docente/justificaciones', icono: FileCheck2, grupo: 'Seguimiento' },
    { etiqueta: 'Reportes', ruta: '/docente/reportes', icono: BarChart3, grupo: 'Seguimiento' },
  ],
  ESTUDIANTE: [
    { etiqueta: 'Mi asistencia', ruta: '/estudiante/dashboard', icono: LayoutDashboard, grupo: 'General' },
    { etiqueta: 'Mis cursos', ruta: '/estudiante/mis-cursos', icono: BookOpen, grupo: 'General' },
    { etiqueta: 'Marcar asistencia', ruta: '/estudiante/escanear', icono: ScanLine, grupo: 'General' },
    { etiqueta: 'Mi historial', ruta: '/estudiante/historial', icono: History, grupo: 'Seguimiento' },
    { etiqueta: 'Mis justificaciones', ruta: '/estudiante/justificaciones', icono: FileText, grupo: 'Seguimiento' },
  ],
}

/** Nombre del rol en minúscula, para textos como "Nuevo docente". */
export const ETIQUETA_ROL_GESTIONABLE: Record<RolGestionable, string> = {
  DOCENTE: 'docente',
  ESTUDIANTE: 'estudiante',
}
