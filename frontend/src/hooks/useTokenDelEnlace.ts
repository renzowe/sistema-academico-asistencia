import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

/**
 * Lee el token de un enlace de correo (…/activar-cuenta#token=XYZ) y lo quita
 * de la barra de direcciones: así no queda en el historial ni en capturas.
 * Viaja en el fragmento (#) para que nunca llegue a logs de servidores ni al
 * Referer; la página lo envía al backend en el cuerpo de un POST.
 */
export function useTokenDelEnlace(): string | null {
  const location = useLocation()
  const navigate = useNavigate()
  const [token] = useState(() => new URLSearchParams(location.hash.replace(/^#/, '')).get('token'))

  useEffect(() => {
    if (location.hash) navigate(location.pathname, { replace: true })
  }, [location.hash, location.pathname, navigate])

  return token
}
