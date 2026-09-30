import { useEffect, useMemo, useState } from 'react'
import { useParams } from 'react-router-dom'
import EstadoBadge from '../../components/common/EstadoBadge'
import { AlertaError } from '../../components/common/FormField'
import PageHeader from '../../components/ui/PageHeader'
import GestionUsuarios from '../../components/usuarios/GestionUsuarios'
import { administradoresService } from '../../services/administradores.service'
import { mensajeDeError } from '../../services/api'
import { institucionesService } from '../../services/instituciones.service'
import type { InstitucionDetalle } from '../../types/institucion.types'

/** ADMIN_INSTITUCION de una institución, gestionados por el SUPERADMIN. */
export default function AdministradoresPage() {
  const { institucionId = '' } = useParams()
  const [institucion, setInstitucion] = useState<InstitucionDetalle | null>(null)
  const [error, setError] = useState<string | null>(null)

  const servicio = useMemo(() => administradoresService(institucionId), [institucionId])

  useEffect(() => {
    let cancelado = false
    institucionesService
      .obtener(institucionId)
      .then((inst) => {
        if (!cancelado) setInstitucion(inst)
      })
      .catch((e) => {
        if (!cancelado) setError(mensajeDeError(e, 'No se pudo cargar la institución.'))
      })
    return () => {
      cancelado = true
    }
  }, [institucionId])

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        volver={{ to: '/superadmin/instituciones', etiqueta: 'Instituciones' }}
        titulo={`Administradores${institucion ? ` de ${institucion.nombre}` : ''}`}
        meta={institucion && <EstadoBadge activo={institucion.esta_activa} />}
        descripcion="Los administradores gestionan los docentes, estudiantes y la operación académica de su institución."
      />

      <AlertaError mensaje={error} />

      {!error && (
        <GestionUsuarios servicio={servicio} etiqueta="administrador" etiquetaPlural="administradores" />
      )}
    </div>
  )
}
