import re
import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import RolUsuario


class InstitucionResumen(BaseModel):
    """Datos mínimos de la institución del usuario (para el perfil en sesión)."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nombre: str
    slug: str
    logo_url: str | None


class UsuarioRead(BaseModel):
    """Representación pública de un usuario (nunca incluye hashed_password)."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    institucion_id: uuid.UUID | None
    email: str
    nombres: str
    apellidos: str
    tipo_documento: str | None
    numero_documento: str | None
    rol: RolUsuario
    esta_activo: bool
    # Fase 16: la cuenta se activa con el enlace de invitación
    estado_cuenta: Literal["PENDIENTE_ACTIVACION", "ACTIVADA"]
    activado_at: datetime | None
    # Vencimiento de la invitación pendiente (None si no hay o ya se usó)
    invitacion_expira_en: datetime | None = None
    created_at: datetime
    updated_at: datetime


class UsuarioMe(UsuarioRead):
    """Perfil del usuario autenticado, con el resumen de su institución."""
    institucion: InstitucionResumen | None


# ---------------------------------------------------------------------------
# Gestión de usuarios institucionales (Fase 6)
# ---------------------------------------------------------------------------

EMAIL_REGEX = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

# Roles que un ADMIN_INSTITUCION puede crear y gestionar (matriz de permisos)
RolGestionable = Literal[RolUsuario.DOCENTE, RolUsuario.ESTUDIANTE]

PasswordField = Annotated[str, Field(min_length=8, max_length=128)]


def _texto_opcional(valor: str | None) -> str | None:
    if valor is None:
        return None
    valor = valor.strip()
    return valor or None


class UsuarioDatosBase(BaseModel):
    """Datos personales comunes con sus normalizaciones (email en minúsculas, etc.)."""
    email: str = Field(max_length=255)
    nombres: str = Field(min_length=1, max_length=120)
    apellidos: str = Field(min_length=1, max_length=120)
    tipo_documento: str | None = Field(default=None, max_length=20)
    numero_documento: str | None = Field(default=None, max_length=30)

    @field_validator("email")
    @classmethod
    def _normalizar_email(cls, valor: str) -> str:
        valor = valor.strip().lower()
        if not EMAIL_REGEX.match(valor):
            raise ValueError("Correo electrónico inválido")
        return valor

    @field_validator("nombres", "apellidos")
    @classmethod
    def _recortar(cls, valor: str) -> str:
        valor = valor.strip()
        if not valor:
            raise ValueError("Campo obligatorio")
        return valor

    @field_validator("tipo_documento", "numero_documento", mode="before")
    @classmethod
    def _opcionales(cls, valor: str | None) -> str | None:
        return _texto_opcional(valor)


class UsuarioCreate(UsuarioDatosBase):
    """Alta sin contraseña: el usuario la define con el enlace de invitación (Fase 16)."""
    rol: RolGestionable


class UsuarioUpdate(UsuarioDatosBase):
    """PUT: datos personales. El rol, el estado y la contraseña tienen su propio flujo."""


class UsuarioStatusUpdate(BaseModel):
    esta_activo: bool


class MensajeResponse(BaseModel):
    """Respuesta de acciones que solo informan (envío de correos, activación...)."""
    detail: str
