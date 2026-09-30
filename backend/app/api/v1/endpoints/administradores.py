"""
Gestión de los ADMIN_INSTITUCION de cada institución (exclusivo del SUPERADMIN).

Rutas anidadas: /instituciones/{institucion_id}/administradores. Reutiliza
usuario_service con el alcance ROLES_SUPERADMIN, así que desde aquí solo se ven
y gestionan administradores de la institución indicada (nunca docentes,
estudiantes ni usuarios de otra institución).
"""
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, require_roles
from app.models import Usuario
from app.models.enums import RolUsuario
from app.schemas.common import Pagina
from app.schemas.institucion import AdministradorCreate
from app.schemas.usuario import MensajeResponse, UsuarioRead, UsuarioStatusUpdate
from app.services import institucion_service, token_cuenta_service, usuario_service
from app.services.email import despachar
from app.services.usuario_service import ROLES_SUPERADMIN as ROLES

router = APIRouter(dependencies=[Depends(require_roles(RolUsuario.SUPERADMIN))])


def institucion_existente(institucion_id: uuid.UUID, db: Session = Depends(get_db)) -> uuid.UUID:
    """404 si la institución de la URL no existe."""
    return institucion_service.asegurar_existe(db, institucion_id).id


@router.get(
    "/{institucion_id}/administradores",
    response_model=Pagina[UsuarioRead],
    summary="Listar administradores de una institución",
)
def listar_administradores(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    q: str | None = Query(None, max_length=100, description="Nombre, correo o documento"),
    esta_activo: bool | None = Query(None),
    institucion_id: uuid.UUID = Depends(institucion_existente),
    db: Session = Depends(get_db),
):
    return usuario_service.listar(
        db, institucion_id, page, page_size, ROLES, q=q, esta_activo=esta_activo
    )


@router.post(
    "/{institucion_id}/administradores",
    response_model=UsuarioRead,
    status_code=status.HTTP_201_CREATED,
    summary="Crear administrador de una institución",
)
def crear_administrador(
    datos: AdministradorCreate,
    tareas: BackgroundTasks,
    institucion_id: uuid.UUID = Depends(institucion_existente),
    db: Session = Depends(get_db),
    actor: Usuario = Depends(get_current_user),
):
    """El administrador queda pendiente de activación y recibe la invitación por correo."""
    usuario = usuario_service.crear(db, institucion_id, datos, RolUsuario.ADMIN_INSTITUCION, ROLES, actor=actor)
    invitacion = token_cuenta_service.invitar(db, usuario, actor)
    db.commit()
    despachar(tareas, invitacion)
    return usuario


@router.patch(
    "/{institucion_id}/administradores/{usuario_id}/status",
    response_model=UsuarioRead,
    summary="Activar o desactivar administrador",
)
def cambiar_estado_administrador(
    usuario_id: uuid.UUID,
    datos: UsuarioStatusUpdate,
    institucion_id: uuid.UUID = Depends(institucion_existente),
    db: Session = Depends(get_db),
    actor: Usuario = Depends(get_current_user),
):
    usuario = usuario_service.cambiar_estado(
        db, institucion_id, usuario_id, datos.esta_activo, ROLES, actor=actor
    )
    db.commit()
    return usuario


@router.post(
    "/{institucion_id}/administradores/{usuario_id}/invitacion",
    response_model=MensajeResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Reenviar la invitación de un administrador",
)
def reenviar_invitacion_administrador(
    usuario_id: uuid.UUID,
    tareas: BackgroundTasks,
    institucion_id: uuid.UUID = Depends(institucion_existente),
    db: Session = Depends(get_db),
    actor: Usuario = Depends(get_current_user),
):
    usuario = usuario_service.obtener(db, institucion_id, usuario_id, ROLES)
    invitacion = token_cuenta_service.invitar(db, usuario, actor, reenvio=True)
    db.commit()
    despachar(tareas, invitacion)
    return MensajeResponse(detail=f"Invitación reenviada a {usuario.email}")


@router.post(
    "/{institucion_id}/administradores/{usuario_id}/recuperacion",
    response_model=MensajeResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Enviar enlace de restablecimiento a un administrador",
)
def enviar_recuperacion_administrador(
    usuario_id: uuid.UUID,
    tareas: BackgroundTasks,
    institucion_id: uuid.UUID = Depends(institucion_existente),
    db: Session = Depends(get_db),
    actor: Usuario = Depends(get_current_user),
):
    usuario = usuario_service.obtener(db, institucion_id, usuario_id, ROLES)
    enlace = token_cuenta_service.enviar_recuperacion(db, usuario, actor)
    db.commit()
    despachar(tareas, enlace)
    return MensajeResponse(detail=f"Enlace de restablecimiento enviado a {usuario.email}")
