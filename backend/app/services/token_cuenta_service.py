"""
Enlaces de un solo uso para activar cuentas y recuperar contraseñas (Fase 16).

- El token es opaco (256 bits); en la base de datos solo se guarda su SHA-256.
- Un token vigente por propósito: emitir uno nuevo invalida los anteriores del
  mismo tipo para ese usuario.
- El consumo es atómico (UPDATE ... WHERE used_at IS NULL AND expires_at > now()),
  así dos peticiones simultáneas con el mismo enlace no pueden usarlo dos veces.
- Todos los errores de enlace son genéricos: no revelan si el token existió,
  venció o ya se usó.
- Este servicio construye los correos (Mensaje) pero no los envía: el endpoint
  los despacha después de confirmar la transacción.
"""
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import ConflictError, DemasiadasSolicitudesError, SolicitudInvalidaError
from app.core.rate_limit import limitador_cuentas
from app.core.security import generar_token_cuenta, hash_password, hash_token
from app.models import TokenCuenta, Usuario
from app.models.enums import AccionAuditoria, TipoTokenCuenta
from app.services import audit_service
from app.services.auth_service import revocar_tokens_usuario
from app.services.email import Mensaje, plantillas

MSG_ENLACE_INVALIDO = "El enlace no es válido, ya fue utilizado o venció. Solicita uno nuevo."
RUTA_FRONTEND = {
    TipoTokenCuenta.INVITACION: "/activar-cuenta",
    TipoTokenCuenta.RECUPERACION: "/restablecer-password",
}


@dataclass(frozen=True)
class EnlaceValido:
    tipo: TipoTokenCuenta
    usuario: Usuario
    expira_en: datetime


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


def enmascarar_email(email: str) -> str:
    """ana.perez@uni.edu -> a***@uni.edu (para mostrar sin exponer el correo completo)."""
    local, _, dominio = email.partition("@")
    return f"{local[:1]}***@{dominio}"


def motivo_bloqueo(usuario: Usuario) -> str | None:
    """Estados que impiden activar, restablecer o recibir enlaces."""
    if not usuario.esta_activo:
        return "El usuario está desactivado"
    if usuario.institucion is not None and not usuario.institucion.esta_activa:
        return "La institución está suspendida"
    return None


def _invalidar_pendientes(db: Session, usuario_id: uuid.UUID, tipo: TipoTokenCuenta | None = None) -> None:
    condiciones = [TokenCuenta.usuario_id == usuario_id, TokenCuenta.used_at.is_(None)]
    if tipo is not None:
        condiciones.append(TokenCuenta.tipo == tipo)
    db.execute(update(TokenCuenta).where(*condiciones).values(used_at=_ahora()))


def invalidar_enlaces(db: Session, usuario: Usuario) -> None:
    """Anula todos los enlaces pendientes (p. ej. si se corrige su correo)."""
    _invalidar_pendientes(db, usuario.id)
    db.expire(usuario, ["invitacion_expira_en"])


def _emitir(db: Session, usuario: Usuario, tipo: TipoTokenCuenta, creado_por: Usuario | None) -> tuple[str, datetime]:
    _invalidar_pendientes(db, usuario.id, tipo)
    vigencia = (
        timedelta(hours=settings.INVITACION_EXPIRE_HOURS)
        if tipo == TipoTokenCuenta.INVITACION
        else timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES)
    )
    token = generar_token_cuenta()
    expira = _ahora() + vigencia
    db.add(TokenCuenta(
        usuario_id=usuario.id, tipo=tipo, token_hash=hash_token(token), expires_at=expira,
        creado_por=creado_por.id if creado_por else None,
    ))
    db.flush()
    db.expire(usuario, ["invitacion_expira_en"])
    return token, expira


def _enlace(tipo: TipoTokenCuenta, token: str) -> str:
    # El token viaja en el fragmento (#): no llega a logs de servidores ni a la cabecera Referer
    return f"{settings.frontend_url}{RUTA_FRONTEND[tipo]}#token={token}"


def _limitar_reenvios(usuario: Usuario) -> None:
    clave = f"reenvio:{usuario.id}"
    ventana = settings.RECUPERACION_VENTANA_SEGUNDOS
    if limitador_cuentas.segundos_bloqueo(clave, settings.REENVIOS_MAX_POR_USUARIO, ventana):
        raise DemasiadasSolicitudesError("Se enviaron demasiados correos a este usuario. Intente más tarde.")
    limitador_cuentas.registrar_fallo(clave, settings.REENVIOS_MAX_POR_USUARIO, ventana)


# ---------------------------------------------------------------------------
# Emisión
# ---------------------------------------------------------------------------

def invitar(db: Session, usuario: Usuario, actor: Usuario, *, reenvio: bool = False) -> Mensaje:
    """Invitación de activación (alta de usuario o reenvío por un administrador)."""
    if usuario.activado_at is not None:
        raise ConflictError("La cuenta ya está activada; envíe un enlace de restablecimiento de contraseña")
    if motivo := motivo_bloqueo(usuario):
        raise ConflictError(f"No se puede enviar la invitación: {motivo.lower()}")
    if reenvio:
        _limitar_reenvios(usuario)
    token, expira = _emitir(db, usuario, TipoTokenCuenta.INVITACION, actor)
    audit_service.registrar(
        db, AccionAuditoria.INVITACION_REENVIADA if reenvio else AccionAuditoria.INVITACION_ENVIADA,
        entidad="usuario", entidad_id=usuario.id, institucion_id=usuario.institucion_id, actor=actor,
        despues={"email": usuario.email, "expira_en": expira},
    )
    return plantillas.invitacion(
        para=usuario.email, nombres=usuario.nombres, rol=usuario.rol.value,
        institucion=usuario.institucion.nombre if usuario.institucion else None,
        enlace=_enlace(TipoTokenCuenta.INVITACION, token), expira=expira, horas=settings.INVITACION_EXPIRE_HOURS,
    )


def enviar_recuperacion(db: Session, usuario: Usuario, actor: Usuario | None) -> Mensaje:
    """Enlace para definir una nueva contraseña. `actor` None = autoservicio (olvidé mi contraseña)."""
    if usuario.activado_at is None:
        raise ConflictError("La cuenta está pendiente de activación; reenvíe la invitación")
    if motivo := motivo_bloqueo(usuario):
        raise ConflictError(f"No se puede enviar el enlace: {motivo.lower()}")
    if actor is not None:
        _limitar_reenvios(usuario)
    token, expira = _emitir(db, usuario, TipoTokenCuenta.RECUPERACION, actor)
    audit_service.registrar(
        db, AccionAuditoria.RECUPERACION_SOLICITADA, entidad="usuario", entidad_id=usuario.id,
        institucion_id=usuario.institucion_id, actor=actor,
        despues={"email": usuario.email, "origen": "administrador" if actor else "autoservicio", "expira_en": expira},
    )
    return plantillas.recuperacion(
        para=usuario.email, nombres=usuario.nombres, enlace=_enlace(TipoTokenCuenta.RECUPERACION, token),
        expira=expira, minutos=settings.PASSWORD_RESET_EXPIRE_MINUTES,
    )


def solicitar_recuperacion(db: Session, email: str) -> Mensaje | None:
    """
    "Olvidé mi contraseña": solo hay correo si la cuenta existe, está activada y
    habilitada. El llamador responde igual en todos los casos.
    """
    usuario = db.scalar(select(Usuario).where(Usuario.email == email))
    if usuario is None or usuario.activado_at is None or motivo_bloqueo(usuario):
        return None
    return enviar_recuperacion(db, usuario, None)


# ---------------------------------------------------------------------------
# Verificación y consumo
# ---------------------------------------------------------------------------

def _usable_para(usuario: Usuario, tipo: TipoTokenCuenta) -> bool:
    if motivo_bloqueo(usuario):
        return False
    # Una invitación solo activa cuentas pendientes; la recuperación, solo cuentas activadas
    return (usuario.activado_at is None) == (tipo == TipoTokenCuenta.INVITACION)


def verificar(db: Session, token: str) -> EnlaceValido:
    """Valida el enlace sin consumirlo (la página lo usa para mostrar a quién pertenece)."""
    registro = db.scalar(
        select(TokenCuenta).where(
            TokenCuenta.token_hash == hash_token(token),
            TokenCuenta.used_at.is_(None),
            TokenCuenta.expires_at > _ahora(),
        )
    )
    usuario = db.get(Usuario, registro.usuario_id) if registro else None
    if registro is None or usuario is None or not _usable_para(usuario, registro.tipo):
        raise SolicitudInvalidaError(MSG_ENLACE_INVALIDO)
    return EnlaceValido(tipo=registro.tipo, usuario=usuario, expira_en=registro.expires_at)


def _consumir(db: Session, token: str, tipo: TipoTokenCuenta) -> Usuario:
    # Savepoint: si el usuario no puede usar el enlace (desactivado, institución
    # suspendida...), se deshace el UPDATE y el enlace NO queda gastado
    with db.begin_nested():
        usuario_id = db.scalar(
            update(TokenCuenta)
            .where(
                TokenCuenta.token_hash == hash_token(token),
                TokenCuenta.tipo == tipo,
                TokenCuenta.used_at.is_(None),
                TokenCuenta.expires_at > _ahora(),
            )
            .values(used_at=_ahora())
            .returning(TokenCuenta.usuario_id)
        )
        usuario = db.get(Usuario, usuario_id, with_for_update=True) if usuario_id else None
        if usuario is None or not _usable_para(usuario, tipo):
            raise SolicitudInvalidaError(MSG_ENLACE_INVALIDO)
    return usuario


def _cerrar_todo(db: Session, usuario: Usuario) -> None:
    """Tras activar o restablecer: fuera las sesiones previas y los demás enlaces pendientes."""
    revocar_tokens_usuario(db, usuario.id)
    _invalidar_pendientes(db, usuario.id)


def activar(db: Session, token: str, password: str) -> Usuario:
    usuario = _consumir(db, token, TipoTokenCuenta.INVITACION)
    usuario.hashed_password = hash_password(password)
    usuario.activado_at = _ahora()
    _cerrar_todo(db, usuario)
    audit_service.registrar(
        db, AccionAuditoria.CUENTA_ACTIVADA, entidad="usuario", entidad_id=usuario.id,
        institucion_id=usuario.institucion_id, actor=usuario, despues={"email": usuario.email},
    )
    db.flush()
    return usuario


def restablecer(db: Session, token: str, password: str) -> Usuario:
    usuario = _consumir(db, token, TipoTokenCuenta.RECUPERACION)
    usuario.hashed_password = hash_password(password)
    _cerrar_todo(db, usuario)
    # Solo se deja constancia del hecho; la contraseña nunca se registra
    audit_service.registrar(
        db, AccionAuditoria.PASSWORD_RESTABLECIDA, entidad="usuario", entidad_id=usuario.id,
        institucion_id=usuario.institucion_id, actor=usuario,
        despues={"email": usuario.email, "sesiones_revocadas": True},
    )
    db.flush()
    return usuario
