"""
Asistencia autónoma mediante código QR dinámico (Fase 10).

El QR contiene un token firmado (JWT HS256) de vigencia corta con la sesión, la
institución y la `clave_qr_rotativa` de la sesión. El QR no prueba por sí solo
presencia ni identidad: lo que permite registrar es la autenticación del
estudiante, su matrícula activa y el estado de la sesión.
"""
import hmac
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import ConflictError, NotFoundError, ProhibidoError, SolicitudInvalidaError
from app.models import (
    Curso,
    Horario,
    Matricula,
    RegistroAsistencia,
    Seccion,
    SesionClase,
    Usuario,
)
from app.models.enums import EstadoAsistencia, EstadoMatricula, EstadoSesion, MetodoAsistencia, ModoGeo, RolUsuario
from app.services.institucion_service import configuracion_de
from app.schemas.academico import CursoResumen
from app.schemas.qr import MarcarQRResponse, QRTokenResponse, UbicacionMarcado
from app.services import geo_service
from app.services.tenant_crud import guardar
from app.services.vinculo_service import docente_asignado

TIPO_TOKEN = "qr"
MSG_EXPIRADO = "Código QR expirado, escanee el código actual"
MSG_INVALIDO = "Código QR inválido"
MSG_NO_MATRICULADO = "No matriculado en este curso"


# ---------------------------------------------------------------------------
# Token (funciones puras)
# ---------------------------------------------------------------------------

def generar_clave() -> str:
    return secrets.token_hex(32)


def emitir_token(
    sesion_id: uuid.UUID,
    institucion_id: uuid.UUID,
    clave: str,
    ahora: datetime | None = None,
    modo_geo: ModoGeo = ModoGeo.DESACTIVADO,
) -> tuple[str, datetime]:
    """
    Token firmado con vigencia QR_TOKEN_TTL_SECONDS. Retorna (token, expira_en).
    Incluye el modo de geolocalización para que el celular sepa si debe pedir ubicación.
    """
    ahora = ahora or datetime.now(timezone.utc)
    expira = ahora + timedelta(seconds=settings.QR_TOKEN_TTL_SECONDS)
    claims = {
        "type": TIPO_TOKEN,
        "sid": str(sesion_id),
        "iid": str(institucion_id),
        "k": clave,
        "geo": modo_geo.value,
        "iat": int(ahora.timestamp()),
        "exp": int(expira.timestamp()),
    }
    return jwt.encode(claims, settings.SECRET_KEY, algorithm=settings.ALGORITHM), expira


@dataclass(frozen=True)
class ContenidoQR:
    sesion_id: uuid.UUID
    institucion_id: uuid.UUID
    clave: str


def verificar_token(token: str, ahora: datetime | None = None) -> ContenidoQR:
    """
    Verifica firma y vigencia (con QR_GRACIA_SEGUNDOS de tolerancia por latencia).
    Lanza 400 con mensaje de expirado o inválido.
    """
    try:
        # La expiración se valida aquí abajo para aplicar la gracia y el mensaje propio
        claims = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM], options={"verify_exp": False}
        )
        if claims.get("type") != TIPO_TOKEN:
            raise SolicitudInvalidaError(MSG_INVALIDO)
        contenido = ContenidoQR(uuid.UUID(claims["sid"]), uuid.UUID(claims["iid"]), str(claims["k"]))
        exp = int(claims["exp"])
    except (JWTError, KeyError, ValueError, TypeError):
        raise SolicitudInvalidaError(MSG_INVALIDO) from None

    ahora = ahora or datetime.now(timezone.utc)
    if ahora.timestamp() > exp + settings.QR_GRACIA_SEGUNDOS:
        raise SolicitudInvalidaError(MSG_EXPIRADO)
    return contenido


def calcular_estado(ahora: datetime, inicio_clase: datetime, tolerancia_minutos: int) -> EstadoAsistencia:
    """PRESENTE si se marca dentro de la tolerancia desde el inicio de la clase; si no, TARDANZA."""
    limite = inicio_clase + timedelta(minutes=tolerancia_minutos)
    return EstadoAsistencia.PRESENTE if ahora <= limite else EstadoAsistencia.TARDANZA


# ---------------------------------------------------------------------------
# Emisión para el docente
# ---------------------------------------------------------------------------

def token_para_docente(db: Session, docente: Usuario, sesion_id: uuid.UUID) -> QRTokenResponse:
    """Nuevo token para proyectar. Solo el docente asignado y con la sesión abierta."""
    sesion = db.scalar(
        select(SesionClase).where(
            SesionClase.id == sesion_id, SesionClase.institucion_id == docente.institucion_id
        )
    )
    if sesion is None or not docente_asignado(db, sesion.seccion_id, docente.id):
        raise NotFoundError("Sesión de clase no encontrada")
    if sesion.estado != EstadoSesion.ABIERTA:
        raise ConflictError("La sesión no está abierta")
    if sesion.clave_qr_rotativa is None:  # sesiones abiertas antes de existir el QR
        sesion.clave_qr_rotativa = generar_clave()
        guardar(db, "No se pudo preparar el código QR")

    token, expira = emitir_token(
        sesion.id, sesion.institucion_id, sesion.clave_qr_rotativa, modo_geo=sesion.modo_geo
    )
    return QRTokenResponse(token=token, expira_en=expira, vigencia_segundos=settings.QR_TOKEN_TTL_SECONDS)


# ---------------------------------------------------------------------------
# Marcado por el estudiante
# ---------------------------------------------------------------------------

def _inicio_de_clase(db: Session, sesion: SesionClase) -> datetime:
    """Inicio de referencia (hora local): el bloque horario vinculado o, si no hay, la apertura."""
    if sesion.horario_id is not None:
        horario = db.get(Horario, sesion.horario_id)
        if horario is not None:
            return datetime.combine(sesion.fecha, horario.hora_inicio)
    return sesion.hora_apertura.astimezone().replace(tzinfo=None)


def _tolerancia(db: Session, institucion_id: uuid.UUID) -> int:
    return configuracion_de(db, institucion_id).tolerancia_tardanza_minutos


def marcar(
    db: Session, estudiante: Usuario, token: str, ubicacion: UbicacionMarcado | None = None
) -> MarcarQRResponse:
    if estudiante.rol != RolUsuario.ESTUDIANTE:  # defensa adicional al RBAC del endpoint
        raise ProhibidoError(MSG_NO_MATRICULADO)
    contenido = verificar_token(token)

    # Un código de otra institución se trata igual que uno de un curso ajeno
    if contenido.institucion_id != estudiante.institucion_id:
        raise ProhibidoError(MSG_NO_MATRICULADO)
    sesion = db.scalar(
        select(SesionClase)
        .where(SesionClase.id == contenido.sesion_id, SesionClase.institucion_id == estudiante.institucion_id)
        .with_for_update()  # serializa con el cierre de la sesión
    )
    if sesion is None:
        raise SolicitudInvalidaError(MSG_INVALIDO)
    if sesion.estado != EstadoSesion.ABIERTA:
        raise ConflictError("La sesión de clase ya no está abierta")
    if sesion.clave_qr_rotativa is None or not hmac.compare_digest(sesion.clave_qr_rotativa, contenido.clave):
        raise SolicitudInvalidaError(MSG_INVALIDO)

    matriculado = db.scalar(
        select(Matricula.id).where(
            Matricula.seccion_id == sesion.seccion_id,
            Matricula.estudiante_id == estudiante.id,
            Matricula.estado == EstadoMatricula.MATRICULADO,
        )
    )
    if matriculado is None:
        raise ProhibidoError(MSG_NO_MATRICULADO)

    registro = db.scalar(
        select(RegistroAsistencia).where(
            RegistroAsistencia.sesion_id == sesion.id, RegistroAsistencia.estudiante_id == estudiante.id
        )
    )
    ya_registrado = (
        registro is not None
        and registro.fecha_hora_marcado is not None
        and registro.estado != EstadoAsistencia.AUSENTE
    )
    geo = geo_service.ResultadoGeo()
    if not ya_registrado:
        # Geocerca: en modo OBLIGATORIO rechaza (400) antes de escribir nada
        geo = geo_service.evaluar(
            sesion.modo_geo,
            sesion.latitud_aula,
            sesion.longitud_aula,
            sesion.radio_permitido_metros,
            geo_service.Ubicacion(ubicacion.latitud, ubicacion.longitud, ubicacion.precision_metros)
            if ubicacion
            else None,
        )
        estado = calcular_estado(datetime.now(), _inicio_de_clase(db, sesion), _tolerancia(db, sesion.institucion_id))
        sentencia = insert(RegistroAsistencia).values(
            institucion_id=sesion.institucion_id,
            sesion_id=sesion.id,
            estudiante_id=estudiante.id,
            estado=estado,
            metodo=MetodoAsistencia.QR_DINAMICO,
            fecha_hora_marcado=func.now(),
            marcado_por_id=estudiante.id,
            latitud_marcado=geo.latitud,
            longitud_marcado=geo.longitud,
            precision_marcado_metros=geo.precision_metros,
            distancia_metros_calculada=geo.distancia_metros,
            es_valido_geo=geo.es_valido,
        )
        db.execute(
            sentencia.on_conflict_do_update(
                constraint="uq_asistencia_sesion_estudiante",
                set_={
                    "estado": sentencia.excluded.estado,
                    "metodo": sentencia.excluded.metodo,
                    "fecha_hora_marcado": sentencia.excluded.fecha_hora_marcado,
                    "marcado_por_id": sentencia.excluded.marcado_por_id,
                    "latitud_marcado": sentencia.excluded.latitud_marcado,
                    "longitud_marcado": sentencia.excluded.longitud_marcado,
                    "precision_marcado_metros": sentencia.excluded.precision_marcado_metros,
                    "distancia_metros_calculada": sentencia.excluded.distancia_metros_calculada,
                    "es_valido_geo": sentencia.excluded.es_valido_geo,
                    "updated_at": func.now(),
                },
            )
        )
        guardar(db, "No se pudo registrar la asistencia")
        db.expire_all()
        registro = db.scalar(
            select(RegistroAsistencia).where(
                RegistroAsistencia.sesion_id == sesion.id, RegistroAsistencia.estudiante_id == estudiante.id
            )
        )

    seccion, curso = db.execute(
        select(Seccion, Curso).join(Curso, Curso.id == Seccion.curso_id).where(Seccion.id == sesion.seccion_id)
    ).one()
    return MarcarQRResponse(
        sesion_id=sesion.id,
        estado=registro.estado,
        fecha_hora_marcado=registro.fecha_hora_marcado,
        ya_registrado=ya_registrado,
        curso=CursoResumen.model_validate(curso),
        seccion_codigo=seccion.codigo,
        distancia_metros=registro.distancia_metros_calculada,
        es_valido_geo=registro.es_valido_geo,
    )
