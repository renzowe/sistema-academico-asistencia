import StatusBadge from '../ui/StatusBadge'

/** Estado activo/suspendido (instituciones, carreras, usuarios): punto + texto. */
export default function EstadoBadge({ activo, etiquetas = ['Activa', 'Suspendida'] }: {
  activo: boolean
  etiquetas?: [string, string]
}) {
  return (
    <StatusBadge tono={activo ? 'exito' : 'advertencia'} punto>
      {activo ? etiquetas[0] : etiquetas[1]}
    </StatusBadge>
  )
}
