import FlujoEnlaceCuenta from '../../components/auth/FlujoEnlaceCuenta'
import { authService } from '../../services/auth.service'

/** /activar-cuenta#token=… — el usuario invitado define su contraseña. */
export default function ActivarCuentaPage() {
  return (
    <FlujoEnlaceCuenta
      tipo="INVITACION"
      titulo="Activa tu cuenta"
      textoBoton="Activar mi cuenta"
      ayudaEnlaceInvalido="Pide al administrador de tu institución que te reenvíe la invitación. Si ya activaste tu cuenta, inicia sesión."
      enviar={authService.activarCuenta}
    />
  )
}
