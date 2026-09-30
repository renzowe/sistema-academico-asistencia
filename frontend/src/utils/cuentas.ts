import type { Usuario } from '../types/user.types'

/** La invitación pendiente venció (o se anuló): hay que reenviarla. */
export function invitacionVencida(u: Pick<Usuario, 'invitacion_expira_en'>, ahora = new Date()): boolean {
  return !u.invitacion_expira_en || new Date(u.invitacion_expira_en) <= ahora
}
