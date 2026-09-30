import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_tenant_roles
from app.models.enums import RolUsuario
from app.schemas.academico import CarreraCreate, CarreraResponse, CarreraUpdate
from app.schemas.common import Pagina
from app.services import carrera_service

router = APIRouter()

# Matriz de permisos: ADMIN_INSTITUCION gestiona; DOCENTE solo lectura
tenant_admin = require_tenant_roles(RolUsuario.ADMIN_INSTITUCION)
tenant_lectura = require_tenant_roles(RolUsuario.ADMIN_INSTITUCION, RolUsuario.DOCENTE)


@router.get("", response_model=Pagina[CarreraResponse], summary="Listar carreras")
def listar_carreras(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: str | None = Query(None, max_length=100, description="Código o nombre"),
    esta_activa: bool | None = Query(None),
    institucion_id: uuid.UUID = Depends(tenant_lectura),
    db: Session = Depends(get_db),
):
    return carrera_service.listar(db, institucion_id, page, page_size, q, esta_activa)


@router.post("", response_model=CarreraResponse, status_code=status.HTTP_201_CREATED, summary="Crear carrera")
def crear_carrera(
    datos: CarreraCreate,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    carrera = carrera_service.crear(db, institucion_id, datos)
    db.commit()
    return carrera


@router.get("/{carrera_id}", response_model=CarreraResponse, summary="Obtener carrera")
def obtener_carrera(
    carrera_id: uuid.UUID,
    institucion_id: uuid.UUID = Depends(tenant_lectura),
    db: Session = Depends(get_db),
):
    return carrera_service.obtener(db, institucion_id, carrera_id)


@router.put("/{carrera_id}", response_model=CarreraResponse, summary="Editar carrera")
def actualizar_carrera(
    carrera_id: uuid.UUID,
    datos: CarreraUpdate,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    carrera = carrera_service.actualizar(db, institucion_id, carrera_id, datos)
    db.commit()
    return carrera


@router.delete("/{carrera_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Eliminar carrera")
def eliminar_carrera(
    carrera_id: uuid.UUID,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    carrera_service.eliminar(db, institucion_id, carrera_id)
    db.commit()
