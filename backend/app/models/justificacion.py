import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base_class import BaseModel
from app.models.enums import EstadoJustificacion
from app.models.tenant import TenantMixin


class Justificacion(TenantMixin, BaseModel):
    """
    Solicitud de justificación de una inasistencia o tardanza (una por registro).
    Al aprobarse, el registro de asistencia pasa a JUSTIFICADO; `estado_original`
    conserva si fue ausencia o tardanza (para reportes y auditoría).
    """
    __tablename__ = "justificacion"
    __table_args__ = (
        CheckConstraint("estado_original IN ('AUSENTE', 'TARDANZA')", name="estado_original_valido"),
        CheckConstraint(
            "(estado = 'PENDIENTE') = (fecha_resolucion IS NULL)", name="resolucion_coherente"
        ),
        ForeignKeyConstraint(
            ["asistencia_id", "institucion_id"],
            ["registro_asistencia.id", "registro_asistencia.institucion_id"],
            name="fk_justificacion_asistencia_misma_institucion",
            ondelete="RESTRICT",
        ),
    )

    asistencia_id: Mapped[uuid.UUID] = mapped_column(nullable=False, unique=True)
    motivo: Mapped[str] = mapped_column(Text, nullable=False)
    estado_original: Mapped[str] = mapped_column(String(20), nullable=False)
    estado: Mapped[EstadoJustificacion] = mapped_column(
        Enum(EstadoJustificacion, name="estado_justificacion"),
        nullable=False,
        default=EstadoJustificacion.PENDIENTE,
        server_default=EstadoJustificacion.PENDIENTE.value,
    )
    # Comprobante (opcional): clave en el almacenamiento, nunca una ruta pública
    documento_clave: Mapped[str | None] = mapped_column(String(300))
    documento_nombre: Mapped[str | None] = mapped_column(String(255))
    documento_tipo: Mapped[str | None] = mapped_column(String(100))
    documento_tamano: Mapped[int | None] = mapped_column(Integer)

    fecha_solicitud: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    revisado_por: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("usuario.id", ondelete="RESTRICT"))
    fecha_resolucion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    comentario_resolucion: Mapped[str | None] = mapped_column(Text)
