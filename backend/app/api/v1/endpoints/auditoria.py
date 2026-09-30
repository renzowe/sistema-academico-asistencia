"""
Consulta de la bitácora de auditoría (Fase 14). Solo lectura: no existen
endpoints de edición ni borrado (y la tabla los rechaza con un trigger).
"""
import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_roles
from app.core.exceptions import SolicitudInvalidaError
from app.models import Usuario
from app.models.enums import AccionAuditoria, RolUsuario
from app.schemas.auditoria import AuditoriaResponse
from app.schemas.common import Pagina
from app.services import audit_service

router = APIRouter(prefix="/auditoria")


@router.get("", response_model=Pagina[AuditoriaResponse], summary="Consultar la bitácora de auditoría")
def listar_auditoria(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    desde: date | None = Query(None, description="Fecha inicial (inclusive)"),
    hasta: date | None = Query(None, description="Fecha final (inclusive)"),
    accion: AccionAuditoria | None = Query(None),
    usuario_id: uuid.UUID | None = Query(None, description="Usuario que realizó la acción"),
    q: str | None = Query(None, max_length=100, description="Busca por correo o nombre de quien actuó"),
    institucion_id: uuid.UUID | None = Query(None, description="Solo SUPERADMIN: filtra por institución"),
    solo_plataforma: bool = Query(False, description="Solo SUPERADMIN: eventos sin institución"),
    solicitante: Usuario = Depends(require_roles(RolUsuario.SUPERADMIN, RolUsuario.ADMIN_INSTITUCION)),
    db: Session = Depends(get_db),
):
    """SUPERADMIN: toda la plataforma. ADMIN_INSTITUCION: solo su institución."""
    if desde and hasta and desde > hasta:
        raise SolicitudInvalidaError("La fecha inicial debe ser anterior o igual a la final")
    return audit_service.listar(
        db, solicitante, page, page_size,
        desde=desde, hasta=hasta, accion=accion, usuario_id=usuario_id, q=q,
        institucion_id=institucion_id, solo_plataforma=solo_plataforma,
    )
