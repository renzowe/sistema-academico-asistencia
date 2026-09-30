import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_tenant_roles
from app.models.enums import RolUsuario
from app.schemas.academico import CursoCreate, CursoResponse, CursoUpdate
from app.schemas.common import Pagina
from app.services import curso_service

router = APIRouter()

# Matriz de permisos: ADMIN_INSTITUCION gestiona; DOCENTE solo lectura
tenant_admin = require_tenant_roles(RolUsuario.ADMIN_INSTITUCION)
tenant_lectura = require_tenant_roles(RolUsuario.ADMIN_INSTITUCION, RolUsuario.DOCENTE)


@router.get("", response_model=Pagina[CursoResponse], summary="Listar cursos")
def listar_cursos(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    carrera_id: uuid.UUID | None = Query(None, description="Filtra por carrera"),
    q: str | None = Query(None, max_length=100, description="Código o nombre"),
    institucion_id: uuid.UUID = Depends(tenant_lectura),
    db: Session = Depends(get_db),
):
    return curso_service.listar(db, institucion_id, page, page_size, carrera_id, q)


@router.post("", response_model=CursoResponse, status_code=status.HTTP_201_CREATED, summary="Crear curso")
def crear_curso(
    datos: CursoCreate,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    curso = curso_service.crear(db, institucion_id, datos)
    db.commit()
    return curso


@router.get("/{curso_id}", response_model=CursoResponse, summary="Obtener curso")
def obtener_curso(
    curso_id: uuid.UUID,
    institucion_id: uuid.UUID = Depends(tenant_lectura),
    db: Session = Depends(get_db),
):
    return curso_service.obtener(db, institucion_id, curso_id)


@router.put("/{curso_id}", response_model=CursoResponse, summary="Editar curso")
def actualizar_curso(
    curso_id: uuid.UUID,
    datos: CursoUpdate,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    curso = curso_service.actualizar(db, institucion_id, curso_id, datos)
    db.commit()
    return curso


@router.delete("/{curso_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Eliminar curso")
def eliminar_curso(
    curso_id: uuid.UUID,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    curso_service.eliminar(db, institucion_id, curso_id)
    db.commit()
