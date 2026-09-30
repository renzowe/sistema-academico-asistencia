"""
Reportes y analítica de asistencia (Fase 13).

Solo cuentan las sesiones FINALIZADAS. La condición de riesgo compara las
faltas computables contra `umbral_inasistencia` de la institución (sin
porcentajes fijos). Las tardanzas suman faltas solo si la institución define
`tardanzas_por_falta` (p. ej. 3 tardanzas = 1 falta); las justificadas no cuentan.
"""
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models import (
    Curso,
    Matricula,
    PeriodoAcademico,
    RegistroAsistencia,
    Seccion,
    SeccionDocente,
    SesionClase,
    Usuario,
)
from app.models.enums import EstadoAsistencia, EstadoMatricula, EstadoSesion, RolUsuario
from app.schemas.academico import CursoResumen, PeriodoResumen
from app.schemas.reportes import (
    CursoDelEstudiante,
    FilaSabana,
    Indicadores,
    KPIsInstitucion,
    PoliticaAsistencia,
    ReporteDocente,
    ResumenEstudiante,
    SabanaSeccion,
    SeccionIndicadores,
    SesionColumna,
)
from app.schemas.vinculos import UsuarioResumen
from app.services import periodo_service
from app.services.asistencia_service import seccion_accesible
from app.services.institucion_service import configuracion_de


# ---------------------------------------------------------------------------
# Cálculo (puro)
# ---------------------------------------------------------------------------

@dataclass
class Conteo:
    presentes: int = 0
    tardanzas: int = 0
    ausentes: int = 0
    justificados: int = 0

    def sumar(self, otro: "Conteo") -> None:
        self.presentes += otro.presentes
        self.tardanzas += otro.tardanzas
        self.ausentes += otro.ausentes
        self.justificados += otro.justificados

    def agregar_estado(self, estado: EstadoAsistencia) -> None:
        if estado == EstadoAsistencia.PRESENTE:
            self.presentes += 1
        elif estado == EstadoAsistencia.TARDANZA:
            self.tardanzas += 1
        elif estado == EstadoAsistencia.JUSTIFICADO:
            self.justificados += 1
        else:
            self.ausentes += 1


def calcular_indicadores(conteo: Conteo, politica: PoliticaAsistencia) -> Indicadores:
    total = conteo.presentes + conteo.tardanzas + conteo.ausentes + conteo.justificados
    por_tardanzas = conteo.tardanzas // politica.tardanzas_por_falta if politica.tardanzas_por_falta else 0
    faltas = conteo.ausentes + por_tardanzas
    pct_inasistencia = round(faltas / total * 100, 1) if total else 0.0
    return Indicadores(
        total_sesiones=total,
        presentes=conteo.presentes,
        tardanzas=conteo.tardanzas,
        ausentes=conteo.ausentes,
        justificados=conteo.justificados,
        faltas_computables=faltas,
        porcentaje_asistencia=round((conteo.presentes + conteo.tardanzas) / total * 100, 1) if total else 0.0,
        porcentaje_inasistencia=pct_inasistencia,
        en_riesgo=total > 0 and pct_inasistencia >= politica.umbral_inasistencia,
    )


# ---------------------------------------------------------------------------
# Consultas agregadas
# ---------------------------------------------------------------------------

def politica_de(db: Session, institucion_id: uuid.UUID) -> PoliticaAsistencia:
    config = configuracion_de(db, institucion_id)
    return PoliticaAsistencia(
        umbral_inasistencia=config.umbral_inasistencia, tardanzas_por_falta=config.tardanzas_por_falta
    )


def _conteos(
    db: Session, institucion_id: uuid.UUID, seccion_ids: list[uuid.UUID], estudiante_id: uuid.UUID | None = None
) -> dict[tuple[uuid.UUID, uuid.UUID], Conteo]:
    """Conteos por (sección, estudiante) sobre sesiones cerradas, con COUNT ... FILTER y GROUP BY."""
    if not seccion_ids:
        return {}
    R = RegistroAsistencia

    def contar(estado: EstadoAsistencia):
        return func.count(R.id).filter(R.estado == estado)

    consulta = (
        select(
            SesionClase.seccion_id,
            R.estudiante_id,
            contar(EstadoAsistencia.PRESENTE),
            contar(EstadoAsistencia.TARDANZA),
            contar(EstadoAsistencia.AUSENTE),
            contar(EstadoAsistencia.JUSTIFICADO),
        )
        .join(SesionClase, SesionClase.id == R.sesion_id)
        .where(
            R.institucion_id == institucion_id,
            SesionClase.estado == EstadoSesion.FINALIZADA,
            SesionClase.seccion_id.in_(seccion_ids),
        )
        .group_by(SesionClase.seccion_id, R.estudiante_id)
    )
    if estudiante_id is not None:
        consulta = consulta.where(R.estudiante_id == estudiante_id)
    return {(s, e): Conteo(p, t, a, j) for s, e, p, t, a, j in db.execute(consulta)}


def _resolver_periodo(db: Session, institucion_id: uuid.UUID, periodo_id: uuid.UUID | None) -> PeriodoAcademico | None:
    if periodo_id is not None:
        return periodo_service.obtener_entidad(db, institucion_id, periodo_id)
    return periodo_service.obtener_actual(db, institucion_id)


def _secciones_con_indicadores(
    db: Session, institucion_id: uuid.UUID, secciones: list[tuple[Seccion, Curso]], politica: PoliticaAsistencia
) -> tuple[list[SeccionIndicadores], Conteo, int]:
    """Indicadores por sección, conteo global y matrículas (activas) en riesgo."""
    ids = [s.id for s, _ in secciones]
    conteos = _conteos(db, institucion_id, ids)
    matriculados: dict[uuid.UUID, set[uuid.UUID]] = defaultdict(set)
    if ids:
        for seccion_id, estudiante_id in db.execute(
            select(Matricula.seccion_id, Matricula.estudiante_id).where(
                Matricula.seccion_id.in_(ids), Matricula.estado == EstadoMatricula.MATRICULADO
            )
        ):
            matriculados[seccion_id].add(estudiante_id)

    por_seccion: dict[uuid.UUID, Conteo] = defaultdict(Conteo)
    riesgo_por_seccion: dict[uuid.UUID, int] = defaultdict(int)
    for (seccion_id, estudiante_id), conteo in conteos.items():
        por_seccion[seccion_id].sumar(conteo)
        if estudiante_id in matriculados[seccion_id] and calcular_indicadores(conteo, politica).en_riesgo:
            riesgo_por_seccion[seccion_id] += 1

    global_ = Conteo()
    resultado = []
    for seccion, curso in secciones:
        conteo = por_seccion[seccion.id]
        global_.sumar(conteo)
        resultado.append(
            SeccionIndicadores(
                seccion_id=seccion.id,
                seccion_codigo=seccion.codigo,
                curso=CursoResumen.model_validate(curso),
                total_estudiantes=len(matriculados[seccion.id]),
                estudiantes_en_riesgo=riesgo_por_seccion[seccion.id],
                indicadores=calcular_indicadores(conteo, politica),
            )
        )
    resultado.sort(key=lambda s: (-s.indicadores.porcentaje_inasistencia, s.curso.codigo, s.seccion_codigo))
    return resultado, global_, sum(riesgo_por_seccion.values())


# ---------------------------------------------------------------------------
# Reportes
# ---------------------------------------------------------------------------

def sabana(
    db: Session, usuario: Usuario, seccion_id: uuid.UUID, desde: date | None = None, hasta: date | None = None
) -> SabanaSeccion:
    """Matriz alumnos × sesiones cerradas de la sección (admin o docente asignado)."""
    seccion = seccion_accesible(db, usuario, seccion_id)
    politica = politica_de(db, seccion.institucion_id)

    consulta_sesiones = select(SesionClase).where(
        SesionClase.seccion_id == seccion.id, SesionClase.estado == EstadoSesion.FINALIZADA
    )
    if desde is not None:
        consulta_sesiones = consulta_sesiones.where(SesionClase.fecha >= desde)
    if hasta is not None:
        consulta_sesiones = consulta_sesiones.where(SesionClase.fecha <= hasta)
    sesiones = list(db.scalars(consulta_sesiones.order_by(SesionClase.fecha, SesionClase.hora_apertura)))
    posicion = {s.id: i for i, s in enumerate(sesiones)}

    estudiantes = list(
        db.scalars(
            select(Usuario)
            .join(Matricula, Matricula.estudiante_id == Usuario.id)
            .where(Matricula.seccion_id == seccion.id, Matricula.estado == EstadoMatricula.MATRICULADO)
            .order_by(Usuario.apellidos, Usuario.nombres)
        )
    )
    estados: dict[uuid.UUID, list[EstadoAsistencia | None]] = {e.id: [None] * len(sesiones) for e in estudiantes}
    if sesiones and estudiantes:
        for estudiante_id, sesion_id, estado in db.execute(
            select(RegistroAsistencia.estudiante_id, RegistroAsistencia.sesion_id, RegistroAsistencia.estado).where(
                RegistroAsistencia.sesion_id.in_(posicion.keys())
            )
        ):
            if estudiante_id in estados:
                estados[estudiante_id][posicion[sesion_id]] = estado

    filas, total, en_riesgo = [], Conteo(), 0
    for estudiante in estudiantes:
        conteo = Conteo()
        for estado in estados[estudiante.id]:
            if estado is not None:
                conteo.agregar_estado(estado)
        indicadores = calcular_indicadores(conteo, politica)
        total.sumar(conteo)
        en_riesgo += indicadores.en_riesgo
        filas.append(
            FilaSabana(
                estudiante=UsuarioResumen.model_validate(estudiante),
                estados=estados[estudiante.id],
                indicadores=indicadores,
            )
        )

    curso = db.get(Curso, seccion.curso_id)
    periodo = db.get(PeriodoAcademico, seccion.periodo_id)
    return SabanaSeccion(
        seccion_id=seccion.id,
        seccion_codigo=seccion.codigo,
        curso=CursoResumen.model_validate(curso),
        periodo=PeriodoResumen.model_validate(periodo),
        politica=politica,
        desde=desde,
        hasta=hasta,
        sesiones=[SesionColumna(id=s.id, fecha=s.fecha, hora_apertura=s.hora_apertura) for s in sesiones],
        filas=filas,
        resumen=calcular_indicadores(total, politica),
        estudiantes_en_riesgo=en_riesgo,
    )


def resumen_estudiante(
    db: Session, usuario: Usuario, estudiante_id: uuid.UUID, periodo_id: uuid.UUID | None = None
) -> ResumenEstudiante:
    """
    Asistencia acumulada por asignatura. El estudiante ve la suya; el admin, la de
    cualquier estudiante de su institución; el docente, solo en sus secciones.
    """
    if usuario.rol == RolUsuario.ESTUDIANTE and usuario.id != estudiante_id:
        raise NotFoundError("Estudiante no encontrado")
    estudiante = db.scalar(
        select(Usuario).where(
            Usuario.id == estudiante_id,
            Usuario.institucion_id == usuario.institucion_id,
            Usuario.rol == RolUsuario.ESTUDIANTE,
        )
    )
    if estudiante is None:
        raise NotFoundError("Estudiante no encontrado")

    politica = politica_de(db, usuario.institucion_id)
    periodo = _resolver_periodo(db, usuario.institucion_id, periodo_id)
    if periodo is None:
        return ResumenEstudiante(
            estudiante=UsuarioResumen.model_validate(estudiante), periodo=None, politica=politica, cursos=[]
        )

    consulta = (
        select(Seccion, Curso)
        .join(Curso, Curso.id == Seccion.curso_id)
        .join(Matricula, Matricula.seccion_id == Seccion.id)
        .where(
            Matricula.estudiante_id == estudiante.id,
            Matricula.estado == EstadoMatricula.MATRICULADO,
            Seccion.periodo_id == periodo.id,
        )
        .order_by(Curso.codigo, Seccion.codigo)
    )
    if usuario.rol == RolUsuario.DOCENTE:
        consulta = consulta.where(
            Seccion.id.in_(select(SeccionDocente.seccion_id).where(SeccionDocente.docente_id == usuario.id))
        )
    secciones = db.execute(consulta).all()
    if usuario.rol == RolUsuario.DOCENTE and not secciones:
        raise NotFoundError("Estudiante no encontrado")

    conteos = _conteos(db, usuario.institucion_id, [s.id for s, _ in secciones], estudiante.id)
    return ResumenEstudiante(
        estudiante=UsuarioResumen.model_validate(estudiante),
        periodo=PeriodoResumen.model_validate(periodo),
        politica=politica,
        cursos=[
            CursoDelEstudiante(
                seccion_id=s.id,
                seccion_codigo=s.codigo,
                curso=CursoResumen.model_validate(c),
                indicadores=calcular_indicadores(conteos.get((s.id, estudiante.id), Conteo()), politica),
            )
            for s, c in secciones
        ],
    )


def kpis_institucion(db: Session, admin: Usuario, periodo_id: uuid.UUID | None = None) -> KPIsInstitucion:
    politica = politica_de(db, admin.institucion_id)
    periodo = _resolver_periodo(db, admin.institucion_id, periodo_id)
    if periodo is None:
        return KPIsInstitucion(
            periodo=None, politica=politica, sesiones_cerradas=0,
            indicadores=calcular_indicadores(Conteo(), politica), matriculas_en_riesgo=0, secciones=[],
        )
    secciones = db.execute(
        select(Seccion, Curso)
        .join(Curso, Curso.id == Seccion.curso_id)
        .where(Seccion.institucion_id == admin.institucion_id, Seccion.periodo_id == periodo.id)
    ).all()
    lista, global_, en_riesgo = _secciones_con_indicadores(db, admin.institucion_id, secciones, politica)
    sesiones_cerradas = db.scalar(
        select(func.count(SesionClase.id)).where(
            SesionClase.seccion_id.in_([s.id for s, _ in secciones]), SesionClase.estado == EstadoSesion.FINALIZADA
        )
    ) if secciones else 0
    return KPIsInstitucion(
        periodo=PeriodoResumen.model_validate(periodo),
        politica=politica,
        sesiones_cerradas=sesiones_cerradas or 0,
        indicadores=calcular_indicadores(global_, politica),
        matriculas_en_riesgo=en_riesgo,
        secciones=lista,
    )


def reporte_docente(db: Session, docente: Usuario, periodo_id: uuid.UUID | None = None) -> ReporteDocente:
    politica = politica_de(db, docente.institucion_id)
    periodo = _resolver_periodo(db, docente.institucion_id, periodo_id)
    if periodo is None:
        return ReporteDocente(periodo=None, politica=politica, secciones=[])
    secciones = db.execute(
        select(Seccion, Curso)
        .join(Curso, Curso.id == Seccion.curso_id)
        .join(SeccionDocente, SeccionDocente.seccion_id == Seccion.id)
        .where(SeccionDocente.docente_id == docente.id, Seccion.periodo_id == periodo.id)
    ).all()
    lista, _, _ = _secciones_con_indicadores(db, docente.institucion_id, secciones, politica)
    return ReporteDocente(periodo=PeriodoResumen.model_validate(periodo), politica=politica, secciones=lista)
