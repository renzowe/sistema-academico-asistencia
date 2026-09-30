"""
Lógica de autenticación: login, emisión/rotación/revocación de refresh tokens.
Los endpoints (app/api/v1/endpoints/auth.py) solo traducen HTTP <-> servicio.
"""
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    password_needs_rehash,
    verify_password,
    verify_password_dummy,
)
from app.models import RefreshToken, Usuario


class AuthError(Exception):
    """Error de autenticación; `status_code` indica la respuesta HTTP sugerida."""

    def __init__(self, detail: str, status_code: int = 401) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


MSG_CUENTA_INACTIVA = "Cuenta de usuario inactiva"
MSG_INSTITUCION_INACTIVA = "Institución inactiva o suspendida"
MSG_CUENTA_PENDIENTE = "Cuenta pendiente de activación. Revisa el correo de invitación."


def motivo_inhabilitacion(usuario: Usuario) -> str | None:
    """Mensaje si el usuario no puede operar (cuenta o institución inactiva); None si puede."""
    if usuario.institucion is not None and not usuario.institucion.esta_activa:
        return MSG_INSTITUCION_INACTIVA
    if not usuario.esta_activo:
        return MSG_CUENTA_INACTIVA
    if usuario.activado_at is None:
        return MSG_CUENTA_PENDIENTE
    return None


def autenticar(db: Session, email: str, password: str) -> Usuario:
    usuario = db.scalar(select(Usuario).where(Usuario.email == email))
    if usuario is None:
        verify_password_dummy(password)
        raise AuthError("Credenciales inválidas")
    if usuario.hashed_password is None:
        # Cuenta pendiente: aún no tiene contraseña que verificar
        verify_password_dummy(password)
        raise AuthError(motivo_inhabilitacion(usuario) or MSG_CUENTA_PENDIENTE, status_code=403)
    if not verify_password(password, usuario.hashed_password):
        raise AuthError("Credenciales inválidas")
    if motivo := motivo_inhabilitacion(usuario):
        raise AuthError(motivo, status_code=403)

    if password_needs_rehash(usuario.hashed_password):
        usuario.hashed_password = hash_password(password)
    return usuario


def emitir_access_token(usuario: Usuario) -> str:
    return create_access_token(usuario.id, usuario.rol.value, usuario.institucion_id)


def emitir_refresh_token(
    db: Session, usuario: Usuario, familia_id: uuid.UUID | None = None
) -> str:
    """
    Crea y persiste (hasheado) un nuevo refresh token. Retorna el valor en claro.
    Sin familia_id se inicia una familia nueva (login); en la rotación se hereda.
    """
    token = generate_refresh_token()
    db.add(
        RefreshToken(
            usuario_id=usuario.id,
            familia_id=familia_id or uuid.uuid4(),
            token_hash=hash_refresh_token(token),
            expires_at=datetime.now(timezone.utc)
            + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
    )
    return token


def revocar_familia(db: Session, familia_id: uuid.UUID) -> None:
    """Revoca todos los tokens de una sesión (familia), sin tocar otras sesiones."""
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.familia_id == familia_id, RefreshToken.is_revoked.is_(False))
        .values(is_revoked=True)
    )


def revocar_tokens_usuario(db: Session, usuario_id: uuid.UUID) -> None:
    """Revoca todas las sesiones de un usuario (desactivación o cambio de contraseña)."""
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.usuario_id == usuario_id, RefreshToken.is_revoked.is_(False))
        .values(is_revoked=True)
    )


def rotar_refresh_token(db: Session, token: str | None) -> tuple[Usuario, str]:
    """
    Valida el refresh token de la cookie, lo revoca y emite uno nuevo (rotación).
    Si se presenta un token ya revocado se asume posible robo y se revoca la
    familia completa de esa sesión (las demás sesiones del usuario siguen activas).
    """
    if not token:
        raise AuthError("Sesión no encontrada")

    registro = db.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == hash_refresh_token(token))
        .with_for_update()
    )
    if registro is None:
        raise AuthError("Sesión inválida")

    # Primero el estado de la cuenta: un usuario de una institución suspendida
    # recibe 403 con un motivo claro aunque su token ya haya sido revocado.
    usuario = registro.usuario
    if motivo := motivo_inhabilitacion(usuario):
        registro.is_revoked = True
        db.commit()
        raise AuthError(motivo, status_code=403)

    if registro.is_revoked:
        revocar_familia(db, registro.familia_id)
        db.commit()
        raise AuthError("Sesión revocada")
    if registro.expires_at <= datetime.now(timezone.utc):
        raise AuthError("Sesión expirada")

    registro.is_revoked = True
    nuevo_token = emitir_refresh_token(db, usuario, familia_id=registro.familia_id)
    return usuario, nuevo_token


def revocar_refresh_token(db: Session, token: str | None) -> None:
    """Revoca el refresh token indicado (logout). Es idempotente."""
    if not token:
        return
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.token_hash == hash_refresh_token(token))
        .values(is_revoked=True)
    )


def revocar_tokens_institucion(db: Session, institucion_id: uuid.UUID) -> None:
    """Revoca las sesiones activas de todos los usuarios de una institución (suspensión)."""
    usuarios_institucion = select(Usuario.id).where(Usuario.institucion_id == institucion_id)
    db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.usuario_id.in_(usuarios_institucion),
            RefreshToken.is_revoked.is_(False),
        )
        .values(is_revoked=True)
    )
