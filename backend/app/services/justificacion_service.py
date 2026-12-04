"""
Justificaciones de inasistencias y tardanzas (Fase 12).

- El ESTUDIANTE solicita sobre sus propios registros AUSENTE/TARDANZA de sesiones
  cerradas, dentro del plazo de la institución (una solicitud por registro).
- Resuelven: el ADMIN_INSTITUCION (toda su institución) y el DOCENTE asignado a
  la sección, si la institución se lo delega.
- Al aprobar, el registro pasa a JUSTIFICADO en la misma transacción; al
  rechazar, el registro no cambia.
"""
import math
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, aliased

from app.core.exceptions import ConflictError, NotFoundError, ProhibidoError
from app.models import (
    Curso,
    Justificacion,
    RegistroAsistencia,
    Seccion,
    SeccionDocente,
    SesionClase,
    Usuario,
)
from app.models.enums import AccionAuditoria, EstadoAsistencia, EstadoJustificacion, EstadoSesion, RolUsuario
from app.schemas.academico import CursoResumen, PeriodoResumen
from app.schemas.common import Pagina
from app.schemas.justificacion import (
    JustificacionResponse,
    JustificacionResumen,
    MiAsistenciaItem,
    MisAsistencias,
    ResolverJustificacion,
)
from app.schemas.vinculos import UsuarioResumen
from app.services import audit_service, periodo_service
from app.services.almacenamiento import obtener_almacenamiento, validar_comprobante
from app.services.institucion_service import configuracion_de
from app.services.tenant_crud import guardar

ESTADOS_JUSTIFICABLES = (EstadoAsistencia.AUSENTE, EstadoAsistencia.TARDANZA)
NO_ENCONTRADA = "Justificación no encontrada"


# ---------------------------------------------------------------------------
# Regla de negocio (pura)
# ---------------------------------------------------------------------------

def plazo_hasta(fecha_clase: date, plazo_dias: int) -> date:
    return fecha_clase + timedelta(days=plazo_dias)


def motivo_no_justificable(
    estado: EstadoAsistencia,
    estado_sesion: EstadoSesion,
    ya_solicitada: bool,
    fecha_clase: date,
    plazo_dias: int,
    hoy: date,
) -> str | None:
    """None si el registro puede justificarse hoy; si no, el motivo para el estudiante."""
    if ya_solicitada:
        return "Ya presentaste una justificación para esta clase"
    if estado not in ESTADOS_JUSTIFICABLES:
        return "Solo se pueden justificar inasistencias o tardanzas"
    if estado_sesion != EstadoSesion.FINALIZADA:
        return "Podrás justificar cuando el docente cierre la sesión de clase"
    limite = plazo_hasta(fecha_clase, plazo_dias)
    if hoy > limite:
        return f"Venció el plazo para justificar esta clase (hasta el {limite:%d/%m/%Y})"
    return None


# ---------------------------------------------------------------------------
# Consultas
# ---------------------------------------------------------------------------

_Estudiante = aliased(Usuario)
_Revisor = aliased(Usuario)


def _consulta_base() -> Select:
    """Justificación con su registro, sesión, sección, curso, estudiante y revisor."""
    return (
        select(Justificacion, RegistroAsistencia, SesionClase, Seccion, Curso, _Estudiante, _Revisor)
        .join(RegistroAsistencia, RegistroAsistencia.id == Justificacion.asistencia_id)
        .join(SesionClase, SesionClase.id == RegistroAsistencia.sesion_id)
        .join(Seccion, Seccion.id == SesionClase.seccion_id)
        .join(Curso, Curso.id == Seccion.curso_id)
        .join(_Estudiante, _Estudiante.id == RegistroAsistencia.estudiante_id)
        .outerjoin(_Revisor, _Revisor.id == Justificacion.revisado_por)
    )


def _respuesta(fila, puede_resolver: bool = False) -> JustificacionResponse:
    j, _registro, sesion, seccion, curso, estudiante, revisor = fila
    return JustificacionResponse(
        id=j.id,
        asistencia_id=j.asistencia_id,
        motivo=j.motivo,
        estado_original=EstadoAsistencia(j.estado_original),
        estado=j.estado,
        tiene_documento=j.documento_clave is not None,
        documento_nombre=j.documento_nombre,
        fecha_solicitud=j.fecha_solicitud,
        fecha_resolucion=j.fecha_resolucion,
        comentario_resolucion=j.comentario_resolucion,
        revisado_por_nombre=f"{revisor.nombres} {revisor.apellidos}" if revisor else None,
        sesion_id=sesion.id,
        fecha_clase=sesion.fecha,
        curso=CursoResumen.model_validate(curso),
        seccion_codigo=seccion.codigo,
        estudiante=UsuarioResumen.model_validate(estudiante),
        puede_resolver=puede_resolver and j.estado == EstadoJustificacion.PENDIENTE,
    )


# ---------------------------------------------------------------------------
# Estudiante
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Comprobante:
    contenido: bytes
    nombre: str | None


def solicitar(
    db: Session, estudiante: Usuario, asistencia_id: uuid.UUID, motivo: str, comprobante: Comprobante | None
) -> JustificacionResponse:
    registro = db.scalar(
        select(RegistroAsistencia)
        .where(
            RegistroAsistencia.id == asistencia_id,
            RegistroAsistencia.estudiante_id == estudiante.id,
            RegistroAsistencia.institucion_id == estudiante.institucion_id,
        )
        .with_for_update()  # evita dos solicitudes simultáneas sobre el mismo registro
    )
    if registro is None:
        raise NotFoundError("Registro de asistencia no encontrado")
    sesion = db.get(SesionClase, registro.sesion_id)
    ya_solicitada = db.scalar(select(Justificacion.id).where(Justificacion.asistencia_id == registro.id)) is not None
    plazo = configuracion_de(db, registro.institucion_id).plazo_justificacion_dias
    motivo_rechazo = motivo_no_justificable(
        registro.estado, sesion.estado, ya_solicitada, sesion.fecha, plazo, date.today()
    )
    if motivo_rechazo:
        raise ConflictError(motivo_rechazo)

    if comprobante is not None:
        validar_comprobante(comprobante.contenido)  # 400 antes de escribir nada

    justificacion = Justificacion(
        institucion_id=registro.institucion_id,
        asistencia_id=registro.id,
        motivo=motivo,
        estado_original=registro.estado.value,
    )
    guardado = None
    almacenamiento = obtener_almacenamiento()
    if comprobante is not None:
        guardado = almacenamiento.guardar(f"justificaciones/{registro.institucion_id}", comprobante.contenido)
        justificacion.documento_clave = guardado.clave
        justificacion.documento_tipo = guardado.tipo_mime
        justificacion.documento_tamano = guardado.tamano_bytes
        justificacion.documento_nombre = (comprobante.nombre or "comprobante")[:255]
    db.add(justificacion)
    try:
        guardar(db, "Ya presentaste una justificación para esta clase")
    except Exception:
        # Sin registro en BD no debe quedar un archivo huérfano
        if guardado is not None:
            almacenamiento.eliminar(guardado.clave)
        raise
    return obtener(db, estudiante, justificacion.id)


def mis_solicitudes(db: Session, estudiante: Usuario) -> list[JustificacionResponse]:
    filas = db.execute(
        _consulta_base()
        .where(
            RegistroAsistencia.estudiante_id == estudiante.id,
            Justificacion.institucion_id == estudiante.institucion_id,
        )
        .order_by(Justificacion.fecha_solicitud.desc())
    ).all()
    return [_respuesta(f) for f in filas]


def mis_asistencias(
    db: Session, estudiante: Usuario, periodo_id: uuid.UUID | None = None
) -> MisAsistencias:
    """Clases cerradas del estudiante en el periodo (vigente por defecto) y si puede justificar."""
    periodo = (
        periodo_service.obtener_entidad(db, estudiante.institucion_id, periodo_id)
        if periodo_id
        else periodo_service.obtener_actual(db, estudiante.institucion_id)
    )
    if periodo is None:
        return MisAsistencias(periodo=None, items=[])

    plazo = configuracion_de(db, estudiante.institucion_id).plazo_justificacion_dias
    hoy = date.today()
    filas = db.execute(
        select(RegistroAsistencia, SesionClase, Seccion, Curso, Justificacion)
        .join(SesionClase, SesionClase.id == RegistroAsistencia.sesion_id)
        .join(Seccion, Seccion.id == SesionClase.seccion_id)
        .join(Curso, Curso.id == Seccion.curso_id)
        .outerjoin(Justificacion, Justificacion.asistencia_id == RegistroAsistencia.id)
        .where(
            RegistroAsistencia.estudiante_id == estudiante.id,
            RegistroAsistencia.institucion_id == estudiante.institucion_id,
            Seccion.periodo_id == periodo.id,
            SesionClase.estado == EstadoSesion.FINALIZADA,
        )
        .order_by(SesionClase.fecha.desc(), SesionClase.hora_apertura.desc())
    ).all()

    items = []
    for registro, sesion, seccion, curso, justificacion in filas:
        motivo = motivo_no_justificable(
            registro.estado, sesion.estado, justificacion is not None, sesion.fecha, plazo, hoy
        )
        items.append(
            MiAsistenciaItem(
                registro_id=registro.id,
                sesion_id=sesion.id,
                fecha_clase=sesion.fecha,
                curso=CursoResumen.model_validate(curso),
                seccion_codigo=seccion.codigo,
                estado=registro.estado,
                metodo=registro.metodo,
                justificacion=JustificacionResumen(id=justificacion.id, estado=justificacion.estado)
                if justificacion
                else None,
                puede_justificar=motivo is None,
                plazo_hasta=plazo_hasta(sesion.fecha, plazo) if registro.estado in ESTADOS_JUSTIFICABLES else None,
            )
        )
    return MisAsistencias(periodo=PeriodoResumen.model_validate(periodo), items=items)


# ---------------------------------------------------------------------------
# Docente / administrador
# ---------------------------------------------------------------------------

def _puede_resolver(db: Session, usuario: Usuario) -> bool:
    if usuario.rol == RolUsuario.ADMIN_INSTITUCION:
        return True
    return configuracion_de(db, usuario.institucion_id).docente_resuelve_justificaciones


def _filtro_alcance(consulta: Select, usuario: Usuario) -> Select:
    """Admin: toda la institución. Docente: solo secciones donde está asignado."""
    consulta = consulta.where(Justificacion.institucion_id == usuario.institucion_id)
    if usuario.rol == RolUsuario.DOCENTE:
        consulta = consulta.where(
            Seccion.id.in_(select(SeccionDocente.seccion_id).where(SeccionDocente.docente_id == usuario.id))
        )
    return consulta


def bandeja(
    db: Session,
    usuario: Usuario,
    estado: EstadoJustificacion | None,
    page: int,
    page_size: int,
) -> Pagina[JustificacionResponse]:
    consulta = _filtro_alcance(_consulta_base(), usuario)
    if estado is not None:
        consulta = consulta.where(Justificacion.estado == estado)
    total = db.scalar(select(func.count()).select_from(consulta.subquery())) or 0
    filas = db.execute(
        consulta.order_by(Justificacion.fecha_solicitud.asc() if estado == EstadoJustificacion.PENDIENTE
                          else Justificacion.fecha_solicitud.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    puede = _puede_resolver(db, usuario)
    return Pagina[JustificacionResponse](
        items=[_respuesta(f, puede) for f in filas],
        total=total,
        page=page,
        page_size=page_size,
        pages=math.ceil(total / page_size) if total else 0,
    )


def _fila_accesible(db: Session, usuario: Usuario, justificacion_id: uuid.UUID):
    """La justificación si el usuario puede verla (dueño, admin o docente asignado); si no, 404."""
    consulta = _consulta_base().where(Justificacion.id == justificacion_id)
    if usuario.rol == RolUsuario.ESTUDIANTE:
        consulta = consulta.where(
            RegistroAsistencia.estudiante_id == usuario.id, Justificacion.institucion_id == usuario.institucion_id
        )
    else:
        consulta = _filtro_alcance(consulta, usuario)
    fila = db.execute(consulta).first()
    if fila is None:
        raise NotFoundError(NO_ENCONTRADA)
    return fila


def obtener(db: Session, usuario: Usuario, justificacion_id: uuid.UUID) -> JustificacionResponse:
    fila = _fila_accesible(db, usuario, justificacion_id)
    puede = usuario.rol != RolUsuario.ESTUDIANTE and _puede_resolver(db, usuario)
    return _respuesta(fila, puede)


def resolver(
    db: Session, usuario: Usuario, justificacion_id: uuid.UUID, datos: ResolverJustificacion
) -> JustificacionResponse:
    _fila_accesible(db, usuario, justificacion_id)  # 404 si no está en su alcance
    if not _puede_resolver(db, usuario):
        raise ProhibidoError("La institución no delega a los docentes la resolución de justificaciones")

    justificacion = db.scalar(select(Justificacion).where(Justificacion.id == justificacion_id).with_for_update())
    if justificacion.estado != EstadoJustificacion.PENDIENTE:
        raise ConflictError("Esta justificación ya fue resuelta")

    registro = db.scalar(
        select(RegistroAsistencia).where(RegistroAsistencia.id == justificacion.asistencia_id).with_for_update()
    )
    antes = {"estado": justificacion.estado, "asistencia_id": registro.id, "estado_asistencia": registro.estado}
    if datos.decision == EstadoJustificacion.APROBADA:
        if registro.estado not in ESTADOS_JUSTIFICABLES:
            raise ConflictError(
                "La asistencia ya no figura como inasistencia o tardanza; rechace la solicitud si no aplica"
            )
        registro.estado = EstadoAsistencia.JUSTIFICADO

    justificacion.estado = EstadoJustificacion(datos.decision)
    justificacion.comentario_resolucion = datos.comentario
    justificacion.revisado_por = usuario.id
    justificacion.fecha_resolucion = datetime.now(timezone.utc)
    guardar(db, "No se pudo resolver la justificación")
    audit_service.registrar(
        db,
        AccionAuditoria.JUSTIFICACION_APROBADA
        if justificacion.estado == EstadoJustificacion.APROBADA
        else AccionAuditoria.JUSTIFICACION_RECHAZADA,
        entidad="justificacion", entidad_id=justificacion.id, institucion_id=justificacion.institucion_id,
        actor=usuario, antes=antes,
        despues={
            "estado": justificacion.estado,
            "asistencia_id": registro.id,
            "estado_asistencia": registro.estado,
            "estudiante_id": registro.estudiante_id,
            "estudiante": db.scalar(
                select(Usuario.apellidos + ", " + Usuario.nombres).where(Usuario.id == registro.estudiante_id)
            ),
            "comentario": justificacion.comentario_resolucion,
        },
    )
    db.expire_all()
    return obtener(db, usuario, justificacion_id)


@dataclass(frozen=True)
class Documento:
    contenido: bytes
    tipo_mime: str
    nombre: str


def documento(db: Session, usuario: Usuario, justificacion_id: uuid.UUID) -> Documento:
    j = _fila_accesible(db, usuario, justificacion_id)[0]
    if j.documento_clave is None:
        raise NotFoundError("La justificación no tiene comprobante adjunto")
    try:
        contenido = obtener_almacenamiento().leer(j.documento_clave)
    except FileNotFoundError:
        # El registro existe pero el archivo no (p. ej. disco efímero del hosting reiniciado):
        # respuesta controlada en lugar de un error 500
        raise NotFoundError("El archivo del comprobante ya no está disponible en el servidor") from None
    return Documento(contenido=contenido, tipo_mime=j.documento_tipo, nombre=j.documento_nombre or "comprobante")
