import axios from 'axios'
import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useTokenDelEnlace } from '../../hooks/useTokenDelEnlace'
import { mensajeDeError } from '../../services/api'
import { authService } from '../../services/auth.service'
import type { EnlaceInfo } from '../../types/auth.types'
import Alert from '../ui/Alert'
import { LoadingState } from '../ui/States'
import NuevaPasswordForm from './NuevaPasswordForm'

interface Config {
  tipo: EnlaceInfo['tipo']
  titulo: string
  textoBoton: string
  /** Qué hacer si el enlace no sirve (reenvío por el admin o nueva solicitud) */
  ayudaEnlaceInvalido: React.ReactNode
  enviar: (token: string, password: string) => Promise<string>
}

type Estado =
  | { fase: 'verificando' }
  | { fase: 'invalido'; detalle?: string }
  | { fase: 'formulario'; info: EnlaceInfo }

const formatoFecha = new Intl.DateTimeFormat('es-PE', { dateStyle: 'medium', timeStyle: 'short' })

/**
 * Página pública abierta desde un correo: valida el enlace (sin consumirlo),
 * pide la nueva contraseña y, al terminar, lleva al login con un aviso.
 */
export default function FlujoEnlaceCuenta({ tipo, titulo, textoBoton, ayudaEnlaceInvalido, enviar }: Config) {
  const token = useTokenDelEnlace()
  const navigate = useNavigate()
  const [estado, setEstado] = useState<Estado>(token ? { fase: 'verificando' } : { fase: 'invalido' })
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!token) return
    let cancelado = false
    authService
      .verificarToken(token)
      .then((info) => {
        if (cancelado) return
        // Un enlace de recuperación abierto en la página de activación (o al revés) no sirve
        setEstado(info.tipo === tipo ? { fase: 'formulario', info } : { fase: 'invalido' })
      })
      .catch((e) => {
        if (cancelado) return
        // 429: demasiados intentos; el resto: enlace inválido, usado o vencido
        const limitado = axios.isAxiosError(e) && e.response?.status === 429
        setEstado({ fase: 'invalido', detalle: limitado ? mensajeDeError(e) : undefined })
      })
    return () => {
      cancelado = true
    }
  }, [token, tipo])

  const onEnviar = async (password: string) => {
    setError(null)
    try {
      const aviso = await enviar(token!, password)
      navigate('/login', { replace: true, state: { aviso } })
    } catch (e) {
      if (axios.isAxiosError(e) && e.response?.status === 400) setEstado({ fase: 'invalido' })
      else setError(mensajeDeError(e, 'No se pudo guardar la contraseña. Intenta nuevamente.'))
    }
  }

  return (
    <div className="card space-y-5 p-6 shadow-pop sm:p-8">
      <h2 className="text-lg font-semibold text-ink">{titulo}</h2>

      {estado.fase === 'verificando' && <LoadingState compacto mensaje="Verificando el enlace…" />}

      {estado.fase === 'invalido' && (
        <div className="space-y-4">
          <Alert tono="peligro">{estado.detalle ?? 'Este enlace no es válido, ya fue utilizado o venció.'}</Alert>
          <p className="text-sm text-ink-muted">{ayudaEnlaceInvalido}</p>
          <Link to="/login" className="btn-secondary w-full">Ir a iniciar sesión</Link>
        </div>
      )}

      {estado.fase === 'formulario' && (
        <>
          <p className="text-sm text-ink-secondary">
            Hola, <strong className="text-ink">{estado.info.nombres}</strong>. Define la contraseña para{' '}
            <span className="text-ink">{estado.info.email}</span>
            {estado.info.institucion && <> en <span className="text-ink">{estado.info.institucion}</span></>}.
          </p>
          <p className="text-xs text-ink-muted">
            Este enlace vence el {formatoFecha.format(new Date(estado.info.expira_en))} y solo puede usarse una vez.
          </p>
          <NuevaPasswordForm textoBoton={textoBoton} error={error} onEnviar={onEnviar} />
        </>
      )}
    </div>
  )
}
