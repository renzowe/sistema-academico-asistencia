import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from jose import JWTError, jwt

from app.core.config import settings

# ---------------------------------------------------------------------------
# Contraseñas (Argon2id)
# ---------------------------------------------------------------------------
_password_hasher = PasswordHasher()

# Hash de referencia para igualar el tiempo de respuesta cuando el email no
# existe (dificulta enumerar usuarios midiendo la latencia del login).
_DUMMY_HASH = _password_hasher.hash(secrets.token_urlsafe(16))


def hash_password(password: str) -> str:
    """Genera el hash Argon2id de una contraseña en texto plano."""
    return _password_hasher.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    """Verifica una contraseña contra su hash Argon2. Nunca lanza excepción."""
    try:
        return _password_hasher.verify(hashed_password, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def verify_password_dummy(password: str) -> None:
    """Consume el mismo tiempo que una verificación real (usuario inexistente)."""
    verify_password(password, _DUMMY_HASH)


def password_needs_rehash(hashed_password: str) -> bool:
    """Indica si el hash fue generado con parámetros desactualizados."""
    return _password_hasher.check_needs_rehash(hashed_password)


# ---------------------------------------------------------------------------
# Access token (JWT firmado, se entrega en el cuerpo y vive en memoria)
# ---------------------------------------------------------------------------
ACCESS_TOKEN_TYPE = "access"


def create_access_token(
    usuario_id: uuid.UUID, rol: str, institucion_id: uuid.UUID | None
) -> str:
    """Emite un JWT firmado con los claims sub, role, institucion_id y exp."""
    ahora = datetime.now(timezone.utc)
    claims: dict[str, Any] = {
        "sub": str(usuario_id),
        "role": rol,
        "institucion_id": str(institucion_id) if institucion_id else None,
        "type": ACCESS_TOKEN_TYPE,
        "iat": ahora,
        "exp": ahora + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    }
    return jwt.encode(claims, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any] | None:
    """
    Verifica firma y expiración del JWT. Retorna los claims o None si el token
    es inválido, está expirado o no es un access token.
    """
    try:
        claims = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        return None
    if claims.get("type") != ACCESS_TOKEN_TYPE or not claims.get("sub"):
        return None
    return claims


# ---------------------------------------------------------------------------
# Refresh token (valor opaco aleatorio en cookie HttpOnly; en BD solo su hash)
# ---------------------------------------------------------------------------

def generate_refresh_token() -> str:
    """Genera un refresh token opaco de 512 bits de entropía."""
    return secrets.token_urlsafe(64)


def generar_token_cuenta() -> str:
    """Token opaco de un solo uso para enlaces de activación/recuperación (256 bits)."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """SHA-256 de un token opaco: en la base de datos nunca se guarda el valor en claro."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def hash_refresh_token(token: str) -> str:
    """SHA-256 del refresh token (suficiente: el token es aleatorio de alta entropía)."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
