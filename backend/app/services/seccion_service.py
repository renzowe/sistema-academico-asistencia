"""Secciones (grupos de clase) de un curso en un periodo."""
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import ConflictError
from app.models import Curso, Horario, Matricula, PeriodoAcademico, Seccion, SeccionDocente, SesionClase
from app.models.enums import EstadoMatricula
from app.schemas.academico import SeccionCreate, SeccionResponse, SeccionUpdate
from app.schemas.common import Pagina
from app.services import curso_service, periodo_service
from app.services.tenant_crud import existe, guardar, obtener_del_tenant, paginar

NO_ENCONTRADA = "Sección no encontrada"


def obtener_entidad(db: Session, institucion_id: uuid.UUID, seccion_id: uuid.UUID) -> Seccion:
    return obtener_del_tenant(db, Seccion, seccion_id, institucion_id, NO_ENCONTRADA)


def _validar_referencias(db: Session, institucion_id: uuid.UUID, datos: SeccionCreate) -> None:
    """Curso y periodo deben existir en la misma institución (404 si son de otra)."""
    curso_service.obtener_entidad(db, institucion_id, datos.curso_id)
    periodo_service.obtener_entidad(db, institucion_id, datos.periodo_id)


def _validar_codigo(db: Session, datos: SeccionCreate, excluir_id=None) -> None:
    consulta = select(Seccion.id).where(
        Seccion.curso_id == datos.curso_id,
        Seccion.periodo_id == datos.periodo_id,
        Seccion.codigo == datos.codigo,
    )
    if excluir_id is not None:
        consulta = consulta.where(Seccion.id != excluir_id)
    if existe(db, consulta):
        raise ConflictError(
            f"Ya existe la sección '{datos.codigo}' para este curso en el periodo seleccionado"
        )


def listar(
    db: Session,
    institucion_id: uuid.UUID,
    page: int,
    page_size: int,
    curso_id: uuid.UUID | None = None,
    periodo_id: uuid.UUID | None = None,
    carrera_id: uuid.UUID | None = None,
    q: str | None = None,
) -> Pagina[SeccionResponse]:
    consulta = (
        select(Seccion)
        .join(Curso, Curso.id == Seccion.curso_id)
        .join(PeriodoAcademico, PeriodoAcademico.id == Seccion.periodo_id)
        .options(joinedload(Seccion.curso), joinedload(Seccion.periodo))
        .where(Seccion.institucion_id == institucion_id)
    )
    if curso_id is not None:
        consulta = consulta.where(Seccion.curso_id == curso_id)
    if periodo_id is not None:
        consulta = consulta.where(Seccion.periodo_id == periodo_id)
    if carrera_id is not None:
        consulta = consulta.where(Curso.carrera_id == carrera_id)
    if q and q.strip():
        patron = f"%{q.strip()}%"
        consulta = consulta.where(
            Seccion.codigo.ilike(patron) | Curso.codigo.ilike(patron) | Curso.nombre.ilike(patron)
        )
    consulta = consulta.order_by(
        PeriodoAcademico.fecha_inicio.desc(), Curso.codigo, Seccion.codigo, Seccion.id
    )
    return paginar(db, consulta, page, page_size, lambda fila: SeccionResponse.model_validate(fila[0]))


def obtener(db: Session, institucion_id: uuid.UUID, seccion_id: uuid.UUID) -> SeccionResponse:
    return SeccionResponse.model_validate(obtener_entidad(db, institucion_id, seccion_id))


def crear(db: Session, institucion_id: uuid.UUID, datos: SeccionCreate) -> SeccionResponse:
    _validar_referencias(db, institucion_id, datos)
    _validar_codigo(db, datos)
    seccion = Seccion(institucion_id=institucion_id, **datos.model_dump())
    db.add(seccion)
    guardar(db, f"Ya existe la sección '{datos.codigo}' para este curso en el periodo seleccionado")
    db.refresh(seccion)
    return SeccionResponse.model_validate(seccion)


def actualizar(
    db: Session, institucion_id: uuid.UUID, seccion_id: uuid.UUID, datos: SeccionUpdate
) -> SeccionResponse:
    seccion = obtener_entidad(db, institucion_id, seccion_id)
    _validar_referencias(db, institucion_id, datos)
    _validar_codigo(db, datos, excluir_id=seccion.id)
    _validar_cambios_con_matriculas(db, seccion, datos)
    for campo, valor in datos.model_dump().items():
        setattr(seccion, campo, valor)
    guardar(db, f"Ya existe la sección '{datos.codigo}' para este curso en el periodo seleccionado")
    db.expire(seccion)  # recargar curso y periodo (pueden haber cambiado)
    return SeccionResponse.model_validate(obtener_entidad(db, institucion_id, seccion.id))


def _validar_cambios_con_matriculas(db: Session, seccion: Seccion, datos: SeccionUpdate) -> None:
    """Con matrículas, la sección no cambia de curso/periodo ni baja su cupo por debajo de lo ocupado."""
    if not existe(db, select(Matricula.id).where(Matricula.seccion_id == seccion.id)):
        return
    if datos.curso_id != seccion.curso_id or datos.periodo_id != seccion.periodo_id:
        raise ConflictError("La sección tiene matrículas: no se puede cambiar su curso ni su periodo")
    matriculados = db.scalar(
        select(func.count(Matricula.id)).where(
            Matricula.seccion_id == seccion.id, Matricula.estado == EstadoMatricula.MATRICULADO
        )
    ) or 0
    if datos.capacidad_maxima < matriculados:
        raise ConflictError(
            f"La capacidad no puede ser menor que los {matriculados} estudiantes matriculados"
        )


def eliminar(db: Session, institucion_id: uuid.UUID, seccion_id: uuid.UUID) -> None:
    seccion = obtener_entidad(db, institucion_id, seccion_id)
    for modelo, detalle in (
        (Matricula, "matrículas"),
        (SeccionDocente, "docentes asignados"),
        (Horario, "horarios"),
        (SesionClase, "sesiones de clase registradas"),
    ):
        if existe(db, select(modelo.id).where(modelo.seccion_id == seccion.id)):
            raise ConflictError(f"No se puede eliminar la sección porque tiene {detalle}")
    db.delete(seccion)
    guardar(db, "No se puede eliminar la sección porque tiene registros asociados")
