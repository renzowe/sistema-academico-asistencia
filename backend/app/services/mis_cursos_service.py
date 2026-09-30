"""
Consultas propias del docente y del estudiante (Fase 8): solo devuelven las
secciones donde el usuario en sesión está asignado o matriculado.
"""
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models import Matricula, PeriodoAcademico, Seccion, SeccionDocente, Usuario
from app.models.enums import EstadoMatricula
from app.schemas.academico import CursoResumen, PeriodoResumen
from app.schemas.vinculos import (
    DocenteDeSeccion,
    HorarioResponse,
    MisCursosDocente,
    MisCursosEstudiante,
    SeccionBasica,
    SeccionDocenteItem,
    SeccionEstudianteItem,
)
from app.services import periodo_service
from app.services.vinculo_service import horarios_de


def _resolver_periodo(
    db: Session, institucion_id: uuid.UUID, periodo_id: uuid.UUID | None
) -> PeriodoAcademico | None:
    """El periodo pedido (validado en el tenant) o, por defecto, el vigente."""
    if periodo_id is not None:
        return periodo_service.obtener_entidad(db, institucion_id, periodo_id)
    return periodo_service.obtener_actual(db, institucion_id)


def _horarios(horarios, seccion_id) -> list[HorarioResponse]:
    return [HorarioResponse.model_validate(h) for h in horarios.get(seccion_id, [])]


def del_docente(
    db: Session, institucion_id: uuid.UUID, docente_id: uuid.UUID, periodo_id: uuid.UUID | None = None
) -> MisCursosDocente:
    periodo = _resolver_periodo(db, institucion_id, periodo_id)
    if periodo is None:
        return MisCursosDocente(periodo=None, secciones=[])

    filas = db.execute(
        select(Seccion, SeccionDocente.es_titular)
        .join(SeccionDocente, SeccionDocente.seccion_id == Seccion.id)
        .options(joinedload(Seccion.curso), joinedload(Seccion.periodo))
        .where(
            SeccionDocente.docente_id == docente_id,
            Seccion.institucion_id == institucion_id,
            Seccion.periodo_id == periodo.id,
        )
    ).all()
    ids = [s.id for s, _ in filas]
    horarios = horarios_de(db, ids)
    conteos = dict(
        db.execute(
            select(Matricula.seccion_id, func.count(Matricula.id))
            .where(Matricula.seccion_id.in_(ids), Matricula.estado == EstadoMatricula.MATRICULADO)
            .group_by(Matricula.seccion_id)
        ).all()
    ) if ids else {}

    items = [
        SeccionDocenteItem(
            seccion=SeccionBasica.model_validate(s),
            curso=CursoResumen.model_validate(s.curso),
            periodo=PeriodoResumen.model_validate(s.periodo),
            es_titular=es_titular,
            total_matriculados=conteos.get(s.id, 0),
            horarios=_horarios(horarios, s.id),
        )
        for s, es_titular in filas
    ]
    items.sort(key=lambda i: (i.curso.codigo, i.seccion.codigo))
    return MisCursosDocente(periodo=PeriodoResumen.model_validate(periodo), secciones=items)


def del_estudiante(
    db: Session, institucion_id: uuid.UUID, estudiante_id: uuid.UUID, periodo_id: uuid.UUID | None = None
) -> MisCursosEstudiante:
    periodo = _resolver_periodo(db, institucion_id, periodo_id)
    if periodo is None:
        return MisCursosEstudiante(periodo=None, secciones=[])

    filas = db.execute(
        select(Seccion, Matricula.fecha_matricula)
        .join(Matricula, Matricula.seccion_id == Seccion.id)
        .options(joinedload(Seccion.curso), joinedload(Seccion.periodo))
        .where(
            Matricula.estudiante_id == estudiante_id,
            Matricula.estado == EstadoMatricula.MATRICULADO,
            Seccion.institucion_id == institucion_id,
            Seccion.periodo_id == periodo.id,
        )
    ).all()
    ids = [s.id for s, _ in filas]
    horarios = horarios_de(db, ids)

    docentes: dict[uuid.UUID, list[DocenteDeSeccion]] = {}
    if ids:
        for seccion_id, es_titular, nombres, apellidos in db.execute(
            select(SeccionDocente.seccion_id, SeccionDocente.es_titular, Usuario.nombres, Usuario.apellidos)
            .join(Usuario, Usuario.id == SeccionDocente.docente_id)
            .where(SeccionDocente.seccion_id.in_(ids))
            .order_by(SeccionDocente.es_titular.desc(), Usuario.apellidos)
        ):
            docentes.setdefault(seccion_id, []).append(
                DocenteDeSeccion(nombres=nombres, apellidos=apellidos, es_titular=es_titular)
            )

    items = [
        SeccionEstudianteItem(
            seccion=SeccionBasica.model_validate(s),
            curso=CursoResumen.model_validate(s.curso),
            periodo=PeriodoResumen.model_validate(s.periodo),
            fecha_matricula=fecha,
            docentes=docentes.get(s.id, []),
            horarios=_horarios(horarios, s.id),
        )
        for s, fecha in filas
    ]
    items.sort(key=lambda i: (i.curso.codigo, i.seccion.codigo))
    return MisCursosEstudiante(periodo=PeriodoResumen.model_validate(periodo), secciones=items)
