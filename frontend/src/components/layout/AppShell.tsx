import { useEffect, useState } from 'react'
import { Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../../hooks/useAuth'
import { NAVEGACION_POR_ROL } from '../../utils/roles'
import Sidebar from './Sidebar'
import Topbar from './Topbar'

/**
 * Estructura de la aplicación autenticada (los cuatro roles): barra lateral,
 * barra superior y el contenido de la ruta con un ancho máximo cómodo de leer.
 */
export default function AppShell() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const [menuAbierto, setMenuAbierto] = useState(false)
  const [cerrando, setCerrando] = useState(false)

  // En móvil, Escape cierra el menú lateral
  useEffect(() => {
    if (!menuAbierto) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setMenuAbierto(false)
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [menuAbierto])

  // Cada pantalla empieza arriba
  useEffect(() => {
    window.scrollTo?.(0, 0)
  }, [pathname])

  if (!user) return null

  const cerrarSesion = async () => {
    setCerrando(true)
    try {
      await logout()
    } finally {
      navigate('/login', { replace: true })
    }
  }

  return (
    <div className="min-h-screen bg-canvas lg:flex">
      <a
        href="#contenido"
        className="sr-only z-50 rounded-md bg-surface px-3 py-2 text-sm font-medium text-primary-700 shadow-pop focus:not-sr-only focus:fixed focus:left-3 focus:top-3"
      >
        Saltar al contenido
      </a>

      {menuAbierto && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/40 animate-fade-in lg:hidden"
          onClick={() => setMenuAbierto(false)}
          aria-hidden="true"
        />
      )}

      <Sidebar items={NAVEGACION_POR_ROL[user.rol]} abierto={menuAbierto} onCerrar={() => setMenuAbierto(false)} />

      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar user={user} cerrando={cerrando} onAbrirMenu={() => setMenuAbierto(true)} onCerrarSesion={cerrarSesion} />
        <main id="contenido" tabIndex={-1} className="flex-1 px-4 py-6 focus:outline-none sm:px-6 lg:px-8 lg:py-8">
          <div className="mx-auto w-full max-w-7xl">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  )
}
