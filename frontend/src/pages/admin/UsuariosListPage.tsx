import { useMemo, useState } from 'react'
import PageHeader from '../../components/ui/PageHeader'
import Tabs from '../../components/ui/Tabs'
import GestionUsuarios from '../../components/usuarios/GestionUsuarios'
import { usuariosService } from '../../services/usuarios.service'
import type { RolGestionable, ServicioGestionUsuarios } from '../../types/usuario.types'
import { ETIQUETA_ROL_GESTIONABLE } from '../../utils/roles'

const PESTANAS: { rol: RolGestionable; etiqueta: string }[] = [
  { rol: 'DOCENTE', etiqueta: 'Docentes' },
  { rol: 'ESTUDIANTE', etiqueta: 'Estudiantes' },
]

/** Docentes y estudiantes de la institución del ADMIN_INSTITUCION en sesión. */
export default function UsuariosListPage() {
  const [rol, setRol] = useState<RolGestionable>('DOCENTE')

  // Adapta /usuarios a la pantalla genérica fijando el rol de la pestaña activa
  const servicio = useMemo<ServicioGestionUsuarios>(
    () => ({
      listar: (filtros) => usuariosService.listar({ ...filtros, rol }),
      crear: (payload) => usuariosService.crear({ ...payload, rol }),
      actualizar: usuariosService.actualizar,
      cambiarEstado: usuariosService.cambiarEstado,
      reenviarInvitacion: usuariosService.reenviarInvitacion,
      enviarRecuperacion: usuariosService.enviarRecuperacion,
    }),
    [rol],
  )

  const pestanaActiva = PESTANAS.find((p) => p.rol === rol)!

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader titulo="Usuarios" descripcion="Docentes y estudiantes de tu institución." />

      <Tabs
        etiqueta="Tipo de usuario"
        pestanas={PESTANAS.map((p) => ({ valor: p.rol, etiqueta: p.etiqueta }))}
        activa={rol}
        onCambiar={setRol}
      />

      <div role="tabpanel" aria-label={pestanaActiva.etiqueta}>
        {/* key: cada pestaña empieza con búsqueda, filtros y página limpios */}
        <GestionUsuarios
          key={rol}
          servicio={servicio}
          etiqueta={ETIQUETA_ROL_GESTIONABLE[rol]}
          etiquetaPlural={pestanaActiva.etiqueta.toLowerCase()}
        />
      </div>
    </div>
  )
}
