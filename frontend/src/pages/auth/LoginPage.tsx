import axios from 'axios'
import { Eye, EyeOff, LogIn } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate, type Location } from 'react-router-dom'
import Alert from '../../components/ui/Alert'
import { useAuth } from '../../hooks/useAuth'
import { mensajeDeError } from '../../services/api'
import { claseInput } from '../../utils/estilos'
import { RUTA_INICIO_POR_ROL } from '../../utils/roles'

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

interface ErroresFormulario {
  email?: string
  password?: string
}

function validar(email: string, password: string): ErroresFormulario {
  const errores: ErroresFormulario = {}
  if (!email.trim()) errores.email = 'Ingresa tu correo electrónico.'
  else if (!EMAIL_REGEX.test(email.trim())) errores.email = 'Ingresa un correo electrónico válido.'
  if (!password) errores.password = 'Ingresa tu contraseña.'
  return errores
}

function mensajeLogin(error: unknown): string {
  if (axios.isAxiosError(error) && error.response?.status === 401) {
    return 'Correo o contraseña incorrectos.'
  }
  if (axios.isAxiosError(error) && error.response?.status === 422) {
    return 'Revisa los datos ingresados.'
  }
  return mensajeDeError(error, 'No se pudo iniciar sesión. Intenta nuevamente.')
}

export default function LoginPage() {
  const { status, user, cierreExplicito, login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  // La ruta previa solo se respeta si un usuario sin sesión intentó entrar a
  // una ruta protegida; tras un logout explícito se va al inicio del rol.
  const estado = location.state as { from?: Location; aviso?: string } | null
  const desde = cierreExplicito ? undefined : estado?.from?.pathname
  // Mensaje al volver de activar la cuenta o restablecer la contraseña
  const aviso = estado?.aviso

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [mostrarPassword, setMostrarPassword] = useState(false)
  const [errores, setErrores] = useState<ErroresFormulario>({})
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null)
  const [enviando, setEnviando] = useState(false)

  // Con sesión activa no tiene sentido mostrar el login
  if (status === 'authenticated' && user && !enviando) {
    return <Navigate to={RUTA_INICIO_POR_ROL[user.rol]} replace />
  }

  const onSubmit = async (evento: FormEvent) => {
    evento.preventDefault()
    const nuevosErrores = validar(email, password)
    setErrores(nuevosErrores)
    setErrorGeneral(null)
    if (Object.keys(nuevosErrores).length > 0) return

    setEnviando(true)
    try {
      const perfil = await login(email.trim(), password)
      navigate(desde ?? RUTA_INICIO_POR_ROL[perfil.rol], { replace: true })
    } catch (error) {
      setErrorGeneral(mensajeLogin(error))
      setEnviando(false)
    }
  }

  return (
    <form onSubmit={onSubmit} noValidate className="card space-y-5 p-6 shadow-pop sm:p-8" aria-label="Iniciar sesión">
      <div>
        <h2 className="text-lg font-semibold text-ink">Iniciar sesión</h2>
        <p className="mt-1 text-sm text-ink-muted">Ingresa con la cuenta que te asignó tu institución.</p>
      </div>

      {aviso && !errorGeneral && <Alert tono="exito">{aviso}</Alert>}
      {errorGeneral && <Alert tono="peligro">{errorGeneral}</Alert>}

      <div className="space-y-1.5">
        <label htmlFor="email" className="block text-sm font-medium text-ink-secondary">
          Correo electrónico
        </label>
        <input
          id="email"
          type="email"
          autoComplete="email"
          autoFocus
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          className={claseInput(Boolean(errores.email))}
          placeholder="usuario@institucion.edu"
          aria-invalid={Boolean(errores.email)}
          aria-describedby={errores.email ? 'email-error' : undefined}
        />
        {errores.email && (
          <p id="email-error" className="text-xs font-medium text-red-600">
            {errores.email}
          </p>
        )}
      </div>

      <div className="space-y-1.5">
        <label htmlFor="password" className="block text-sm font-medium text-ink-secondary">
          Contraseña
        </label>
        <div className="relative">
          <input
            id="password"
            type={mostrarPassword ? 'text' : 'password'}
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className={`${claseInput(Boolean(errores.password))} pr-11`}
            aria-invalid={Boolean(errores.password)}
            aria-describedby={errores.password ? 'password-error' : undefined}
          />
          <button
            type="button"
            onClick={() => setMostrarPassword((v) => !v)}
            className="absolute inset-y-0 right-0 flex items-center rounded-r-lg px-3 text-ink-muted transition-colors hover:text-ink"
            aria-label={mostrarPassword ? 'Ocultar contraseña' : 'Mostrar contraseña'}
            aria-pressed={mostrarPassword}
          >
            {mostrarPassword ? <EyeOff className="h-4 w-4" aria-hidden="true" /> : <Eye className="h-4 w-4" aria-hidden="true" />}
          </button>
        </div>
        {errores.password && (
          <p id="password-error" className="text-xs font-medium text-red-600">
            {errores.password}
          </p>
        )}
        <div className="text-right">
          <Link to="/olvide-password" className="text-xs font-medium text-primary-700 hover:text-primary-800">
            ¿Olvidaste tu contraseña?
          </Link>
        </div>
      </div>

      <button type="submit" disabled={enviando} className="btn-primary w-full py-2.5">
        <LogIn className="h-4 w-4" aria-hidden="true" />
        {enviando ? 'Ingresando…' : 'Ingresar'}
      </button>
    </form>
  )
}
