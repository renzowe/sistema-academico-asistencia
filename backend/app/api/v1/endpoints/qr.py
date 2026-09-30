"""Asistencia mediante código QR dinámico (Fase 10)."""
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, require_tenant_roles
from app.models import Usuario
from app.models.enums import RolUsuario
from app.schemas.qr import MarcarQRRequest, MarcarQRResponse, QRTokenResponse
from app.services import qr_service

router = APIRouter()

# Matriz de permisos: el DOCENTE emite/proyecta; el ESTUDIANTE registra su propia asistencia.
# require_tenant_roles valida el rol y la institución activa; get_current_user reutiliza
# el usuario ya cargado en la misma petición.


@router.get(
    "/sesiones/{sesion_id}/qr-token",
    response_model=QRTokenResponse,
    summary="Token vigente para proyectar el QR (el docente lo refresca periódicamente)",
    dependencies=[Depends(require_tenant_roles(RolUsuario.DOCENTE))],
)
def obtener_qr_token(
    sesion_id: uuid.UUID,
    docente: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    respuesta = qr_service.token_para_docente(db, docente, sesion_id)
    db.commit()
    return respuesta


@router.post(
    "/asistencias/marcar-qr",
    response_model=MarcarQRResponse,
    summary="El estudiante registra su asistencia con el QR escaneado",
    dependencies=[Depends(require_tenant_roles(RolUsuario.ESTUDIANTE))],
)
def marcar_con_qr(
    datos: MarcarQRRequest,
    estudiante: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    respuesta = qr_service.marcar(db, estudiante, datos.token, datos.ubicacion)
    db.commit()
    return respuesta
