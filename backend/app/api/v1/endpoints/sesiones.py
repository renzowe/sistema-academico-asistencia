"""
Sesiones de clase y registro manual de asistencia (Fase 9).

Acceso: DOCENTE asignado a la sección o ADMIN_INSTITUCION de la institución.
A quien no tiene acceso a la sección se le responde 404 (no se revela).
"""
import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, require_tenant_roles
from app.models import Usuario
from app.models.enums import EstadoSesion, RolUsuario
from app.schemas.asistencia import ListaAsistencia, MarcaAsistencia, MarcaMasiva, SesionCreate, SesionResponse
from app.services import asistencia_service

# Valida rol (ADMIN_INSTITUCION o DOCENTE) y que el usuario pertenezca a una institución activa
router = APIRouter(
    dependencies=[Depends(require_tenant_roles(RolUsuario.ADMIN_INSTITUCION, RolUsuario.DOCENTE))]
)


@router.post(
    "/secciones/{seccion_id}/sesiones",
    response_model=SesionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Abrir sesión de clase (precarga la lista de matriculados)",
)
def abrir_sesion(
    seccion_id: uuid.UUID,
    datos: SesionCreate | None = None,
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sesion = asistencia_service.abrir(db, usuario, seccion_id, datos)
    db.commit()
    return sesion


@router.get(
    "/secciones/{seccion_id}/sesiones",
    response_model=list[SesionResponse],
    summary="Sesiones de la sección (más reciente primero)",
)
def listar_sesiones(
    seccion_id: uuid.UUID,
    estado: EstadoSesion | None = Query(None),
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return asistencia_service.listar(db, usuario, seccion_id, estado)


@router.get("/sesiones/{sesion_id}", response_model=SesionResponse, summary="Obtener sesión")
def obtener_sesion(
    sesion_id: uuid.UUID,
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return asistencia_service.obtener(db, usuario, sesion_id)


@router.patch("/sesiones/{sesion_id}/cerrar", response_model=SesionResponse, summary="Cerrar sesión")
def cerrar_sesion(
    sesion_id: uuid.UUID,
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sesion = asistencia_service.cerrar(db, usuario, sesion_id)
    db.commit()
    return sesion


@router.get(
    "/sesiones/{sesion_id}/asistencias",
    response_model=ListaAsistencia,
    summary="Lista de estudiantes matriculados con su estado en la sesión",
)
def listar_asistencias(
    sesion_id: uuid.UUID,
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return asistencia_service.lista(db, usuario, sesion_id)


@router.post(
    "/sesiones/{sesion_id}/asistencias/manual",
    response_model=ListaAsistencia,
    summary="Registrar o actualizar la asistencia de un estudiante",
)
def marcar_asistencia(
    sesion_id: uuid.UUID,
    datos: MarcaAsistencia,
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resultado = asistencia_service.marcar(db, usuario, sesion_id, [datos])
    db.commit()
    return resultado


@router.post(
    "/sesiones/{sesion_id}/asistencias/masivo",
    response_model=ListaAsistencia,
    summary="Guardar la lista completa (todo o nada)",
)
def marcar_masivo(
    sesion_id: uuid.UUID,
    datos: MarcaMasiva,
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resultado = asistencia_service.marcar(db, usuario, sesion_id, datos.registros)
    db.commit()
    return resultado
