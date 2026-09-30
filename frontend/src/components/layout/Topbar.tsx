import { Building2, LogOut, Menu, ShieldCheck } from 'lucide-react'
import type { UsuarioMe } from '../../types/auth.types'
import { ETIQUETA_ROL } from '../../utils/roles'

function iniciales(u: UsuarioMe): string {
  return `${u.nombres.trim()[0] ?? ''}${u.apellidos.trim()[0] ?? ''}`.toUpperCase()
}

/**
 * Barra superior: contexto (institución o plataforma) a la izquierda y la
 * persona en sesión con la acción de salir a la derecha.
 */
export default function Topbar({
  user,
  cerrando,
  onAbrirMenu,
  onCerrarSesion,
}: {
  user: UsuarioMe
  cerrando: boolean
  onAbrirMenu: () => void
  onCerrarSesion: () => void
}) {
  const Contexto = user.institucion ? Building2 : ShieldCheck

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-line bg-surface/95 px-4 backdrop-blur-sm sm:px-6">
      <button
        type="button"
        className="-ml-1 rounded-md p-2 text-ink-secondary hover:bg-surface-subtle hover:text-ink lg:hidden"
        onClick={onAbrirMenu}
        aria-label="Abrir menú"
      >
        <Menu className="h-5 w-5" aria-hidden="true" />
      </button>

      <div className="flex min-w-0 items-center gap-2 text-sm" title={user.institucion ? 'Institución' : 'Administración de la plataforma'}>
        <Contexto className="h-4 w-4 shrink-0 text-ink-muted" aria-hidden="true" />
        <span className="truncate font-medium text-ink">{user.institucion?.nombre ?? 'Plataforma'}</span>
      </div>

      <div className="ml-auto flex min-w-0 items-center gap-3">
        <div className="flex min-w-0 items-center gap-2.5" title={user.email}>
          <span
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary-50 text-xs font-semibold text-primary-700 ring-1 ring-primary-100"
            aria-hidden="true"
          >
            {iniciales(user)}
          </span>
          <div className="hidden min-w-0 leading-tight sm:block">
            <p className="truncate text-sm font-medium text-ink">
              {user.nombres} {user.apellidos}
            </p>
            <p className="truncate text-xs text-ink-muted">{ETIQUETA_ROL[user.rol]}</p>
          </div>
        </div>
        <span className="hidden h-6 w-px bg-line sm:block" aria-hidden="true" />
        <button
          type="button"
          onClick={onCerrarSesion}
          disabled={cerrando}
          className="btn-ghost px-2.5 py-1.5"
          aria-label="Cerrar sesión"
        >
          <LogOut className="h-4 w-4" aria-hidden="true" />
          <span className="hidden md:inline">{cerrando ? 'Saliendo…' : 'Cerrar sesión'}</span>
        </button>
      </div>
    </header>
  )
}
