import { X } from 'lucide-react'
import { NavLink } from 'react-router-dom'
import type { ItemNavegacion } from '../../utils/roles'
import Marca from './Marca'

/** Agrupa ítems consecutivos del mismo grupo conservando el orden del menú. */
function agrupar(items: ItemNavegacion[]): { grupo: string; items: ItemNavegacion[] }[] {
  const grupos: { grupo: string; items: ItemNavegacion[] }[] = []
  for (const item of items) {
    const ultimo = grupos[grupos.length - 1]
    if (ultimo?.grupo === item.grupo) ultimo.items.push(item)
    else grupos.push({ grupo: item.grupo, items: [item] })
  }
  return grupos
}

/**
 * Barra lateral: fija en escritorio, panel deslizable en móvil. El menú es el
 * mismo componente para los cuatro roles; cambian solo sus ítems.
 */
export default function Sidebar({
  items,
  abierto,
  onCerrar,
}: {
  items: ItemNavegacion[]
  abierto: boolean
  onCerrar: () => void
}) {
  return (
    <aside
      className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-line bg-surface
        transition-transform duration-200 lg:sticky lg:top-0 lg:h-screen lg:translate-x-0
        ${abierto ? 'translate-x-0 shadow-pop' : '-translate-x-full'}`}
    >
      <div className="flex h-16 shrink-0 items-center justify-between gap-2 border-b border-line px-4">
        <Marca />
        <button
          type="button"
          onClick={onCerrar}
          className="rounded-md p-1.5 text-ink-muted hover:bg-surface-subtle hover:text-ink lg:hidden"
          aria-label="Cerrar menú"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4" aria-label="Navegación principal">
        {agrupar(items).map(({ grupo, items: delGrupo }) => (
          <div key={grupo}>
            <p className="mb-1 px-3 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">{grupo}</p>
            <ul className="space-y-0.5">
              {delGrupo.map(({ ruta, etiqueta, icono: Icono }) => (
                <li key={ruta}>
                  <NavLink
                    to={ruta}
                    onClick={onCerrar}
                    className={({ isActive }) =>
                      `group flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                        isActive
                          ? 'bg-primary-50 text-primary-700'
                          : 'text-ink-secondary hover:bg-surface-subtle hover:text-ink'
                      }`
                    }
                  >
                    {({ isActive }) => (
                      <>
                        <Icono
                          className={`h-4 w-4 shrink-0 ${isActive ? 'text-primary-600' : 'text-ink-muted group-hover:text-ink-secondary'}`}
                          aria-hidden="true"
                        />
                        {etiqueta}
                      </>
                    )}
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>
    </aside>
  )
}
