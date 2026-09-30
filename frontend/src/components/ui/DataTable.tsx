import type { ReactNode } from 'react'

/**
 * Contenedor de tablas: superficie con borde, desplazamiento horizontal en
 * pantallas angostas, barra superior y pie opcionales. Los estilos de celdas
 * vienen de la clase `.tabla` (src/index.css), así todas las tablas se ven igual.
 */
export default function DataTable({
  caption,
  barra,
  pie,
  children,
  className = '',
}: {
  /** Descripción accesible de la tabla (se lee, no se ve) */
  caption?: string
  barra?: ReactNode
  pie?: ReactNode
  children: ReactNode
  className?: string
}) {
  return (
    <div className={`overflow-hidden rounded-xl border border-line bg-surface shadow-card ${className}`}>
      {barra && <div className="border-b border-line px-4 py-3">{barra}</div>}
      <div className="overflow-x-auto">
        <table className="tabla">
          {caption && <caption className="sr-only">{caption}</caption>}
          {children}
        </table>
      </div>
      {pie}
    </div>
  )
}

/** Fila que ocupa todo el ancho (carga, vacío o error dentro de la tabla). */
export function FilaCompleta({ columnas, children }: { columnas: number; children: ReactNode }) {
  return (
    <tr className="hover:bg-transparent">
      <td colSpan={columnas} className="p-0">
        {children}
      </td>
    </tr>
  )
}
