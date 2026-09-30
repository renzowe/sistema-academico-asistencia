import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import BaseModel

if TYPE_CHECKING:
    from app.models.usuario import Usuario


class RefreshToken(BaseModel):
    """
    Refresh token emitido en la cookie HttpOnly. Solo se almacena el hash
    SHA-256 del token: el valor en claro nunca se persiste en la base de datos.

    familia_id agrupa todos los tokens de una misma sesión (login): cada
    rotación hereda la familia. Si se reutiliza un token ya rotado, se revoca
    solo esa familia, sin afectar otras sesiones del usuario.
    """
    __tablename__ = "refresh_token"

    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuario.id", ondelete="CASCADE"), nullable=False, index=True
    )
    familia_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_revoked: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )

    usuario: Mapped["Usuario"] = relationship()

    def __repr__(self) -> str:
        return f"<RefreshToken usuario={self.usuario_id} revocado={self.is_revoked}>"
