"""Justificaciones de inasistencias (Fase 12)."""
import uuid
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, require_tenant_roles
from app.core.config import settings
from app.core.exceptions import SolicitudInvalidaError
from app.models import Usuario
from app.models.enums import EstadoJustificacion, RolUsuario
from app.schemas.common import Pagina
from app.schemas.justificacion import (
    MOTIVO_MAX,
    MOTIVO_MIN,
    JustificacionResponse,
    MisAsistencias,
    ResolverJustificacion,
)
from app.services import justificacion_service
from app.services.justificacion_service import Comprobante

router = APIRouter()

# require_tenant_roles valida rol e institución activa; get_current_user reutiliza el usuario
solo_estudiante = [Depends(require_tenant_roles(RolUsuario.ESTUDIANTE))]
revisores = [Depends(require_tenant_roles(RolUsuario.ADMIN_INSTITUCION, RolUsuario.DOCENTE))]


@router.post(
    "/asistencias/{asistencia_id}/justificar",
    response_model=JustificacionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="El estudiante solicita justificar una inasistencia o tardanza",
    dependencies=solo_estudiante,
)
def justificar(
    asistencia_id: uuid.UUID,
    motivo: str = Form(..., min_length=MOTIVO_MIN, max_length=MOTIVO_MAX),
    archivo: UploadFile | None = File(None, description="PDF o imagen JPG/PNG/WEBP"),
    estudiante: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    motivo = motivo.strip()
    if len(motivo) < MOTIVO_MIN:
        raise SolicitudInvalidaError(f"Describa el motivo con al menos {MOTIVO_MIN} caracteres")
    comprobante = None
    if archivo is not None and archivo.filename:
        # Se lee como máximo el límite + 1 byte: basta para detectar el exceso sin cargar archivos enormes
        contenido = archivo.file.read(settings.JUSTIFICACION_MAX_MB * 1024 * 1024 + 1)
        comprobante = Comprobante(contenido=contenido, nombre=archivo.filename)
    respuesta = justificacion_service.solicitar(db, estudiante, asistencia_id, motivo, comprobante)
    db.commit()
    return respuesta


@router.get(
    "/justificaciones/mis-solicitudes",
    response_model=list[JustificacionResponse],
    summary="Justificaciones del estudiante y su estado",
    dependencies=solo_estudiante,
)
def mis_solicitudes(estudiante: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    return justificacion_service.mis_solicitudes(db, estudiante)


@router.get(
    "/estudiantes/mis-asistencias",
    response_model=MisAsistencias,
    summary="Historial de asistencia del estudiante (clases cerradas del periodo)",
    dependencies=solo_estudiante,
)
def mis_asistencias(
    periodo_id: uuid.UUID | None = Query(None, description="Por defecto, el periodo vigente"),
    estudiante: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return justificacion_service.mis_asistencias(db, estudiante, periodo_id)


@router.get(
    "/justificaciones/pendientes",
    response_model=Pagina[JustificacionResponse],
    summary="Bandeja de revisión (docente: sus secciones; admin: la institución)",
    dependencies=revisores,
)
def bandeja(
    estado: EstadoJustificacion | None = Query(
        EstadoJustificacion.PENDIENTE, description="Por defecto, solo pendientes"
    ),
    todas: bool = Query(False, description="Ignora el filtro de estado"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return justificacion_service.bandeja(db, usuario, None if todas else estado, page, page_size)


@router.patch(
    "/justificaciones/{justificacion_id}/resolver",
    response_model=JustificacionResponse,
    summary="Aprobar o rechazar (rechazar exige comentario)",
    dependencies=revisores,
)
def resolver(
    justificacion_id: uuid.UUID,
    datos: ResolverJustificacion,
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    respuesta = justificacion_service.resolver(db, usuario, justificacion_id, datos)
    db.commit()
    return respuesta


@router.get(
    "/justificaciones/{justificacion_id}/documento",
    summary="Descargar el comprobante (dueño, admin o docente de la sección)",
    dependencies=[
        Depends(require_tenant_roles(RolUsuario.ESTUDIANTE, RolUsuario.DOCENTE, RolUsuario.ADMIN_INSTITUCION))
    ],
    response_class=Response,
)
def descargar_documento(
    justificacion_id: uuid.UUID,
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = justificacion_service.documento(db, usuario, justificacion_id)
    return Response(
        content=doc.contenido,
        media_type=doc.tipo_mime,
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(doc.nombre)}",
            # Datos personales (p. ej. certificados médicos): sin caché y sin reinterpretar el tipo
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
