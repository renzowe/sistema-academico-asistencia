import { useState, type FormEvent } from 'react'
import { mensajeDeError } from '../../services/api'
import type { Usuario } from '../../types/user.types'
import type { ServicioGestionUsuarios, UsuarioDatosPayload } from '../../types/usuario.types'
import { claseInput } from '../../utils/estilos'
import { AlertaError, Campo } from '../common/FormField'
import Modal from '../common/Modal'

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

interface Formulario {
  nombres: string
  apellidos: string
  email: string
  tipo_documento: string
  numero_documento: string
}

type Errores = Partial<Record<keyof Formulario, string>>

function validar(f: Formulario): Errores {
  const e: Errores = {}
  if (!f.nombres.trim()) e.nombres = 'Ingresa los nombres.'
  if (!f.apellidos.trim()) e.apellidos = 'Ingresa los apellidos.'
  if (!EMAIL_REGEX.test(f.email.trim())) e.email = 'Ingresa un correo válido.'
  return e
}

function datosPersonales(f: Formulario): UsuarioDatosPayload {
  return {
    email: f.email.trim(),
    nombres: f.nombres.trim(),
    apellidos: f.apellidos.trim(),
    tipo_documento: f.tipo_documento.trim() || null,
    numero_documento: f.numero_documento.trim() || null,
  }
}

interface Props {
  abierto: boolean
  /** Tipo de usuario en minúscula para los textos: "docente", "administrador"… */
  etiqueta: string
  /** null = crear; con valor = editar */
  usuario: Usuario | null
  /** Quien crea fija el rol y la institución; el formulario solo aporta los datos */
  servicio: Pick<ServicioGestionUsuarios, 'crear' | 'actualizar'>
  onCerrar: () => void
  onGuardado: (usuario: Usuario) => void
}

/**
 * Alta y edición de usuarios (docentes, estudiantes o administradores). El alta
 * no pide contraseña: el usuario recibe una invitación y la define él mismo.
 */
export default function UsuarioModal({ abierto, ...props }: Props) {
  if (!abierto) return null
  return <FormularioUsuario key={props.usuario?.id ?? `nuevo-${props.etiqueta}`} {...props} />
}

function FormularioUsuario({ etiqueta, usuario, servicio, onCerrar, onGuardado }: Omit<Props, 'abierto'>) {
  const esCreacion = usuario === null
  const [form, setForm] = useState<Formulario>({
    nombres: usuario?.nombres ?? '',
    apellidos: usuario?.apellidos ?? '',
    email: usuario?.email ?? '',
    tipo_documento: usuario?.tipo_documento ?? 'DNI',
    numero_documento: usuario?.numero_documento ?? '',
  })
  const [errores, setErrores] = useState<Errores>({})
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null)
  const [guardando, setGuardando] = useState(false)

  const cambiar = (campo: keyof Formulario, valor: string) =>
    setForm((prev) => ({ ...prev, [campo]: valor }))

  const onSubmit = async (evento: FormEvent) => {
    evento.preventDefault()
    const nuevosErrores = validar(form)
    setErrores(nuevosErrores)
    setErrorGeneral(null)
    if (Object.keys(nuevosErrores).length > 0) return

    setGuardando(true)
    try {
      let guardado: Usuario
      if (esCreacion) {
        guardado = await servicio.crear(datosPersonales(form))
      } else if (servicio.actualizar) {
        guardado = await servicio.actualizar(usuario.id, datosPersonales(form))
      } else {
        throw new Error('Edición no disponible')
      }
      onGuardado(guardado)
    } catch (error) {
      setErrorGeneral(mensajeDeError(error, 'No se pudo guardar el usuario.'))
      setGuardando(false)
    }
  }

  const campo = (nombre: keyof Formulario, etiqueta: string, props: React.InputHTMLAttributes<HTMLInputElement> = {}) => (
    <Campo id={`usr-${nombre}`} etiqueta={etiqueta} error={errores[nombre]}>
      <input
        id={`usr-${nombre}`}
        value={form[nombre]}
        onChange={(e) => cambiar(nombre, e.target.value)}
        aria-invalid={Boolean(errores[nombre])}
        className={claseInput(Boolean(errores[nombre]))}
        {...props}
      />
    </Campo>
  )

  return (
    <Modal
      abierto
      titulo={esCreacion ? `Nuevo ${etiqueta}` : `Editar ${etiqueta}`}
      onCerrar={onCerrar}
      ancho="max-w-2xl"
    >
      <form onSubmit={onSubmit} noValidate className="space-y-5" aria-label="Formulario de usuario">
        <AlertaError mensaje={errorGeneral} />

        <div className="grid gap-4 sm:grid-cols-2">
          {campo('nombres', 'Nombres', { autoFocus: true })}
          {campo('apellidos', 'Apellidos')}
          <div className="sm:col-span-2">
            {campo('email', 'Correo electrónico', {
              type: 'email',
              autoComplete: 'off',
              placeholder: 'usuario@institucion.edu',
            })}
          </div>
          {campo('tipo_documento', 'Tipo de documento (opcional)', { placeholder: 'DNI' })}
          {campo('numero_documento', 'N.º de documento (opcional)')}

          {esCreacion && (
            <p className="sm:col-span-2 rounded-xl border border-primary-200 bg-primary-50 px-3.5 py-2.5 text-sm text-ink-secondary">
              Se enviará una invitación a este correo para que el {etiqueta} active su cuenta y defina su propia
              contraseña.
            </p>
          )}
          {!esCreacion && form.email.trim().toLowerCase() !== usuario.email && (
            <p className="sm:col-span-2 text-xs text-amber-700">
              Al cambiar el correo se anulan los enlaces ya enviados a la dirección anterior.
            </p>
          )}
        </div>

        <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-3 pt-2">
          <button type="button" onClick={onCerrar} className="btn-secondary">
            Cancelar
          </button>
          <button type="submit" disabled={guardando} className="btn-primary">
            {guardando ? 'Guardando…' : esCreacion ? `Crear ${etiqueta}` : 'Guardar cambios'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
