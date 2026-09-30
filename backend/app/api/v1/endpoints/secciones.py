import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_tenant_roles
from app.models.enums import RolUsuario
from app.schemas.academico import SeccionCreate, SeccionResponse, SeccionUpdate
from app.schemas.common import Pagina
from app.services import seccion_service

router = APIRouter()

# Secciones: solo ADMIN_INSTITUCION. La lectura de secciones asignadas (docente)
# o inscritas (estudiante) llega en la Fase 8 con sus propios endpoints.
tenant_admin = require_tenant_roles(RolUsuario.ADMIN_INSTITUCION)


@router.get("", response_model=Pagina[SeccionResponse], summary="Listar secciones")
def listar_secciones(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    curso_id: uuid.UUID | None = Query(None),
    periodo_id: uuid.UUID | None = Query(None),
    carrera_id: uuid.UUID | None = Query(None),
    q: str | None = Query(None, max_length=100, description="Código de sección o curso"),
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    return seccion_service.listar(
        db, institucion_id, page, page_size, curso_id, periodo_id, carrera_id, q
    )


@router.post("", response_model=SeccionResponse, status_code=status.HTTP_201_CREATED, summary="Crear sección")
def crear_seccion(
    datos: SeccionCreate,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    seccion = seccion_service.crear(db, institucion_id, datos)
    db.commit()
    return seccion


@router.get("/{seccion_id}", response_model=SeccionResponse, summary="Obtener sección")
def obtener_seccion(
    seccion_id: uuid.UUID,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    return seccion_service.obtener(db, institucion_id, seccion_id)


@router.put("/{seccion_id}", response_model=SeccionResponse, summary="Editar sección")
def actualizar_seccion(
    seccion_id: uuid.UUID,
    datos: SeccionUpdate,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    seccion = seccion_service.actualizar(db, institucion_id, seccion_id, datos)
    db.commit()
    return seccion


@router.delete("/{seccion_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Eliminar sección")
def eliminar_seccion(
    seccion_id: uuid.UUID,
    institucion_id: uuid.UUID = Depends(tenant_admin),
    db: Session = Depends(get_db),
):
    seccion_service.eliminar(db, institucion_id, seccion_id)
    db.commit()
