"""Carreras de una institución."""
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError
from app.models import Carrera, Curso
from app.schemas.academico import CarreraCreate, CarreraResponse, CarreraUpdate
from app.schemas.common import Pagina
from app.services.tenant_crud import existe, guardar, obtener_del_tenant, paginar

NO_ENCONTRADA = "Carrera no encontrada"

_total_cursos = (
    select(func.count(Curso.id)).where(Curso.carrera_id == Carrera.id).correlate(Carrera).scalar_subquery()
)


def _respuesta(carrera: Carrera, total_cursos: int) -> CarreraResponse:
    respuesta = CarreraResponse.model_validate(carrera)
    respuesta.total_cursos = total_cursos
    return respuesta


def obtener_entidad(db: Session, institucion_id: uuid.UUID, carrera_id: uuid.UUID) -> Carrera:
    return obtener_del_tenant(db, Carrera, carrera_id, institucion_id, NO_ENCONTRADA)


def _validar_codigo(db: Session, institucion_id: uuid.UUID, codigo: str, excluir_id=None) -> None:
    consulta = select(Carrera.id).where(Carrera.institucion_id == institucion_id, Carrera.codigo == codigo)
    if excluir_id is not None:
        consulta = consulta.where(Carrera.id != excluir_id)
    if existe(db, consulta):
        raise ConflictError(f"Ya existe una carrera con el código '{codigo}'")


def listar(
    db: Session,
    institucion_id: uuid.UUID,
    page: int,
    page_size: int,
    q: str | None = None,
    esta_activa: bool | None = None,
) -> Pagina[CarreraResponse]:
    consulta = select(Carrera, _total_cursos).where(Carrera.institucion_id == institucion_id)
    if q and q.strip():
        patron = f"%{q.strip()}%"
        consulta = consulta.where(or_(Carrera.nombre.ilike(patron), Carrera.codigo.ilike(patron)))
    if esta_activa is not None:
        consulta = consulta.where(Carrera.esta_activa.is_(esta_activa))
    consulta = consulta.order_by(Carrera.nombre, Carrera.id)
    return paginar(db, consulta, page, page_size, lambda fila: _respuesta(fila[0], fila[1]))


def obtener(db: Session, institucion_id: uuid.UUID, carrera_id: uuid.UUID) -> CarreraResponse:
    carrera = obtener_entidad(db, institucion_id, carrera_id)
    total = db.scalar(select(func.count(Curso.id)).where(Curso.carrera_id == carrera.id)) or 0
    return _respuesta(carrera, total)


def crear(db: Session, institucion_id: uuid.UUID, datos: CarreraCreate) -> CarreraResponse:
    _validar_codigo(db, institucion_id, datos.codigo)
    carrera = Carrera(institucion_id=institucion_id, **datos.model_dump())
    db.add(carrera)
    guardar(db, f"Ya existe una carrera con el código '{datos.codigo}'")
    db.refresh(carrera)
    return _respuesta(carrera, 0)


def actualizar(
    db: Session, institucion_id: uuid.UUID, carrera_id: uuid.UUID, datos: CarreraUpdate
) -> CarreraResponse:
    carrera = obtener_entidad(db, institucion_id, carrera_id)
    _validar_codigo(db, institucion_id, datos.codigo, excluir_id=carrera.id)
    for campo, valor in datos.model_dump().items():
        setattr(carrera, campo, valor)
    guardar(db, f"Ya existe una carrera con el código '{datos.codigo}'")
    db.refresh(carrera)
    return obtener(db, institucion_id, carrera.id)


def eliminar(db: Session, institucion_id: uuid.UUID, carrera_id: uuid.UUID) -> None:
    carrera = obtener_entidad(db, institucion_id, carrera_id)
    if existe(db, select(Curso.id).where(Curso.carrera_id == carrera.id)):
        raise ConflictError(
            "No se puede eliminar la carrera porque tiene cursos. Elimínalos o desactiva la carrera."
        )
    db.delete(carrera)
    guardar(db, "No se puede eliminar la carrera porque tiene registros asociados")
