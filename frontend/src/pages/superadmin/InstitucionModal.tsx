import { useState, type FormEvent } from 'react'
import { AlertaError, Campo, Seccion } from '../../components/common/FormField'
import Modal from '../../components/common/Modal'
import { mensajeDeError } from '../../services/api'
import { institucionesService } from '../../services/instituciones.service'
import type { InstitucionCreatePayload, InstitucionDetalle } from '../../types/institucion.types'
import type { ModoGeo } from '../../types/user.types'
import { claseInput } from '../../utils/estilos'
import { SLUG_REGEX, slugify } from '../../utils/slug'

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

/** Valores por defecto (mismos que el backend: CONFIGURACION_INSTITUCION_DEFAULT). */
const CONFIG_DEFAULT = {
  tolerancia_tardanza_minutos: '10',
  umbral_inasistencia: '30',
  modo_geo_por_defecto: 'DESACTIVADO' as ModoGeo,
  radio_geo_por_defecto_metros: '50',
  plazo_justificacion_dias: '7',
  docente_resuelve_justificaciones: true,
  tardanzas_por_falta: '0',
}

const MODOS_GEO: { valor: ModoGeo; etiqueta: string }[] = [
  { valor: 'DESACTIVADO', etiqueta: 'Desactivada' },
  { valor: 'OPCIONAL', etiqueta: 'Opcional' },
  { valor: 'OBLIGATORIO', etiqueta: 'Obligatoria' },
]

interface Formulario {
  nombre: string
  slug: string
  dominio: string
  logo_url: string
  tolerancia_tardanza_minutos: string
  umbral_inasistencia: string
  modo_geo_por_defecto: ModoGeo
  radio_geo_por_defecto_metros: string
  plazo_justificacion_dias: string
  docente_resuelve_justificaciones: boolean
  tardanzas_por_falta: string
  crear_admin: boolean
  admin_email: string
  admin_nombres: string
  admin_apellidos: string
  admin_tipo_documento: string
  admin_numero_documento: string
}

type Errores = Partial<Record<keyof Formulario, string>>

function formularioInicial(inst: InstitucionDetalle | null): Formulario {
  const config = inst?.configuracion
  return {
    nombre: inst?.nombre ?? '',
    slug: inst?.slug ?? '',
    dominio: inst?.dominio ?? '',
    logo_url: inst?.logo_url ?? '',
    tolerancia_tardanza_minutos: config
      ? String(config.tolerancia_tardanza_minutos)
      : CONFIG_DEFAULT.tolerancia_tardanza_minutos,
    umbral_inasistencia: config ? String(config.umbral_inasistencia) : CONFIG_DEFAULT.umbral_inasistencia,
    modo_geo_por_defecto: config?.modo_geo_por_defecto ?? CONFIG_DEFAULT.modo_geo_por_defecto,
    radio_geo_por_defecto_metros: config
      ? String(config.radio_geo_por_defecto_metros)
      : CONFIG_DEFAULT.radio_geo_por_defecto_metros,
    // Instituciones creadas antes de la Fase 12 pueden no tener estas claves
    plazo_justificacion_dias: String(config?.plazo_justificacion_dias ?? CONFIG_DEFAULT.plazo_justificacion_dias),
    docente_resuelve_justificaciones:
      config?.docente_resuelve_justificaciones ?? CONFIG_DEFAULT.docente_resuelve_justificaciones,
    tardanzas_por_falta: String(config?.tardanzas_por_falta ?? CONFIG_DEFAULT.tardanzas_por_falta),
    crear_admin: false,
    admin_email: '',
    admin_nombres: '',
    admin_apellidos: '',
    admin_tipo_documento: '',
    admin_numero_documento: '',
  }
}

function enteroEnRango(valor: string, min: number, max: number): boolean {
  if (!/^\d+$/.test(valor.trim())) return false
  const n = Number(valor)
  return n >= min && n <= max
}

function validar(f: Formulario, esCreacion: boolean): Errores {
  const e: Errores = {}
  if (f.nombre.trim().length < 2) e.nombre = 'Ingresa el nombre (mínimo 2 caracteres).'
  if (!f.slug) e.slug = 'Ingresa el identificador.'
  else if (!SLUG_REGEX.test(f.slug)) e.slug = 'Solo minúsculas, números y guiones (ej. uni-nacional).'
  if (f.logo_url.trim() && !/^https?:\/\//.test(f.logo_url.trim()))
    e.logo_url = 'Debe ser una URL que empiece con http:// o https://'
  if (!enteroEnRango(f.tolerancia_tardanza_minutos, 0, 120))
    e.tolerancia_tardanza_minutos = 'Entre 0 y 120 minutos.'
  if (!enteroEnRango(f.umbral_inasistencia, 1, 100)) e.umbral_inasistencia = 'Entre 1 y 100 %.'
  if (!enteroEnRango(f.radio_geo_por_defecto_metros, 5, 5000))
    e.radio_geo_por_defecto_metros = 'Entre 5 y 5000 metros.'
  if (!enteroEnRango(f.plazo_justificacion_dias, 0, 365))
    e.plazo_justificacion_dias = 'Entre 0 y 365 días.'
  if (!enteroEnRango(f.tardanzas_por_falta, 0, 20)) e.tardanzas_por_falta = 'Entre 0 y 20.'

  if (esCreacion && f.crear_admin) {
    if (!EMAIL_REGEX.test(f.admin_email.trim())) e.admin_email = 'Ingresa un correo válido.'
    if (!f.admin_nombres.trim()) e.admin_nombres = 'Ingresa los nombres.'
    if (!f.admin_apellidos.trim()) e.admin_apellidos = 'Ingresa los apellidos.'
  }
  return e
}

function construirPayload(f: Formulario, esCreacion: boolean): InstitucionCreatePayload {
  const payload: InstitucionCreatePayload = {
    nombre: f.nombre.trim(),
    slug: f.slug,
    dominio: f.dominio.trim() || null,
    logo_url: f.logo_url.trim() || null,
    configuracion: {
      tolerancia_tardanza_minutos: Number(f.tolerancia_tardanza_minutos),
      umbral_inasistencia: Number(f.umbral_inasistencia),
      modo_geo_por_defecto: f.modo_geo_por_defecto,
      radio_geo_por_defecto_metros: Number(f.radio_geo_por_defecto_metros),
      plazo_justificacion_dias: Number(f.plazo_justificacion_dias),
      docente_resuelve_justificaciones: f.docente_resuelve_justificaciones,
      tardanzas_por_falta: Number(f.tardanzas_por_falta),
    },
  }
  if (esCreacion && f.crear_admin) {
    payload.admin_inicial = {
      email: f.admin_email.trim(),
      nombres: f.admin_nombres.trim(),
      apellidos: f.admin_apellidos.trim(),
      tipo_documento: f.admin_tipo_documento.trim() || null,
      numero_documento: f.admin_numero_documento.trim() || null,
    }
  }
  return payload
}

interface Props {
  abierto: boolean
  /** null = crear; con valor = editar */
  institucion: InstitucionDetalle | null
  onCerrar: () => void
  onGuardado: (institucion: InstitucionDetalle) => void
}

/** Formulario de alta/edición de institución (datos, políticas de asistencia y admin inicial). */
export default function InstitucionModal({ abierto, institucion, onCerrar, onGuardado }: Props) {
  if (!abierto) return null
  // `key` reinicia el estado del formulario al cambiar de institución
  return (
    <FormularioInstitucion
      key={institucion?.id ?? 'nueva'}
      institucion={institucion}
      onCerrar={onCerrar}
      onGuardado={onGuardado}
    />
  )
}

function FormularioInstitucion({ institucion, onCerrar, onGuardado }: Omit<Props, 'abierto'>) {
  const esCreacion = institucion === null
  const [form, setForm] = useState<Formulario>(() => formularioInicial(institucion))
  const [slugEditado, setSlugEditado] = useState(!esCreacion)
  const [errores, setErrores] = useState<Errores>({})
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null)
  const [guardando, setGuardando] = useState(false)

  const cambiar = <K extends keyof Formulario>(campo: K, valor: Formulario[K]) =>
    setForm((prev) => ({ ...prev, [campo]: valor }))

  const onNombre = (nombre: string) =>
    setForm((prev) => ({ ...prev, nombre, slug: slugEditado ? prev.slug : slugify(nombre) }))

  const onSubmit = async (evento: FormEvent) => {
    evento.preventDefault()
    const nuevosErrores = validar(form, esCreacion)
    setErrores(nuevosErrores)
    setErrorGeneral(null)
    if (Object.keys(nuevosErrores).length > 0) return

    setGuardando(true)
    try {
      const payload = construirPayload(form, esCreacion)
      const guardada = esCreacion
        ? await institucionesService.crear(payload)
        : await institucionesService.actualizar(institucion.id, payload)
      onGuardado(guardada)
    } catch (error) {
      setErrorGeneral(mensajeDeError(error, 'No se pudo guardar la institución.'))
      setGuardando(false)
    }
  }

  const campo = (
    nombre: keyof Formulario,
    etiqueta: string,
    props: React.InputHTMLAttributes<HTMLInputElement> = {},
    ayuda?: string,
  ) => (
    <Campo id={`inst-${nombre}`} etiqueta={etiqueta} error={errores[nombre]} ayuda={ayuda}>
      <input
        id={`inst-${nombre}`}
        value={form[nombre] as string}
        onChange={(e) => cambiar(nombre, e.target.value as never)}
        aria-invalid={Boolean(errores[nombre])}
        className={claseInput(Boolean(errores[nombre]))}
        {...props}
      />
    </Campo>
  )

  return (
    <Modal
      abierto
      titulo={esCreacion ? 'Nueva institución' : `Editar ${institucion.nombre}`}
      onCerrar={onCerrar}
      ancho="max-w-2xl"
    >
      <form onSubmit={onSubmit} noValidate className="space-y-6" aria-label="Formulario de institución">
        <AlertaError mensaje={errorGeneral} />

        <Seccion titulo="Datos generales">
          <div className="grid gap-4 sm:grid-cols-2">
            <Campo id="inst-nombre" etiqueta="Nombre" error={errores.nombre}>
              <input
                id="inst-nombre"
                value={form.nombre}
                onChange={(e) => onNombre(e.target.value)}
                aria-invalid={Boolean(errores.nombre)}
                className={claseInput(Boolean(errores.nombre))}
                placeholder="Universidad Nacional"
                autoFocus
              />
            </Campo>
            <Campo
              id="inst-slug"
              etiqueta="Identificador (slug)"
              error={errores.slug}
              ayuda="Único. Minúsculas, números y guiones."
            >
              <input
                id="inst-slug"
                value={form.slug}
                onChange={(e) => {
                  setSlugEditado(true)
                  cambiar('slug', e.target.value.toLowerCase())
                }}
                aria-invalid={Boolean(errores.slug)}
                className={claseInput(Boolean(errores.slug))}
                placeholder="uni-nacional"
              />
            </Campo>
            {campo('dominio', 'Dominio (opcional)', { placeholder: 'uninacional.edu.pe' })}
            {campo('logo_url', 'URL del logo (opcional)', { placeholder: 'https://…/logo.png', type: 'url' })}
          </div>
        </Seccion>

        <Seccion titulo="Políticas de asistencia">
          <div className="grid gap-4 sm:grid-cols-2">
            {campo('tolerancia_tardanza_minutos', 'Tolerancia de tardanza (min)', { inputMode: 'numeric' })}
            {campo(
              'umbral_inasistencia',
              'Umbral de inasistencia (%)',
              { inputMode: 'numeric' },
              'Porcentaje de faltas para alerta o inhabilitación.',
            )}
            <Campo id="inst-modo_geo" etiqueta="Geolocalización por defecto">
              <select
                id="inst-modo_geo"
                value={form.modo_geo_por_defecto}
                onChange={(e) => cambiar('modo_geo_por_defecto', e.target.value as ModoGeo)}
                className={claseInput(false)}
              >
                {MODOS_GEO.map((m) => (
                  <option key={m.valor} value={m.valor}>
                    {m.etiqueta}
                  </option>
                ))}
              </select>
            </Campo>
            {campo('radio_geo_por_defecto_metros', 'Radio por defecto (m)', { inputMode: 'numeric' })}
            {campo(
              'plazo_justificacion_dias',
              'Plazo para justificar (días)',
              { inputMode: 'numeric' },
              'Días desde la clase para solicitar una justificación.',
            )}
            {campo(
              'tardanzas_por_falta',
              'Tardanzas que equivalen a una falta',
              { inputMode: 'numeric' },
              '0 = las tardanzas no suman faltas.',
            )}
          </div>
          <label className="flex items-center gap-2 text-sm text-ink-secondary cursor-pointer">
            <input
              type="checkbox"
              checked={form.docente_resuelve_justificaciones}
              onChange={(e) => cambiar('docente_resuelve_justificaciones', e.target.checked)}
              className="rounded border-line bg-surface text-primary-600 focus:ring-primary-500"
            />
            Los docentes pueden aprobar o rechazar justificaciones de sus secciones
          </label>
        </Seccion>

        {esCreacion && (
          <Seccion titulo="Administrador inicial">
            <label className="flex items-center gap-2 text-sm text-ink-secondary cursor-pointer">
              <input
                type="checkbox"
                checked={form.crear_admin}
                onChange={(e) => cambiar('crear_admin', e.target.checked)}
                className="rounded border-line bg-surface text-primary-600 focus:ring-primary-500"
              />
              Crear el primer administrador de la institución
            </label>
            {form.crear_admin && (
              <div className="grid gap-4 sm:grid-cols-2 mt-4">
                {campo('admin_nombres', 'Nombres')}
                {campo('admin_apellidos', 'Apellidos')}
                <div className="sm:col-span-2">
                  {campo(
                    'admin_email',
                    'Correo electrónico',
                    { type: 'email', autoComplete: 'off' },
                    'Recibirá una invitación para activar su cuenta y definir su contraseña.',
                  )}
                </div>
                {campo('admin_tipo_documento', 'Tipo de documento (opcional)', { placeholder: 'DNI' })}
                {campo('admin_numero_documento', 'N.º de documento (opcional)')}
              </div>
            )}
          </Seccion>
        )}

        <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-3 pt-2">
          <button type="button" onClick={onCerrar} className="btn-secondary">
            Cancelar
          </button>
          <button type="submit" disabled={guardando} className="btn-primary">
            {guardando ? 'Guardando…' : esCreacion ? 'Crear institución' : 'Guardar cambios'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
