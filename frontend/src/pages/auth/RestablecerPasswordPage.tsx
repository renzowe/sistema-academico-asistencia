import { Link } from 'react-router-dom'
import FlujoEnlaceCuenta from '../../components/auth/FlujoEnlaceCuenta'
import { authService } from '../../services/auth.service'

/** /restablecer-password#token=… — define una nueva contraseña (cierra las sesiones abiertas). */
export default function RestablecerPasswordPage() {
  return (
    <FlujoEnlaceCuenta
      tipo="RECUPERACION"
      titulo="Restablece tu contraseña"
      textoBoton="Guardar nueva contraseña"
      ayudaEnlaceInvalido={
        <>
          Los enlaces de recuperación vencen pronto y sirven una sola vez.{' '}
          <Link to="/olvide-password" className="text-primary-700 hover:text-primary-800">Solicita uno nuevo</Link>.
        </>
      }
      enviar={authService.restablecerPassword}
    />
  )
}
