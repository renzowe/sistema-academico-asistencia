from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalizar_email(cls, valor: str) -> str:
        # Los emails se almacenan en minúsculas (restricción de la tabla usuario)
        return valor.strip().lower()


class TokenResponse(BaseModel):
    """Respuesta de login/refresh. El refresh token viaja solo en la cookie HttpOnly."""
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(description="Vigencia del access token en segundos")


# ---------------------------------------------------------------------------
# Activación de cuentas y recuperación de contraseña (Fase 16)
# ---------------------------------------------------------------------------

TokenEnlace = Field(min_length=20, max_length=200)


class TokenRequest(BaseModel):
    token: str = TokenEnlace


class NuevaPasswordRequest(BaseModel):
    token: str = TokenEnlace
    password: str = Field(min_length=8, max_length=128)


class OlvidePasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)

    @field_validator("email")
    @classmethod
    def normalizar_email(cls, valor: str) -> str:
        return valor.strip().lower()


class EnlaceInfo(BaseModel):
    """Datos mínimos para que la página de activación/restablecimiento muestre a quién pertenece el enlace."""
    tipo: Literal["INVITACION", "RECUPERACION"]
    nombres: str
    email: str = Field(description="Correo enmascarado (a***@dominio)")
    institucion: str | None
    expira_en: datetime
