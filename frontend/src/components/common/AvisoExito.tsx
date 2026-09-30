import Alert from '../ui/Alert'

/** Mensaje de confirmación descartable tras una acción exitosa. */
export default function AvisoExito({ mensaje, onCerrar }: { mensaje: string | null; onCerrar: () => void }) {
  if (!mensaje) return null
  return (
    <Alert tono="exito" onCerrar={onCerrar}>
      {mensaje}
    </Alert>
  )
}
