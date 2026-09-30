"""
Vínculos de una sección (Fase 8): docentes asignados, matrículas y horarios.

Gestión: ADMIN_INSTITUCION. Consulta de estudiantes y horarios: además, el
DOCENTE asignado a la sección (a un docente no asignado se le responde 404).
"""
import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, require_tenant_roles
from app.core.exceptions import NotFoundError
from app.models import Usuario
from app.models.enums import EstadoMatricula, RolUsuario
from app.schemas.vinculos import (
    AsignacionDocenteCreate,
    AsignacionDocenteResponse,
    HorarioCreate,
    HorarioResponse,
    HorarioUpdate,
    MatriculaCreate,
    MatriculaResponse,
)
from app.services import seccion_service, vinculo_service

router = APIRouter()

tenant_admin = require_tenant_roles(RolUsuario.ADMIN_INSTITUCION)
tenant_admin_o_docente = require_tenant_roles(RolUsuario.ADMIN_INSTITUCION, RolUsuario.DOCENTE)


def _verificar_acceso_lectura(
    db: Session, usuario: Usuario, institucion_id: uuid.UUID, seccion_id: uuid.UUID
) -> None:
    """El docente solo consulta secciones donde está asignado."""
    if usuario.rol == RolUsuario.DOCENTE:
        seccion_service.obtener_entidad(db, institucion_id, seccion_id)
        if not vinculo_service.docente_asignado(db, seccion_id, usuario.id):
            raise NotFoundError(seccion_service.NO_ENCONTRADA)


# --- Docentes asignados -----------------------------------------------------

@router.get(
    "/secciones/{seccion_id}/docentes",
    response_model=list[AsignacionDocenteResponse],
    summary="Docentes asignados a la sección",
)
def listar_docentes(
    seccion_id: uuid.UUID,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    return vinculo_service.listar_docentes(db, institucion_id, seccion_id)


@router.post(
    "/secciones/{seccion_id}/docentes",
    response_model=AsignacionDocenteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Asignar docente (titular o auxiliar)",
)
def asignar_docente(
    seccion_id: uuid.UUID,
    datos: AsignacionDocenteCreate,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    asignacion = vinculo_service.asignar_docente(db, institucion_id, seccion_id, datos)
    db.commit()
    return asignacion


@router.delete(
    "/secciones/{seccion_id}/docentes/{docente_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Quitar docente de la sección",
)
def quitar_docente(
    seccion_id: uuid.UUID,
    docente_id: uuid.UUID,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    vinculo_service.quitar_docente(db, institucion_id, seccion_id, docente_id)
    db.commit()


# --- Matrículas -------------------------------------------------------------

@router.get(
    "/secciones/{seccion_id}/estudiantes",
    response_model=list[MatriculaResponse],
    summary="Estudiantes matriculados en la sección",
)
def listar_estudiantes(
    seccion_id: uuid.UUID,
    incluir_retirados: bool = Query(False, description="Incluye las matrículas retiradas"),
    usuario: Usuario = Depends(get_current_user),
    institucion_id: uuid.UUID = Depends(tenant_admin_o_docente),
    db: Session = Depends(get_db),
):
    _verificar_acceso_lectura(db, usuario, institucion_id, seccion_id)
    estado = None if incluir_retirados else EstadoMatricula.MATRICULADO
    return vinculo_service.listar_matriculas(db, institucion_id, seccion_id, estado)


@router.post(
    "/secciones/{seccion_id}/matriculas",
    response_model=MatriculaResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Matricular estudiante",
)
def matricular(
    seccion_id: uuid.UUID,
    datos: MatriculaCreate,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    matricula = vinculo_service.matricular(db, institucion_id, seccion_id, datos.estudiante_id)
    db.commit()
    return matricula


@router.delete(
    "/matriculas/{matricula_id}",
    response_model=MatriculaResponse,
    summary="Retirar estudiante (la matrícula queda como RETIRADO)",
)
def retirar(
    matricula_id: uuid.UUID,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    matricula = vinculo_service.retirar(db, institucion_id, matricula_id)
    db.commit()
    return matricula


# --- Horarios ---------------------------------------------------------------

@router.get(
    "/secciones/{seccion_id}/horarios",
    response_model=list[HorarioResponse],
    summary="Horarios semanales de la sección",
)
def listar_horarios(
    seccion_id: uuid.UUID,
    usuario: Usuario = Depends(get_current_user),
    institucion_id: uuid.UUID = Depends(tenant_admin_o_docente),
    db: Session = Depends(get_db),
):
    _verificar_acceso_lectura(db, usuario, institucion_id, seccion_id)
    return vinculo_service.listar_horarios(db, institucion_id, seccion_id)


@router.post(
    "/secciones/{seccion_id}/horarios",
    response_model=HorarioResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar bloque horario",
)
def crear_horario(
    seccion_id: uuid.UUID,
    datos: HorarioCreate,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    horario = vinculo_service.crear_horario(db, institucion_id, seccion_id, datos)
    db.commit()
    return horario


@router.put("/horarios/{horario_id}", response_model=HorarioResponse, summary="Editar bloque horario")
def actualizar_horario(
    horario_id: uuid.UUID,
    datos: HorarioUpdate,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    horario = vinculo_service.actualizar_horario(db, institucion_id, horario_id, datos)
    db.commit()
    return horario


@router.delete("/horarios/{horario_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Eliminar bloque horario")
def eliminar_horario(
    horario_id: uuid.UUID,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    vinculo_service.eliminar_horario(db, institucion_id, horario_id)
    db.commit()
