import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_tenant_roles
from app.models.enums import RolUsuario
from app.schemas.academico import PeriodoCreate, PeriodoResponse, PeriodoUpdate
from app.schemas.common import Pagina
from app.services import periodo_service

router = APIRouter()

tenant_admin = require_tenant_roles(RolUsuario.ADMIN_INSTITUCION)
tenant_lectura = require_tenant_roles(RolUsuario.ADMIN_INSTITUCION, RolUsuario.DOCENTE)


@router.get("", response_model=Pagina[PeriodoResponse], summary="Listar periodos académicos")
def listar_periodos(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: str | None = Query(None, max_length=100),
    institucion_id: uuid.UUID = Depends(tenant_lectura),
    db: Session = Depends(get_db),
):
    return periodo_service.listar(db, institucion_id, page, page_size, q)


@router.post("", response_model=PeriodoResponse, status_code=status.HTTP_201_CREATED, summary="Crear periodo")
def crear_periodo(
    datos: PeriodoCreate,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    periodo = periodo_service.crear(db, institucion_id, datos)
    db.commit()
    return periodo


@router.get("/{periodo_id}", response_model=PeriodoResponse, summary="Obtener periodo")
def obtener_periodo(
    periodo_id: uuid.UUID,
    institucion_id: uuid.UUID = Depends(tenant_lectura),
    db: Session = Depends(get_db),
):
    return periodo_service.obtener(db, institucion_id, periodo_id)


@router.put("/{periodo_id}", response_model=PeriodoResponse, summary="Editar periodo")
def actualizar_periodo(
    periodo_id: uuid.UUID,
    datos: PeriodoUpdate,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    periodo = periodo_service.actualizar(db, institucion_id, periodo_id, datos)
    db.commit()
    return periodo


@router.patch("/{periodo_id}/actual", response_model=PeriodoResponse, summary="Marcar como periodo vigente")
def marcar_periodo_actual(
    periodo_id: uuid.UUID,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    periodo = periodo_service.marcar_actual(db, institucion_id, periodo_id)
    db.commit()
    return periodo


@router.delete("/{periodo_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Eliminar periodo")
def eliminar_periodo(
    periodo_id: uuid.UUID,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    periodo_service.eliminar(db, institucion_id, periodo_id)
    db.commit()
