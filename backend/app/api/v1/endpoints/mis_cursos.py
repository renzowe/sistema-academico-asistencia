"""Consultas propias: el docente ve sus secciones asignadas; el estudiante, sus matrículas."""
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_tenant, get_db, require_roles
from app.models import Usuario
from app.models.enums import RolUsuario
from app.schemas.vinculos import MisCursosDocente, MisCursosEstudiante
from app.services import mis_cursos_service

router = APIRouter()

PERIODO_QUERY = Query(None, description="Por defecto, el periodo vigente de la institución")


@router.get(
    "/docentes/mis-cursos",
    response_model=MisCursosDocente,
    summary="Secciones asignadas al docente en sesión",
)
def mis_cursos_docente(
    periodo_id: uuid.UUID | None = PERIODO_QUERY,
    usuario: Usuario = Depends(require_roles(RolUsuario.DOCENTE)),
    db: Session = Depends(get_db),
):
    return mis_cursos_service.del_docente(db, get_current_tenant(usuario), usuario.id, periodo_id)


@router.get(
    "/estudiantes/mis-cursos",
    response_model=MisCursosEstudiante,
    summary="Cursos y horario del estudiante en sesión",
)
def mis_cursos_estudiante(
    periodo_id: uuid.UUID | None = PERIODO_QUERY,
    usuario: Usuario = Depends(require_roles(RolUsuario.ESTUDIANTE)),
    db: Session = Depends(get_db),
):
    return mis_cursos_service.del_estudiante(db, get_current_tenant(usuario), usuario.id, periodo_id)
