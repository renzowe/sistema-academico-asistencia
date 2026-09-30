import type { Usuario } from '../../types/user.types'
import { invitacionVencida } from '../../utils/cuentas'
import StatusBadge from '../ui/StatusBadge'

/** Estado de activación de la cuenta (solo se muestra si aún no está activada). Texto + color. */
export default function EstadoCuentaBadge({ usuario }: { usuario: Usuario }) {
  if (usuario.estado_cuenta === 'ACTIVADA') return null
  const vencida = invitacionVencida(usuario)
  return (
    <StatusBadge
      tono={vencida ? 'peligro' : 'info'}
      title={vencida ? 'Reenvía la invitación para que pueda activar su cuenta' : 'Aún no usa el enlace de su invitación'}
    >
      {vencida ? 'Invitación vencida' : 'Pendiente de activación'}
    </StatusBadge>
  )
}
