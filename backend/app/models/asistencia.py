import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, ForeignKeyConstraint, Index, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base_class import BaseModel
from app.models.enums import EstadoAsistencia, MetodoAsistencia
from app.models.tenant import TenantMixin


class RegistroAsistencia(TenantMixin, BaseModel):
    """
    Estado de asistencia de un estudiante en una sesión. Al abrir la sesión se
    precarga AUSENTE "sin marcar" (metodo y fecha_hora_marcado nulos); el
    marcado posterior registra método, momento y autor.
    """
    __tablename__ = "registro_asistencia"
    __table_args__ = (
        UniqueConstraint("sesion_id", "estudiante_id", name="uq_asistencia_sesion_estudiante"),
        # Destino de la FK compuesta de justificacion (misma institución)
        UniqueConstraint("id", "institucion_id", name="uq_asistencia_id_institucion"),
        Index("ix_asistencia_sesion_estado", "sesion_id", "estado"),
        # Fase 13: agregaciones por estudiante dentro de la institución
        Index("ix_asistencia_estudiante_institucion", "estudiante_id", "institucion_id"),
        ForeignKeyConstraint(
            ["sesion_id", "institucion_id"],
            ["sesion_clase.id", "sesion_clase.institucion_id"],
            name="fk_asistencia_sesion_misma_institucion",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["estudiante_id", "institucion_id"],
            ["usuario.id", "usuario.institucion_id"],
            name="fk_asistencia_usuario_misma_institucion",
            ondelete="RESTRICT",
        ),
    )

    sesion_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    estudiante_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    estado: Mapped[EstadoAsistencia] = mapped_column(
        Enum(EstadoAsistencia, name="estado_asistencia"), nullable=False
    )
    # Nulo mientras el registro solo fue precargado al abrir la sesión
    metodo: Mapped[MetodoAsistencia | None] = mapped_column(Enum(MetodoAsistencia, name="metodo_asistencia"))
    fecha_hora_marcado: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    marcado_por_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("usuario.id", ondelete="RESTRICT")
    )
    observaciones: Mapped[str | None] = mapped_column(Text)

    # Geolocalización capturada solo en el instante del marcado por QR y solo si la
    # sesión lo pide (plan, sección 11.3). Nulos = no se aportó o no aplica.
    latitud_marcado: Mapped[float | None] = mapped_column(Float)
    longitud_marcado: Mapped[float | None] = mapped_column(Float)
    precision_marcado_metros: Mapped[float | None] = mapped_column(Float)
    distancia_metros_calculada: Mapped[float | None] = mapped_column(Float)
    es_valido_geo: Mapped[bool | None] = mapped_column(Boolean)
