"""
Configuración de la propia institución para el ADMIN_INSTITUCION (matriz de
permisos: "Configuración Institucional: Total"). El tenant sale del usuario en
sesión; el SUPERADMIN la edita desde /instituciones/{id}.
"""
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, require_tenant_roles
from app.models import Institucion, Usuario
from app.models.enums import AccionAuditoria, RolUsuario
from app.schemas.institucion import ConfiguracionInstitucion, ResumenInstitucional
from app.services import audit_service
from app.services.institucion_service import configuracion_de, resumen_institucional
from app.services.tenant_crud import guardar

router = APIRouter(prefix="/institucion")

tenant_admin = require_tenant_roles(RolUsuario.ADMIN_INSTITUCION)


@router.get(
    "/resumen",
    response_model=ResumenInstitucional,
    summary="Conteos del panel de mi institución",
)
def obtener_resumen(
    institucion_id: uuid.UUID = Depends(tenant_admin), db: Session = Depends(get_db)
):
    """Estudiantes/docentes activos, estructura académica y justificaciones pendientes."""
    return resumen_institucional(db, institucion_id)


@router.get(
    "/configuracion",
    response_model=ConfiguracionInstitucion,
    summary="Políticas de asistencia de mi institución",
)
def obtener_configuracion(
    institucion_id: uuid.UUID = Depends(tenant_admin), db: Session = Depends(get_db)
):
    return configuracion_de(db, institucion_id)


@router.put(
    "/configuracion",
    response_model=ConfiguracionInstitucion,
    summary="Actualizar las políticas de asistencia de mi institución",
)
def actualizar_configuracion(
    datos: ConfiguracionInstitucion,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
    actor: Usuario = Depends(get_current_user),
):
    institucion = db.get(Institucion, institucion_id)
    anterior = configuracion_de(db, institucion_id).model_dump()
    institucion.configuracion = datos.model_dump()
    guardar(db, "No se pudo guardar la configuración")
    antes, despues = audit_service.diferencias(anterior, datos.model_dump())
    if despues:
        audit_service.registrar(
            db, AccionAuditoria.CONFIGURACION_ACTUALIZADA, entidad="institucion", entidad_id=institucion_id,
            institucion_id=institucion_id, actor=actor, antes=antes, despues=despues,
        )
    db.commit()
    return configuracion_de(db, institucion_id)
