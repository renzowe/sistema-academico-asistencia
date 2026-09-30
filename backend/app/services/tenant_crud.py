"""
Utilidades comunes para servicios de entidades de una institución (tenant).

Todas las consultas se restringen por `institucion_id`: una entidad de otra
institución se comporta como inexistente (404), nunca como "prohibida".
"""
import math
import uuid
from collections.abc import Callable, Sequence
from typing import Any, TypeVar

from pydantic import BaseModel
from sqlalchemy import Select, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.schemas.common import Pagina

M = TypeVar("M")
S = TypeVar("S", bound=BaseModel)


def obtener_del_tenant(
    db: Session, modelo: type[M], entidad_id: uuid.UUID, institucion_id: uuid.UUID, mensaje: str
) -> M:
    """Busca por id dentro de la institución; si no existe (o es de otra) lanza 404."""
    entidad = db.scalar(
        select(modelo).where(
            modelo.id == entidad_id,  # type: ignore[attr-defined]
            modelo.institucion_id == institucion_id,  # type: ignore[attr-defined]
        )
    )
    if entidad is None:
        raise NotFoundError(mensaje)
    return entidad


def existe(db: Session, consulta: Select[Any]) -> bool:
    return db.scalar(select(consulta.exists())) is True


def paginar(
    db: Session,
    consulta: Select[Any],
    page: int,
    page_size: int,
    a_respuesta: Callable[[Any], S],
) -> Pagina[S]:
    """Ejecuta `consulta` paginada y convierte cada fila con `a_respuesta`."""
    total = db.scalar(select(func.count()).select_from(consulta.order_by(None).subquery())) or 0
    filas: Sequence[Any] = db.execute(
        consulta.offset((page - 1) * page_size).limit(page_size)
    ).all()
    return Pagina[S](
        items=[a_respuesta(fila) for fila in filas],
        total=total,
        page=page,
        page_size=page_size,
        pages=math.ceil(total / page_size) if total else 0,
    )


def guardar(db: Session, mensaje_conflicto: str) -> None:
    """
    flush() traduciendo violaciones de integridad a 409. Las validaciones
    previas dan mensajes precisos; esto cubre carreras entre peticiones
    concurrentes que las superan a la vez.
    """
    try:
        db.flush()
    except IntegrityError as error:
        db.rollback()
        raise ConflictError(mensaje_conflicto) from error
