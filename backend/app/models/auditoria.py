import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, String, Uuid, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base_class import Base


class Auditoria(Base):
    """
    Bitácora de eventos sensibles (Fase 14). Es de solo inserción: la API no
    expone edición ni borrado y un trigger de PostgreSQL rechaza UPDATE, DELETE
    y TRUNCATE sobre la tabla (ver migración `auditoria`).

    - `institucion_id`: tenant afectado; NULL para eventos de plataforma
      (accesos del SUPERADMIN, bloqueos de login), visibles solo para él.
    - `usuario_id`: quién realizó la acción; NULL si no hubo usuario autenticado.
    - `accion`: texto (ver AccionAuditoria) para sumar acciones sin migraciones.
    - Nunca se guardan contraseñas ni hashes en los valores.
    """
    __tablename__ = "auditoria"
    __table_args__ = (
        Index("ix_auditoria_institucion_fecha", "institucion_id", "created_at"),
        Index("ix_auditoria_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid7, server_default=text("gen_random_uuid()")
    )
    institucion_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("institucion.id", ondelete="RESTRICT"), nullable=True
    )
    usuario_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("usuario.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    accion: Mapped[str] = mapped_column(String(60), nullable=False)
    entidad_afectada: Mapped[str] = mapped_column(String(60), nullable=False)
    entidad_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    valores_anteriores: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    valores_nuevos: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    def __repr__(self) -> str:
        return f"<Auditoria {self.accion} {self.entidad_afectada}:{self.entidad_id}>"
