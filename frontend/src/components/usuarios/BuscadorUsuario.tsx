import { useEffect, useId, useState } from 'react'
import { useDebounce } from '../../hooks/useDebounce'
import { usuariosService } from '../../services/usuarios.service'
import type { Usuario } from '../../types/user.types'
import type { RolGestionable } from '../../types/usuario.types'

const MAX_RESULTADOS = 8

interface Props {
  rol: RolGestionable
  etiqueta: string
  /** Usuarios ya vinculados: se muestran deshabilitados */
  excluirIds?: string[]
  onSeleccionar: (usuario: Usuario) => void
}

/**
 * Busca usuarios activos de la institución por nombre, documento o correo
 * (reutiliza /usuarios de la Fase 6) y permite elegir uno de la lista.
 */
export default function BuscadorUsuario({ rol, etiqueta, excluirIds = [], onSeleccionar }: Props) {
  const idInput = useId()
  const idLista = useId()
  const [texto, setTexto] = useState('')
  const consulta = useDebounce(texto.trim())
  const [resultados, setResultados] = useState<Usuario[] | null>(null)
  const [error, setError] = useState(false)

  useEffect(() => {
    if (consulta.length < 2) return
    let cancelado = false
    usuariosService
      .listar({ page: 1, page_size: MAX_RESULTADOS, rol, q: consulta, esta_activo: true })
      .then((r) => {
        if (cancelado) return
        setResultados(r.items)
        setError(false)
      })
      .catch(() => {
        if (!cancelado) setError(true)
      })
    return () => {
      cancelado = true
    }
  }, [consulta, rol])

  const visibles = consulta.length >= 2 ? resultados : null

  return (
    <div className="space-y-2">
      <label htmlFor={idInput} className="block text-sm font-medium text-ink-secondary">
        {etiqueta}
      </label>
      <input
        id={idInput}
        type="search"
        value={texto}
        onChange={(e) => setTexto(e.target.value)}
        placeholder="Escribe al menos 2 letras del nombre, documento o correo…"
        aria-controls={idLista}
        className="w-full rounded-xl bg-surface border border-line px-3.5 py-2.5 text-sm text-ink placeholder-ink-subtle focus:outline-none focus:ring-2 focus:ring-primary-500"
      />
      {error && <p className="text-xs text-red-600">No se pudo buscar usuarios.</p>}
      {visibles && (
        <ul id={idLista} aria-label="Resultados de búsqueda" className="rounded-xl border border-line divide-y divide-line max-h-64 overflow-y-auto">
          {visibles.length === 0 ? (
            <li className="px-3.5 py-2.5 text-sm text-ink-muted">Sin resultados.</li>
          ) : (
            visibles.map((u) => {
              const vinculado = excluirIds.includes(u.id)
              return (
                <li key={u.id} className="flex items-center justify-between gap-3 px-3.5 py-2">
                  <span className="min-w-0">
                    <span className="block text-sm text-ink truncate">
                      {u.apellidos}, {u.nombres}
                    </span>
                    <span className="block text-xs text-ink-muted truncate">
                      {u.email}
                      {u.numero_documento && ` · ${u.numero_documento}`}
                    </span>
                  </span>
                  <button
                    type="button"
                    disabled={vinculado}
                    onClick={() => {
                      onSeleccionar(u)
                      setTexto('')
                    }}
                    className="btn-secondary px-3 py-1 text-xs shrink-0"
                    aria-label={`Seleccionar ${u.nombres} ${u.apellidos}`}
                  >
                    {vinculado ? 'Ya agregado' : 'Agregar'}
                  </button>
                </li>
              )
            })
          )}
        </ul>
      )}
    </div>
  )
}
