"""
Vínculos de una sección (Fase 8): docentes asignados, matrículas y horarios.

Todas las operaciones parten de una sección obtenida dentro del tenant
(seccion_service.obtener_entidad → 404 si es de otra institución), y los
usuarios vinculados se buscan en la misma institución y con el rol exigido.
"""
import uuid
from datetime import time

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import ConflictError, NotFoundError
from app.models import Horario, Matricula, Seccion, SeccionDocente, Usuario
from app.models.enums import EstadoMatricula, RolUsuario
from app.schemas.vinculos import AsignacionDocenteCreate, HorarioCreate
from app.services import seccion_service
from app.services.tenant_crud import existe, guardar, obtener_del_tenant

DIAS = {1: "lunes", 2: "martes", 3: "miércoles", 4: "jueves", 5: "viernes", 6: "sábado", 7: "domingo"}


def _usuario_con_rol(
    db: Session, institucion_id: uuid.UUID, usuario_id: uuid.UUID, rol: RolUsuario, etiqueta: str
) -> Usuario:
    """Usuario de la institución con el rol indicado y activo (404 / 409)."""
    usuario = db.scalar(
        select(Usuario).where(
            Usuario.id == usuario_id, Usuario.institucion_id == institucion_id, Usuario.rol == rol
        )
    )
    if usuario is None:
        raise NotFoundError(f"{etiqueta.capitalize()} no encontrado")
    if not usuario.esta_activo:
        raise ConflictError(f"El {etiqueta} {usuario.nombres} {usuario.apellidos} está inactivo")
    return usuario


def docente_asignado(db: Session, seccion_id: uuid.UUID, docente_id: uuid.UUID) -> bool:
    return existe(
        db,
        select(SeccionDocente.id).where(
            SeccionDocente.seccion_id == seccion_id, SeccionDocente.docente_id == docente_id
        ),
    )


# ---------------------------------------------------------------------------
# Docentes asignados
# ---------------------------------------------------------------------------

def listar_docentes(db: Session, institucion_id: uuid.UUID, seccion_id: uuid.UUID) -> list[SeccionDocente]:
    seccion_service.obtener_entidad(db, institucion_id, seccion_id)
    return list(
        db.scalars(
            select(SeccionDocente)
            .options(joinedload(SeccionDocente.docente))
            .join(Usuario, Usuario.id == SeccionDocente.docente_id)
            .where(SeccionDocente.seccion_id == seccion_id)
            .order_by(SeccionDocente.es_titular.desc(), Usuario.apellidos, Usuario.nombres)
        )
    )


def asignar_docente(
    db: Session, institucion_id: uuid.UUID, seccion_id: uuid.UUID, datos: AsignacionDocenteCreate
) -> SeccionDocente:
    seccion = seccion_service.obtener_entidad(db, institucion_id, seccion_id)
    docente = _usuario_con_rol(db, institucion_id, datos.docente_id, RolUsuario.DOCENTE, "docente")
    if docente_asignado(db, seccion.id, docente.id):
        raise ConflictError("El docente ya está asignado a esta sección")
    if datos.es_titular and existe(
        db,
        select(SeccionDocente.id).where(
            SeccionDocente.seccion_id == seccion.id, SeccionDocente.es_titular.is_(True)
        ),
    ):
        raise ConflictError("La sección ya tiene un docente titular; asigne este docente como auxiliar")

    asignacion = SeccionDocente(
        institucion_id=institucion_id, seccion_id=seccion.id, docente_id=docente.id, es_titular=datos.es_titular
    )
    db.add(asignacion)
    guardar(db, "El docente ya está asignado o la sección ya tiene titular")
    db.refresh(asignacion)
    return asignacion


def quitar_docente(
    db: Session, institucion_id: uuid.UUID, seccion_id: uuid.UUID, docente_id: uuid.UUID
) -> None:
    seccion_service.obtener_entidad(db, institucion_id, seccion_id)
    asignacion = db.scalar(
        select(SeccionDocente).where(
            SeccionDocente.seccion_id == seccion_id, SeccionDocente.docente_id == docente_id
        )
    )
    if asignacion is None:
        raise NotFoundError("El docente no está asignado a esta sección")
    db.delete(asignacion)
    guardar(db, "No se puede quitar la asignación porque tiene registros asociados")


# ---------------------------------------------------------------------------
# Matrículas
# ---------------------------------------------------------------------------

def total_matriculados(db: Session, seccion_id: uuid.UUID) -> int:
    return db.scalar(
        select(func.count(Matricula.id)).where(
            Matricula.seccion_id == seccion_id, Matricula.estado == EstadoMatricula.MATRICULADO
        )
    ) or 0


def listar_matriculas(
    db: Session,
    institucion_id: uuid.UUID,
    seccion_id: uuid.UUID,
    estado: EstadoMatricula | None = EstadoMatricula.MATRICULADO,
) -> list[Matricula]:
    seccion_service.obtener_entidad(db, institucion_id, seccion_id)
    consulta = (
        select(Matricula)
        .options(joinedload(Matricula.estudiante))
        .join(Usuario, Usuario.id == Matricula.estudiante_id)
        .where(Matricula.seccion_id == seccion_id)
        .order_by(Usuario.apellidos, Usuario.nombres)
    )
    if estado is not None:
        consulta = consulta.where(Matricula.estado == estado)
    return list(db.scalars(consulta))


def matricular(
    db: Session, institucion_id: uuid.UUID, seccion_id: uuid.UUID, estudiante_id: uuid.UUID
) -> Matricula:
    """
    Matricula a un ESTUDIANTE activo de la institución. Si estaba retirado se
    reactiva la misma matrícula (la unicidad sección+estudiante se mantiene).
    """
    # Bloquear la sección serializa las matrículas concurrentes (control de cupo)
    seccion = db.scalar(
        select(Seccion)
        .where(Seccion.id == seccion_id, Seccion.institucion_id == institucion_id)
        .with_for_update()
    )
    if seccion is None:
        raise NotFoundError(seccion_service.NO_ENCONTRADA)
    estudiante = _usuario_con_rol(db, institucion_id, estudiante_id, RolUsuario.ESTUDIANTE, "estudiante")

    matricula = db.scalar(
        select(Matricula).where(Matricula.seccion_id == seccion.id, Matricula.estudiante_id == estudiante.id)
    )
    if matricula is not None and matricula.estado == EstadoMatricula.MATRICULADO:
        raise ConflictError("El estudiante ya está matriculado en esta sección")
    if total_matriculados(db, seccion.id) >= seccion.capacidad_maxima:
        raise ConflictError(f"La sección alcanzó su capacidad máxima ({seccion.capacidad_maxima})")

    if matricula is None:
        matricula = Matricula(institucion_id=institucion_id, seccion_id=seccion.id, estudiante_id=estudiante.id)
        db.add(matricula)
    else:
        matricula.estado = EstadoMatricula.MATRICULADO
        matricula.fecha_matricula = func.now()
    guardar(db, "El estudiante ya está matriculado en esta sección")
    db.refresh(matricula)
    return matricula


def retirar(db: Session, institucion_id: uuid.UUID, matricula_id: uuid.UUID) -> Matricula:
    """Retira al estudiante (estado RETIRADO); el registro se conserva."""
    matricula = obtener_del_tenant(db, Matricula, matricula_id, institucion_id, "Matrícula no encontrada")
    if matricula.estado == EstadoMatricula.RETIRADO:
        raise ConflictError("El estudiante ya fue retirado de esta sección")
    matricula.estado = EstadoMatricula.RETIRADO
    guardar(db, "No se pudo retirar la matrícula")
    db.refresh(matricula)
    return matricula


# ---------------------------------------------------------------------------
# Horarios
# ---------------------------------------------------------------------------

def listar_horarios(db: Session, institucion_id: uuid.UUID, seccion_id: uuid.UUID) -> list[Horario]:
    seccion_service.obtener_entidad(db, institucion_id, seccion_id)
    return horarios_de(db, [seccion_id]).get(seccion_id, [])


def horarios_de(db: Session, seccion_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[Horario]]:
    """Horarios agrupados por sección, ordenados por día y hora."""
    resultado: dict[uuid.UUID, list[Horario]] = {}
    if not seccion_ids:
        return resultado
    for h in db.scalars(
        select(Horario)
        .where(Horario.seccion_id.in_(seccion_ids))
        .order_by(Horario.dia_semana, Horario.hora_inicio)
    ):
        resultado.setdefault(h.seccion_id, []).append(h)
    return resultado


def _validar_cruce(
    db: Session, seccion_id: uuid.UUID, dia: int, inicio: time, fin: time, excluir_id=None
) -> None:
    """Dos bloques de la misma sección no pueden superponerse el mismo día."""
    consulta = select(Horario).where(
        Horario.seccion_id == seccion_id,
        Horario.dia_semana == dia,
        and_(Horario.hora_inicio < fin, Horario.hora_fin > inicio),
    )
    if excluir_id is not None:
        consulta = consulta.where(Horario.id != excluir_id)
    cruce = db.scalar(consulta.limit(1))
    if cruce is not None:
        raise ConflictError(
            f"El horario se cruza con el bloque del {DIAS[dia]} "
            f"{cruce.hora_inicio:%H:%M}–{cruce.hora_fin:%H:%M} de esta sección"
        )


def crear_horario(
    db: Session, institucion_id: uuid.UUID, seccion_id: uuid.UUID, datos: HorarioCreate
) -> Horario:
    seccion = seccion_service.obtener_entidad(db, institucion_id, seccion_id)
    _validar_cruce(db, seccion.id, datos.dia_semana, datos.hora_inicio, datos.hora_fin)
    horario = Horario(institucion_id=institucion_id, seccion_id=seccion.id, **datos.model_dump())
    db.add(horario)
    guardar(db, "No se pudo registrar el horario")
    db.refresh(horario)
    return horario


def actualizar_horario(
    db: Session, institucion_id: uuid.UUID, horario_id: uuid.UUID, datos: HorarioCreate
) -> Horario:
    horario = obtener_del_tenant(db, Horario, horario_id, institucion_id, "Horario no encontrado")
    _validar_cruce(db, horario.seccion_id, datos.dia_semana, datos.hora_inicio, datos.hora_fin, excluir_id=horario.id)
    for campo, valor in datos.model_dump().items():
        setattr(horario, campo, valor)
    guardar(db, "No se pudo actualizar el horario")
    db.refresh(horario)
    return horario


def eliminar_horario(db: Session, institucion_id: uuid.UUID, horario_id: uuid.UUID) -> None:
    horario = obtener_del_tenant(db, Horario, horario_id, institucion_id, "Horario no encontrado")
    db.delete(horario)
    guardar(db, "No se puede eliminar el horario porque tiene registros asociados")
