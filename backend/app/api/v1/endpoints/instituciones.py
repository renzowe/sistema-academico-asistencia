import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, require_roles
from app.models import Usuario
from app.models.enums import RolUsuario
from app.schemas.common import Pagina
from app.schemas.institucion import (
    InstitucionCreate,
    InstitucionesEstadisticas,
    InstitucionResponse,
    InstitucionStatusUpdate,
    InstitucionUpdate,
)
from app.services import institucion_service, token_cuenta_service
from app.services.email import despachar

# Todos los endpoints de este módulo son exclusivos del SUPERADMIN
router = APIRouter(dependencies=[Depends(require_roles(RolUsuario.SUPERADMIN))])


@router.get("", response_model=Pagina[InstitucionResponse], summary="Listar instituciones")
def listar_instituciones(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    q: str | None = Query(None, max_length=100, description="Busca por nombre o slug"),
    esta_activa: bool | None = Query(None, description="Filtra por estado"),
    db: Session = Depends(get_db),
):
    return institucion_service.listar(db, page, page_size, q, esta_activa)


@router.get(
    "/estadisticas",
    response_model=InstitucionesEstadisticas,
    summary="Resumen global de instituciones",
)
def estadisticas_instituciones(db: Session = Depends(get_db)):
    return institucion_service.estadisticas(db)


@router.post(
    "",
    response_model=InstitucionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear institución (y opcionalmente su primer administrador)",
)
def crear_institucion(
    datos: InstitucionCreate,
    tareas: BackgroundTasks,
    db: Session = Depends(get_db),
    actor: Usuario = Depends(get_current_user),
):
    """Si incluye `admin_inicial`, se le envía la invitación para activar su cuenta."""
    institucion, admin = institucion_service.crear(db, datos, actor=actor)
    invitacion = token_cuenta_service.invitar(db, admin, actor) if admin else None
    db.commit()
    despachar(tareas, invitacion)
    return institucion


@router.get("/{institucion_id}", response_model=InstitucionResponse, summary="Obtener institución")
def obtener_institucion(institucion_id: uuid.UUID, db: Session = Depends(get_db)):
    return institucion_service.obtener(db, institucion_id)


@router.put("/{institucion_id}", response_model=InstitucionResponse, summary="Editar institución")
def actualizar_institucion(
    institucion_id: uuid.UUID,
    datos: InstitucionUpdate,
    db: Session = Depends(get_db),
    actor: Usuario = Depends(get_current_user),
):
    institucion = institucion_service.actualizar(db, institucion_id, datos, actor=actor)
    db.commit()
    return institucion


@router.patch(
    "/{institucion_id}/status",
    response_model=InstitucionResponse,
    summary="Activar o suspender institución",
)
def cambiar_estado_institucion(
    institucion_id: uuid.UUID,
    datos: InstitucionStatusUpdate,
    db: Session = Depends(get_db),
    actor: Usuario = Depends(get_current_user),
):
    institucion = institucion_service.cambiar_estado(db, institucion_id, datos.esta_activa, actor=actor)
    db.commit()
    return institucion
