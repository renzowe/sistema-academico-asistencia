"""Periodos académicos de una institución."""
import uuid

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError
from app.models import PeriodoAcademico, Seccion
from app.schemas.academico import PeriodoCreate, PeriodoResponse, PeriodoUpdate
from app.schemas.common import Pagina
from app.services.tenant_crud import existe, guardar, obtener_del_tenant, paginar

NO_ENCONTRADO = "Periodo académico no encontrado"

_total_secciones = (
    select(func.count(Seccion.id))
    .where(Seccion.periodo_id == PeriodoAcademico.id)
    .correlate(PeriodoAcademico)
    .scalar_subquery()
)


def _respuesta(periodo: PeriodoAcademico, total_secciones: int) -> PeriodoResponse:
    respuesta = PeriodoResponse.model_validate(periodo)
    respuesta.total_secciones = total_secciones
    return respuesta


def obtener_entidad(
    db: Session, institucion_id: uuid.UUID, periodo_id: uuid.UUID
) -> PeriodoAcademico:
    return obtener_del_tenant(db, PeriodoAcademico, periodo_id, institucion_id, NO_ENCONTRADO)


def _validar_nombre(db: Session, institucion_id: uuid.UUID, nombre: str, excluir_id=None) -> None:
    consulta = select(PeriodoAcademico.id).where(
        PeriodoAcademico.institucion_id == institucion_id,
        func.lower(PeriodoAcademico.nombre) == nombre.lower(),
    )
    if excluir_id is not None:
        consulta = consulta.where(PeriodoAcademico.id != excluir_id)
    if existe(db, consulta):
        raise ConflictError(f"Ya existe un periodo con el nombre '{nombre}'")


def listar(
    db: Session, institucion_id: uuid.UUID, page: int, page_size: int, q: str | None = None
) -> Pagina[PeriodoResponse]:
    consulta = select(PeriodoAcademico, _total_secciones).where(
        PeriodoAcademico.institucion_id == institucion_id
    )
    if q and q.strip():
        consulta = consulta.where(PeriodoAcademico.nombre.ilike(f"%{q.strip()}%"))
    consulta = consulta.order_by(PeriodoAcademico.fecha_inicio.desc(), PeriodoAcademico.id)
    return paginar(db, consulta, page, page_size, lambda fila: _respuesta(fila[0], fila[1]))


def obtener(db: Session, institucion_id: uuid.UUID, periodo_id: uuid.UUID) -> PeriodoResponse:
    periodo = obtener_entidad(db, institucion_id, periodo_id)
    total = db.scalar(select(func.count(Seccion.id)).where(Seccion.periodo_id == periodo.id)) or 0
    return _respuesta(periodo, total)


def obtener_actual(db: Session, institucion_id: uuid.UUID) -> PeriodoAcademico | None:
    return db.scalar(
        select(PeriodoAcademico).where(
            PeriodoAcademico.institucion_id == institucion_id, PeriodoAcademico.es_actual.is_(True)
        )
    )


def crear(db: Session, institucion_id: uuid.UUID, datos: PeriodoCreate) -> PeriodoResponse:
    _validar_nombre(db, institucion_id, datos.nombre)
    periodo = PeriodoAcademico(institucion_id=institucion_id, **datos.model_dump())
    db.add(periodo)
    guardar(db, f"Ya existe un periodo con el nombre '{datos.nombre}'")
    db.refresh(periodo)
    return _respuesta(periodo, 0)


def actualizar(
    db: Session, institucion_id: uuid.UUID, periodo_id: uuid.UUID, datos: PeriodoUpdate
) -> PeriodoResponse:
    periodo = obtener_entidad(db, institucion_id, periodo_id)
    _validar_nombre(db, institucion_id, datos.nombre, excluir_id=periodo.id)
    for campo, valor in datos.model_dump().items():
        setattr(periodo, campo, valor)
    guardar(db, f"Ya existe un periodo con el nombre '{datos.nombre}'")
    db.refresh(periodo)
    return obtener(db, institucion_id, periodo.id)


def marcar_actual(db: Session, institucion_id: uuid.UUID, periodo_id: uuid.UUID) -> PeriodoResponse:
    """Marca el periodo como vigente y desmarca el anterior (un único vigente por institución)."""
    periodo = obtener_entidad(db, institucion_id, periodo_id)
    if not periodo.es_actual:
        db.execute(
            update(PeriodoAcademico)
            .where(
                PeriodoAcademico.institucion_id == institucion_id,
                PeriodoAcademico.es_actual.is_(True),
            )
            .values(es_actual=False)
        )
        db.flush()  # liberar el índice único parcial antes de marcar el nuevo
        periodo.es_actual = True
        guardar(db, "Otro periodo fue marcado como vigente al mismo tiempo; intenta de nuevo")
        db.refresh(periodo)
    return obtener(db, institucion_id, periodo.id)


def eliminar(db: Session, institucion_id: uuid.UUID, periodo_id: uuid.UUID) -> None:
    periodo = obtener_entidad(db, institucion_id, periodo_id)
    if existe(db, select(Seccion.id).where(Seccion.periodo_id == periodo.id)):
        raise ConflictError("No se puede eliminar el periodo porque tiene secciones")
    db.delete(periodo)
    guardar(db, "No se puede eliminar el periodo porque tiene registros asociados")
