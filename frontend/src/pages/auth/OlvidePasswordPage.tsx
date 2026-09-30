import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { AlertaError } from '../../components/common/FormField'
import Alert from '../../components/ui/Alert'
import { mensajeDeError } from '../../services/api'
import { authService } from '../../services/auth.service'
import { claseInput } from '../../utils/estilos'

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

/**
 * "Olvidé mi contraseña". La respuesta es siempre la misma, exista o no el
 * correo, para no revelar qué cuentas están registradas.
 */
export default function OlvidePasswordPage() {
  const [email, setEmail] = useState('')
  const [errorCampo, setErrorCampo] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [enviado, setEnviado] = useState<string | null>(null)
  const [enviando, setEnviando] = useState(false)

  const onSubmit = async (evento: FormEvent) => {
    evento.preventDefault()
    setError(null)
    if (!EMAIL_REGEX.test(email.trim())) {
      setErrorCampo('Ingresa un correo electrónico válido.')
      return
    }
    setErrorCampo(null)
    setEnviando(true)
    try {
      setEnviado(await authService.olvidePassword(email.trim()))
    } catch (e) {
      setError(mensajeDeError(e, 'No se pudo enviar la solicitud. Intenta nuevamente.'))
    } finally {
      setEnviando(false)
    }
  }

  return (
    <div className="card space-y-5 p-6 shadow-pop sm:p-8">
      <h2 className="text-lg font-semibold text-ink">¿Olvidaste tu contraseña?</h2>
      {enviado ? (
        <>
          <Alert tono="exito">{enviado}</Alert>
          <p className="text-xs text-ink-muted">
            El enlace vence en poco tiempo. Si tu cuenta aún no está activada, pide al administrador de tu institución que te
            reenvíe la invitación.
          </p>
        </>
      ) : (
        <form onSubmit={onSubmit} noValidate className="space-y-4" aria-label="Recuperar contraseña">
          <p className="text-sm text-ink-muted">Ingresa tu correo y te enviaremos un enlace para definir una nueva contraseña.</p>
          <AlertaError mensaje={error} />
          <div className="space-y-1.5">
            <label htmlFor="email-recuperacion" className="block text-sm font-medium text-ink-secondary">Correo electrónico</label>
            <input
              id="email-recuperacion"
              type="email"
              autoComplete="email"
              autoFocus
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className={claseInput(Boolean(errorCampo))}
              placeholder="usuario@institucion.edu"
              aria-invalid={Boolean(errorCampo)}
            />
            {errorCampo && <p className="text-xs font-medium text-red-600">{errorCampo}</p>}
          </div>
          <button type="submit" className="btn-primary w-full" disabled={enviando}>
            {enviando ? 'Enviando…' : 'Enviar enlace'}
          </button>
        </form>
      )}
      <Link to="/login" className="block text-center text-sm font-medium text-primary-700 hover:text-primary-800">
        Volver a iniciar sesión
      </Link>
    </div>
  )
}
