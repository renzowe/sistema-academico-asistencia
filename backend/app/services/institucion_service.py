"""Lógica de gestión de instituciones (panel SUPERADMIN)."""
import math
import uuid
from datetime import date, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models import (
    Carrera,
    Curso,
    Institucion,
    Justificacion,
    Matricula,
    Seccion,
    SesionClase,
    Usuario,
)
from app.models.enums import AccionAuditoria, EstadoJustificacion, EstadoMatricula, RolUsuario
from app.schemas.common import Pagina
from app.schemas.institucion import (
    ConfiguracionInstitucion,
    configuracion_efectiva,
    InstitucionCreate,
    InstitucionesEstadisticas,
    InstitucionResponse,
    InstitucionUpdate,
    PeriodoVigente,
    ResumenInstitucional,
)
from app.services import audit_service, periodo_service, usuario_service
from app.services.auth_service import revocar_tokens_institucion

_total_usuarios = (
    select(func.count(Usuario.id))
    .where(Usuario.institucion_id == Institucion.id)
    .correlate(Institucion)
    .scalar_subquery()
)


def _respuesta(institucion: Institucion, total_usuarios: int) -> InstitucionResponse:
    respuesta = InstitucionResponse.model_validate(institucion)
    respuesta.total_usuarios = total_usuarios
    return respuesta


def _obtener(db: Session, institucion_id: uuid.UUID) -> Institucion:
    institucion = db.get(Institucion, institucion_id)
    if institucion is None:
        raise NotFoundError("Institución no encontrada")
    return institucion


def configuracion_de(db: Session, institucion_id: uuid.UUID) -> ConfiguracionInstitucion:
    """Configuración efectiva (con valores por defecto) de una institución."""
    guardada = db.scalar(select(Institucion.configuracion).where(Institucion.id == institucion_id))
    return configuracion_efectiva(guardada)


def _instantanea(institucion: Institucion) -> dict:
    return {
        "nombre": institucion.nombre,
        "slug": institucion.slug,
        "dominio": institucion.dominio,
        "logo_url": institucion.logo_url,
        "configuracion": configuracion_efectiva(institucion.configuracion).model_dump(),
    }


def asegurar_existe(db: Session, institucion_id: uuid.UUID) -> Institucion:
    """Retorna la institución o lanza 404 (usado por rutas anidadas del SUPERADMIN)."""
    return _obtener(db, institucion_id)


def _validar_slug_disponible(
    db: Session, slug: str, excluir_id: uuid.UUID | None = None
) -> None:
    consulta = select(Institucion.id).where(Institucion.slug == slug)
    if excluir_id is not None:
        consulta = consulta.where(Institucion.id != excluir_id)
    if db.scalar(consulta) is not None:
        raise ConflictError(f"El slug '{slug}' ya está en uso por otra institución")


def listar(
    db: Session,
    page: int,
    page_size: int,
    q: str | None = None,
    esta_activa: bool | None = None,
) -> Pagina[InstitucionResponse]:
    filtros = []
    if q:
        patron = f"%{q.strip()}%"
        filtros.append(or_(Institucion.nombre.ilike(patron), Institucion.slug.ilike(patron)))
    if esta_activa is not None:
        filtros.append(Institucion.esta_activa.is_(esta_activa))

    total = db.scalar(select(func.count(Institucion.id)).where(*filtros)) or 0
    filas = db.execute(
        select(Institucion, _total_usuarios)
        .where(*filtros)
        .order_by(Institucion.created_at.desc(), Institucion.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return Pagina[InstitucionResponse](
        items=[_respuesta(inst, usuarios) for inst, usuarios in filas],
        total=total,
        page=page,
        page_size=page_size,
        pages=math.ceil(total / page_size) if total else 0,
    )


def obtener(db: Session, institucion_id: uuid.UUID) -> InstitucionResponse:
    institucion = _obtener(db, institucion_id)
    total_usuarios = db.scalar(select(_total_usuarios).where(Institucion.id == institucion.id))
    return _respuesta(institucion, total_usuarios or 0)


def crear(
    db: Session, datos: InstitucionCreate, *, actor: Usuario
) -> tuple[InstitucionResponse, Usuario | None]:
    """
    Crea la institución y, opcionalmente, su primer ADMIN_INSTITUCION (misma
    transacción). Retorna también ese administrador para que el endpoint le
    envíe la invitación.
    """
    _validar_slug_disponible(db, datos.slug)

    admin = datos.admin_inicial
    if admin and db.scalar(select(Usuario.id).where(Usuario.email == admin.email)):
        raise ConflictError(f"El correo '{admin.email}' ya está registrado en la plataforma")

    institucion = Institucion(
        nombre=datos.nombre,
        slug=datos.slug,
        dominio=datos.dominio,
        logo_url=datos.logo_url,
        configuracion=datos.configuracion.model_dump(),
    )
    db.add(institucion)
    db.flush()
    audit_service.registrar(
        db, AccionAuditoria.INSTITUCION_CREADA, entidad="institucion", entidad_id=institucion.id,
        institucion_id=institucion.id, actor=actor, despues=_instantanea(institucion),
    )

    admin_creado = None
    if admin:
        admin_creado = usuario_service.crear(
            db,
            institucion.id,
            admin,
            RolUsuario.ADMIN_INSTITUCION,
            usuario_service.ROLES_SUPERADMIN,
            actor=actor,
        )

    return _respuesta(institucion, 1 if admin else 0), admin_creado


def actualizar(
    db: Session, institucion_id: uuid.UUID, datos: InstitucionUpdate, *, actor: Usuario
) -> InstitucionResponse:
    institucion = _obtener(db, institucion_id)
    _validar_slug_disponible(db, datos.slug, excluir_id=institucion.id)
    anterior = _instantanea(institucion)

    institucion.nombre = datos.nombre
    institucion.slug = datos.slug
    institucion.dominio = datos.dominio
    institucion.logo_url = datos.logo_url
    institucion.configuracion = datos.configuracion.model_dump()
    db.flush()
    db.refresh(institucion)
    antes, despues = audit_service.diferencias(anterior, _instantanea(institucion))
    if despues:
        audit_service.registrar(
            db, AccionAuditoria.INSTITUCION_ACTUALIZADA, entidad="institucion", entidad_id=institucion.id,
            institucion_id=institucion.id, actor=actor, antes=antes, despues=despues,
        )
    return obtener(db, institucion.id)


def cambiar_estado(
    db: Session, institucion_id: uuid.UUID, esta_activa: bool, *, actor: Usuario
) -> InstitucionResponse:
    """
    Activa o suspende la institución. Al suspender se revocan las sesiones
    (refresh tokens) de todos sus usuarios; login, refresh y peticiones con
    access token vigente pasan a responder 403.
    """
    institucion = _obtener(db, institucion_id)
    if institucion.esta_activa != esta_activa:
        institucion.esta_activa = esta_activa
        if not esta_activa:
            revocar_tokens_institucion(db, institucion.id)
        db.flush()
        audit_service.registrar(
            db,
            AccionAuditoria.INSTITUCION_REACTIVADA if esta_activa else AccionAuditoria.INSTITUCION_SUSPENDIDA,
            entidad="institucion", entidad_id=institucion.id, institucion_id=institucion.id, actor=actor,
            antes={"nombre": institucion.nombre, "esta_activa": not esta_activa},
            despues={"nombre": institucion.nombre, "esta_activa": esta_activa},
        )
        db.refresh(institucion)
    return obtener(db, institucion.id)


def estadisticas(db: Session) -> InstitucionesEstadisticas:
    total, activas = db.execute(
        select(
            func.count(Institucion.id),
            func.count(Institucion.id).filter(Institucion.esta_activa.is_(True)),
        )
    ).one()
    por_rol = dict(
        db.execute(
            select(Usuario.rol, func.count(Usuario.id))
            .where(Usuario.institucion_id.is_not(None))
            .group_by(Usuario.rol)
        ).all()
    )
    admin_activo = (
        select(Usuario.id)
        .where(
            Usuario.institucion_id == Institucion.id,
            Usuario.rol == RolUsuario.ADMIN_INSTITUCION,
            Usuario.esta_activo.is_(True),
        )
        .exists()
    )
    sin_administrador = db.scalar(
        select(func.count(Institucion.id)).where(Institucion.esta_activa.is_(True), ~admin_activo)
    ) or 0
    sesiones, con_actividad = db.execute(
        select(func.count(SesionClase.id), func.count(func.distinct(SesionClase.institucion_id))).where(
            SesionClase.fecha >= date.today() - timedelta(days=6)
        )
    ).one()
    return InstitucionesEstadisticas(
        total=total,
        activas=activas,
        suspendidas=total - activas,
        total_usuarios=sum(por_rol.values()),
        administradores=por_rol.get(RolUsuario.ADMIN_INSTITUCION, 0),
        docentes=por_rol.get(RolUsuario.DOCENTE, 0),
        estudiantes=por_rol.get(RolUsuario.ESTUDIANTE, 0),
        activas_sin_administrador=sin_administrador,
        sesiones_ultimos_7_dias=sesiones,
        instituciones_con_actividad=con_actividad,
    )


def resumen_institucional(db: Session, institucion_id: uuid.UUID) -> ResumenInstitucional:
    """
    Conteos del panel del administrador, todos filtrados por el tenant. Secciones
    y matrículas se cuentan en el periodo vigente (sin periodo: 0).
    """
    usuarios = dict(
        db.execute(
            select(Usuario.rol, func.count(Usuario.id))
            .where(Usuario.institucion_id == institucion_id, Usuario.esta_activo.is_(True))
            .group_by(Usuario.rol)
        ).all()
    )
    periodo = periodo_service.obtener_actual(db, institucion_id)
    secciones = matriculas = 0
    if periodo is not None:
        secciones = db.scalar(
            select(func.count(Seccion.id)).where(
                Seccion.institucion_id == institucion_id, Seccion.periodo_id == periodo.id
            )
        ) or 0
        matriculas = db.scalar(
            select(func.count(Matricula.id))
            .join(Seccion, Seccion.id == Matricula.seccion_id)
            .where(
                Matricula.institucion_id == institucion_id,
                Matricula.estado == EstadoMatricula.MATRICULADO,
                Seccion.periodo_id == periodo.id,
            )
        ) or 0
    return ResumenInstitucional(
        periodo=PeriodoVigente.model_validate(periodo) if periodo else None,
        estudiantes_activos=usuarios.get(RolUsuario.ESTUDIANTE, 0),
        docentes_activos=usuarios.get(RolUsuario.DOCENTE, 0),
        carreras_activas=db.scalar(
            select(func.count(Carrera.id)).where(
                Carrera.institucion_id == institucion_id, Carrera.esta_activa.is_(True)
            )
        ) or 0,
        cursos=db.scalar(select(func.count(Curso.id)).where(Curso.institucion_id == institucion_id)) or 0,
        secciones=secciones,
        matriculas=matriculas,
        justificaciones_pendientes=db.scalar(
            select(func.count(Justificacion.id)).where(
                Justificacion.institucion_id == institucion_id,
                Justificacion.estado == EstadoJustificacion.PENDIENTE,
            )
        ) or 0,
    )
