import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, Uuid, func, select, text
from sqlalchemy.orm import Mapped, column_property, mapped_column

from app.db.base_class import Base
from app.models.enums import TipoTokenCuenta
from app.models.usuario import Usuario


class TokenCuenta(Base):
    """
    Enlace de un solo uso enviado por correo (Fase 16): invitación para activar
    la cuenta o recuperación de contraseña.

    Solo se guarda el hash SHA-256 del token. `used_at` marca tanto el consumo
    como la invalidación (al emitir uno nuevo del mismo tipo, o al activar o
    restablecer): un token con used_at ya no sirve.
    """
    __tablename__ = "token_cuenta"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid7, server_default=text("gen_random_uuid()")
    )
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuario.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tipo: Mapped[TipoTokenCuenta] = mapped_column(
        Enum(TipoTokenCuenta, name="tipo_token_cuenta"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Administrador que emitió la invitación o el enlace (NULL: autoservicio "olvidé mi contraseña")
    creado_por: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("usuario.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    def __repr__(self) -> str:
        return f"<TokenCuenta {self.tipo.value} usuario={self.usuario_id} usado={self.used_at is not None}>"


# Vencimiento de la invitación pendiente (la última sin usar), para mostrar en la
# gestión de usuarios si hay que reenviarla. Diferido: solo se consulta al pedirlo.
Usuario.invitacion_expira_en = column_property(
    select(func.max(TokenCuenta.expires_at))
    .where(
        TokenCuenta.usuario_id == Usuario.id,
        TokenCuenta.tipo == TipoTokenCuenta.INVITACION,
        TokenCuenta.used_at.is_(None),
    )
    .correlate_except(TokenCuenta)
    .scalar_subquery(),
    deferred=True,
)
