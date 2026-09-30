import type { ValoresAuditoria } from '../../types/auditoria.types'
import { etiquetaCampo, formatearValor } from '../../utils/auditoria'

/**
 * Comparación "antes vs después" de un evento. Las filas que cambiaron se
 * marcan con texto ("Cambió"), no solo con color; el resto es contexto.
 */
export default function DiferenciasJson({
  antes,
  despues,
}: {
  antes: ValoresAuditoria | null
  despues: ValoresAuditoria | null
}) {
  if (!antes && !despues) return <p className="text-sm text-ink-muted">Este evento no registra valores.</p>

  const campos = [...new Set([...Object.keys(despues ?? {}), ...Object.keys(antes ?? {})])]

  // Alta (sin valores anteriores): una sola columna con lo registrado
  if (!antes) {
    return (
      <table className="w-full text-sm">
        <caption className="text-left text-xs font-semibold text-ink-muted mb-2">Valores registrados</caption>
        <tbody>
          {campos.map((campo) => (
            <tr key={campo}>
              <th scope="row" className="py-1.5 pr-4 text-left font-normal text-ink-muted align-top w-1/3">{etiquetaCampo(campo)}</th>
              <td className="py-1.5"><Valor valor={despues?.[campo]} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    )
  }

  return (
    <table className="w-full text-sm">
      <caption className="text-left text-xs font-semibold text-ink-muted mb-2">Antes y después</caption>
      <thead>
        <tr className="text-xs text-ink-muted">
          <th scope="col" className="py-1.5 pr-4 text-left font-medium w-1/4">Campo</th>
          <th scope="col" className="py-1.5 pr-4 text-left font-medium">Antes</th>
          <th scope="col" className="py-1.5 text-left font-medium">Después</th>
        </tr>
      </thead>
      <tbody>
        {campos.map((campo) => {
          const previo = antes[campo]
          const nuevo = despues?.[campo]
          const cambio = JSON.stringify(previo) !== JSON.stringify(nuevo)
          return (
            <tr key={campo} className={cambio ? 'bg-amber-50' : ''}>
              <th scope="row" className="py-1.5 pr-4 text-left font-normal text-ink-muted align-top">
                {etiquetaCampo(campo)}
                {cambio && <span className="ml-2 text-[11px] font-medium text-amber-700">Cambió</span>}
              </th>
              <td className={`py-1.5 pr-4 align-top ${cambio ? 'text-red-700' : 'text-ink-muted'}`}>
                {cambio && <span className="sr-only">Antes: </span>}
                <Valor valor={previo} />
              </td>
              <td className={`py-1.5 align-top ${cambio ? 'text-emerald-700' : 'text-ink-muted'}`}>
                {cambio && <span className="sr-only">Después: </span>}
                <Valor valor={nuevo} />
              </td>
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}

function Valor({ valor }: { valor: unknown }) {
  const texto = formatearValor(valor)
  if (valor !== null && typeof valor === 'object' && !Array.isArray(valor)) {
    return <pre className="whitespace-pre-wrap break-all text-xs font-mono text-ink-secondary">{texto}</pre>
  }
  return <span className="break-all">{texto}</span>
}
