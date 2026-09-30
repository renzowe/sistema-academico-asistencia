import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_tenant, get_current_user, get_db, require_roles
from app.models import Usuario
from app.models.enums import RolUsuario
from app.schemas.common import Pagina
from app.schemas.usuario import (
    RolGestionable,
    MensajeResponse,
    UsuarioCreate,
    UsuarioRead,
    UsuarioStatusUpdate,
    UsuarioUpdate,
)
from app.services import token_cuenta_service, usuario_service
from app.services.email import despachar
from app.services.usuario_service import ROLES_ADMIN_INSTITUCION as ROLES

# Exclusivo del ADMIN_INSTITUCION; el tenant sale del usuario en sesión, nunca del cliente
router = APIRouter(dependencies=[Depends(require_roles(RolUsuario.ADMIN_INSTITUCION))])


@router.get("", response_model=Pagina[UsuarioRead], summary="Listar usuarios de la institución")
def listar_usuarios(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    rol: RolGestionable | None = Query(None, description="DOCENTE o ESTUDIANTE"),
    q: str | None = Query(None, max_length=100, description="Nombre, correo o documento"),
    esta_activo: bool | None = Query(None),
    institucion_id: uuid.UUID = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    return usuario_service.listar(
        db, institucion_id, page, page_size, ROLES, RolUsuario(rol) if rol else None, q, esta_activo
    )


@router.post(
    "", response_model=UsuarioRead, status_code=status.HTTP_201_CREATED, summary="Crear usuario"
)
def crear_usuario(
    datos: UsuarioCreate,
    tareas: BackgroundTasks,
    institucion_id: uuid.UUID = Depends(get_current_tenant),
    db: Session = Depends(get_db),
    actor: Usuario = Depends(get_current_user),
):
    """El usuario queda pendiente de activación y recibe la invitación por correo."""
    usuario = usuario_service.crear(db, institucion_id, datos, RolUsuario(datos.rol), ROLES, actor=actor)
    invitacion = token_cuenta_service.invitar(db, usuario, actor)
    db.commit()
    despachar(tareas, invitacion)
    return usuario


@router.get("/{usuario_id}", response_model=UsuarioRead, summary="Obtener usuario")
def obtener_usuario(
    usuario_id: uuid.UUID,
    institucion_id: uuid.UUID = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    return usuario_service.obtener(db, institucion_id, usuario_id, ROLES)


@router.put("/{usuario_id}", response_model=UsuarioRead, summary="Editar datos personales")
def actualizar_usuario(
    usuario_id: uuid.UUID,
    datos: UsuarioUpdate,
    institucion_id: uuid.UUID = Depends(get_current_tenant),
    db: Session = Depends(get_db),
    actor: Usuario = Depends(get_current_user),
):
    usuario = usuario_service.actualizar(db, institucion_id, usuario_id, datos, ROLES, actor=actor)
    db.commit()
    return usuario


@router.patch(
    "/{usuario_id}/status", response_model=UsuarioRead, summary="Habilitar o inhabilitar usuario"
)
def cambiar_estado_usuario(
    usuario_id: uuid.UUID,
    datos: UsuarioStatusUpdate,
    institucion_id: uuid.UUID = Depends(get_current_tenant),
    db: Session = Depends(get_db),
    actor: Usuario = Depends(get_current_user),
):
    usuario = usuario_service.cambiar_estado(
        db, institucion_id, usuario_id, datos.esta_activo, ROLES, actor=actor
    )
    db.commit()
    return usuario


@router.post(
    "/{usuario_id}/invitacion",
    response_model=MensajeResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Reenviar la invitación de activación",
)
def reenviar_invitacion(
    usuario_id: uuid.UUID,
    tareas: BackgroundTasks,
    institucion_id: uuid.UUID = Depends(get_current_tenant),
    db: Session = Depends(get_db),
    actor: Usuario = Depends(get_current_user),
):
    """Solo cuentas pendientes. Invalida el enlace anterior."""
    usuario = usuario_service.obtener(db, institucion_id, usuario_id, ROLES)
    invitacion = token_cuenta_service.invitar(db, usuario, actor, reenvio=True)
    db.commit()
    despachar(tareas, invitacion)
    return MensajeResponse(detail=f"Invitación reenviada a {usuario.email}")


@router.post(
    "/{usuario_id}/recuperacion",
    response_model=MensajeResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Enviar enlace de restablecimiento de contraseña",
)
def enviar_recuperacion(
    usuario_id: uuid.UUID,
    tareas: BackgroundTasks,
    institucion_id: uuid.UUID = Depends(get_current_tenant),
    db: Session = Depends(get_db),
    actor: Usuario = Depends(get_current_user),
):
    """Solo cuentas activadas. El administrador nunca conoce la nueva contraseña."""
    usuario = usuario_service.obtener(db, institucion_id, usuario_id, ROLES)
    enlace = token_cuenta_service.enviar_recuperacion(db, usuario, actor)
    db.commit()
    despachar(tareas, enlace)
    return MensajeResponse(detail=f"Enlace de restablecimiento enviado a {usuario.email}")
