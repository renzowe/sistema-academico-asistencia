import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.models.enums import RolUsuario


class ActorAuditoria(BaseModel):
    """Quién realizó la acción. Para un ADMIN_INSTITUCION el SUPERADMIN aparece anonimizado."""
    id: uuid.UUID | None
    nombre: str
    email: str | None
    rol: RolUsuario


class InstitucionAuditoria(BaseModel):
    id: uuid.UUID
    nombre: str


class AuditoriaResponse(BaseModel):
    id: uuid.UUID
    created_at: datetime
    accion: str
    entidad_afectada: str
    entidad_id: uuid.UUID | None
    valores_anteriores: dict[str, Any] | None
    valores_nuevos: dict[str, Any] | None
    ip_address: str | None
    user_agent: str | None
    usuario: ActorAuditoria | None
    institucion: InstitucionAuditoria | None
