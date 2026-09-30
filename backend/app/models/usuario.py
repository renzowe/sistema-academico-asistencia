import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Literal

from sqlalchemy import Boolean, CheckConstraint, DateTime, Enum, ForeignKey, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import BaseModel
from app.models.enums import RolUsuario

if TYPE_CHECKING:
    from app.models.institucion import Institucion


class Usuario(BaseModel):
    """
    Usuario de la plataforma. El email es UNIQUE global (entre todas las
    instituciones) y se almacena siempre en minúsculas.
    institucion_id es NULL únicamente para el rol SUPERADMIN.

    Activación (Fase 16): una cuenta nueva queda pendiente (activado_at NULL y
    sin contraseña) hasta que el usuario usa el enlace de invitación.
    """
    __tablename__ = "usuario"
    __table_args__ = (
        CheckConstraint("email = lower(email)", name="email_minusculas"),
        CheckConstraint(
            "(rol = 'SUPERADMIN' AND institucion_id IS NULL) OR "
            "(rol <> 'SUPERADMIN' AND institucion_id IS NOT NULL)",
            name="institucion_segun_rol",
        ),
        # Destino de FK compuestas: asignaciones y matrículas solo con usuarios
        # de la MISMA institución que la sección (Fase 8)
        UniqueConstraint("id", "institucion_id", name="uq_usuario_id_institucion"),
        # Una cuenta activada siempre tiene contraseña
        CheckConstraint("activado_at IS NULL OR hashed_password IS NOT NULL", name="activada_con_password"),
    )

    institucion_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("institucion.id", ondelete="RESTRICT"), index=True
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    hashed_password: Mapped[str | None] = mapped_column(String(255), nullable=True)
    nombres: Mapped[str] = mapped_column(String(120), nullable=False)
    apellidos: Mapped[str] = mapped_column(String(120), nullable=False)
    tipo_documento: Mapped[str | None] = mapped_column(String(20))
    numero_documento: Mapped[str | None] = mapped_column(String(30))
    rol: Mapped[RolUsuario] = mapped_column(
        Enum(RolUsuario, name="rol_usuario"), nullable=False
    )
    esta_activo: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )

    activado_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    institucion: Mapped["Institucion | None"] = relationship(back_populates="usuarios")

    @property
    def estado_cuenta(self) -> Literal["PENDIENTE_ACTIVACION", "ACTIVADA"]:
        return "ACTIVADA" if self.activado_at is not None else "PENDIENTE_ACTIVACION"

    def __repr__(self) -> str:
        return f"<Usuario {self.email} ({self.rol.value})>"
