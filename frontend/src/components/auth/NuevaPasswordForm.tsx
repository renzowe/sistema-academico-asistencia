import { Eye, EyeOff } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { claseInput } from '../../utils/estilos'
import { PASSWORD_MIN } from '../../utils/password'
import { AlertaError } from '../common/FormField'

interface Errores {
  password?: string
  confirmacion?: string
}

function validar(password: string, confirmacion: string): Errores {
  const errores: Errores = {}
  if (password.length < PASSWORD_MIN) errores.password = `Mínimo ${PASSWORD_MIN} caracteres.`
  else if (password.length > 128) errores.password = 'Máximo 128 caracteres.'
  if (!errores.password && confirmacion !== password) errores.confirmacion = 'Las contraseñas no coinciden.'
  return errores
}

/** Definir una contraseña nueva (con confirmación). Lo usan activación y restablecimiento. */
export default function NuevaPasswordForm({
  textoBoton,
  error,
  onEnviar,
}: {
  textoBoton: string
  error: string | null
  onEnviar: (password: string) => Promise<void>
}) {
  const [password, setPassword] = useState('')
  const [confirmacion, setConfirmacion] = useState('')
  const [visible, setVisible] = useState(false)
  const [errores, setErrores] = useState<Errores>({})
  const [enviando, setEnviando] = useState(false)

  const onSubmit = async (evento: FormEvent) => {
    evento.preventDefault()
    const nuevos = validar(password, confirmacion)
    setErrores(nuevos)
    if (Object.keys(nuevos).length > 0) return
    setEnviando(true)
    try {
      await onEnviar(password)
    } finally {
      setEnviando(false)
    }
  }

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4" aria-label="Definir contraseña">
      <AlertaError mensaje={error} />
      <div className="space-y-1.5">
        <label htmlFor="nueva-password" className="block text-sm font-medium text-ink-secondary">Nueva contraseña</label>
        <div className="relative">
          <input
            id="nueva-password"
            type={visible ? 'text' : 'password'}
            autoComplete="new-password"
            autoFocus
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className={`${claseInput(Boolean(errores.password))} pr-11`}
            aria-invalid={Boolean(errores.password)}
            aria-describedby="nueva-password-ayuda"
          />
          <button
            type="button"
            onClick={() => setVisible((v) => !v)}
            className="absolute inset-y-0 right-0 flex items-center rounded-r-lg px-3 text-ink-muted transition-colors hover:text-ink"
            aria-label={visible ? 'Ocultar contraseña' : 'Mostrar contraseña'}
            aria-pressed={visible}
          >
            {visible ? <EyeOff className="h-4 w-4" aria-hidden="true" /> : <Eye className="h-4 w-4" aria-hidden="true" />}
          </button>
        </div>
        <p id="nueva-password-ayuda" className={`text-xs ${errores.password ? 'font-medium text-red-600' : 'text-ink-muted'}`}>
          {errores.password ?? `Mínimo ${PASSWORD_MIN} caracteres. Usa una frase o combina letras, números y símbolos.`}
        </p>
      </div>
      <div className="space-y-1.5">
        <label htmlFor="confirmar-password" className="block text-sm font-medium text-ink-secondary">Confirmar contraseña</label>
        <input
          id="confirmar-password"
          type={visible ? 'text' : 'password'}
          autoComplete="new-password"
          value={confirmacion}
          onChange={(e) => setConfirmacion(e.target.value)}
          className={claseInput(Boolean(errores.confirmacion))}
          aria-invalid={Boolean(errores.confirmacion)}
        />
        {errores.confirmacion && <p className="text-xs font-medium text-red-600">{errores.confirmacion}</p>}
      </div>
      <button type="submit" className="btn-primary w-full py-2.5" disabled={enviando}>
        {enviando ? 'Guardando…' : textoBoton}
      </button>
    </form>
  )
}
