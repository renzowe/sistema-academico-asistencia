"""Cursos (asignaturas) de una institución."""
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import ConflictError
from app.models import Curso, Seccion
from app.schemas.academico import CursoCreate, CursoResponse, CursoUpdate
from app.schemas.common import Pagina
from app.services import carrera_service
from app.services.tenant_crud import existe, guardar, obtener_del_tenant, paginar

NO_ENCONTRADO = "Curso no encontrado"

_total_secciones = (
    select(func.count(Seccion.id)).where(Seccion.curso_id == Curso.id).correlate(Curso).scalar_subquery()
)


def _respuesta(curso: Curso, total_secciones: int) -> CursoResponse:
    respuesta = CursoResponse.model_validate(curso)
    respuesta.total_secciones = total_secciones
    return respuesta


def obtener_entidad(db: Session, institucion_id: uuid.UUID, curso_id: uuid.UUID) -> Curso:
    return obtener_del_tenant(db, Curso, curso_id, institucion_id, NO_ENCONTRADO)


def _validar_codigo(db: Session, institucion_id: uuid.UUID, codigo: str, excluir_id=None) -> None:
    consulta = select(Curso.id).where(Curso.institucion_id == institucion_id, Curso.codigo == codigo)
    if excluir_id is not None:
        consulta = consulta.where(Curso.id != excluir_id)
    if existe(db, consulta):
        raise ConflictError(f"Ya existe un curso con el código '{codigo}'")


def listar(
    db: Session,
    institucion_id: uuid.UUID,
    page: int,
    page_size: int,
    carrera_id: uuid.UUID | None = None,
    q: str | None = None,
) -> Pagina[CursoResponse]:
    consulta = (
        select(Curso, _total_secciones)
        .options(joinedload(Curso.carrera))
        .where(Curso.institucion_id == institucion_id)
    )
    if carrera_id is not None:
        consulta = consulta.where(Curso.carrera_id == carrera_id)
    if q and q.strip():
        patron = f"%{q.strip()}%"
        consulta = consulta.where(or_(Curso.nombre.ilike(patron), Curso.codigo.ilike(patron)))
    consulta = consulta.order_by(Curso.codigo, Curso.id)
    return paginar(db, consulta, page, page_size, lambda fila: _respuesta(fila[0], fila[1]))


def obtener(db: Session, institucion_id: uuid.UUID, curso_id: uuid.UUID) -> CursoResponse:
    curso = obtener_entidad(db, institucion_id, curso_id)
    total = db.scalar(select(func.count(Seccion.id)).where(Seccion.curso_id == curso.id)) or 0
    return _respuesta(curso, total)


def crear(db: Session, institucion_id: uuid.UUID, datos: CursoCreate) -> CursoResponse:
    # La carrera debe existir en la misma institución (404 si es de otra)
    carrera_service.obtener_entidad(db, institucion_id, datos.carrera_id)
    _validar_codigo(db, institucion_id, datos.codigo)
    curso = Curso(institucion_id=institucion_id, **datos.model_dump())
    db.add(curso)
    guardar(db, f"Ya existe un curso con el código '{datos.codigo}'")
    return obtener(db, institucion_id, curso.id)


def actualizar(
    db: Session, institucion_id: uuid.UUID, curso_id: uuid.UUID, datos: CursoUpdate
) -> CursoResponse:
    curso = obtener_entidad(db, institucion_id, curso_id)
    carrera_service.obtener_entidad(db, institucion_id, datos.carrera_id)
    _validar_codigo(db, institucion_id, datos.codigo, excluir_id=curso.id)
    for campo, valor in datos.model_dump().items():
        setattr(curso, campo, valor)
    guardar(db, f"Ya existe un curso con el código '{datos.codigo}'")
    db.expire(curso)  # recargar la relación con la carrera (puede haber cambiado)
    return obtener(db, institucion_id, curso.id)


def eliminar(db: Session, institucion_id: uuid.UUID, curso_id: uuid.UUID) -> None:
    curso = obtener_entidad(db, institucion_id, curso_id)
    if existe(db, select(Seccion.id).where(Seccion.curso_id == curso.id)):
        raise ConflictError("No se puede eliminar el curso porque tiene secciones")
    db.delete(curso)
    guardar(db, "No se puede eliminar el curso porque tiene registros asociados")
