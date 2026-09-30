import uuid
from datetime import time

from sqlalchemy import CheckConstraint, Float, ForeignKeyConstraint, Integer, SmallInteger, String, Time
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base_class import BaseModel
from app.models.tenant import TenantMixin


class Horario(TenantMixin, BaseModel):
    """
    Bloque horario semanal de una sección, con aula y geolocalización de
    referencia opcional (usada por la validación GPS de la Fase 11).
    """
    __tablename__ = "horario"
    __table_args__ = (
        CheckConstraint("dia_semana BETWEEN 1 AND 7", name="dia_valido"),
        CheckConstraint("hora_fin > hora_inicio", name="horas_validas"),
        CheckConstraint("(latitud IS NULL) = (longitud IS NULL)", name="coordenadas_completas"),
        CheckConstraint("latitud IS NULL OR latitud BETWEEN -90 AND 90", name="latitud_valida"),
        CheckConstraint("longitud IS NULL OR longitud BETWEEN -180 AND 180", name="longitud_valida"),
        CheckConstraint("radio_metros IS NULL OR radio_metros > 0", name="radio_positivo"),
        ForeignKeyConstraint(
            ["seccion_id", "institucion_id"],
            ["seccion.id", "seccion.institucion_id"],
            name="fk_horario_seccion_misma_institucion",
            ondelete="RESTRICT",
        ),
    )

    seccion_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    dia_semana: Mapped[int] = mapped_column(SmallInteger, nullable=False)  # 1 = lunes … 7 = domingo
    hora_inicio: Mapped[time] = mapped_column(Time, nullable=False)
    hora_fin: Mapped[time] = mapped_column(Time, nullable=False)
    aula: Mapped[str | None] = mapped_column(String(100))
    latitud: Mapped[float | None] = mapped_column(Float)
    longitud: Mapped[float | None] = mapped_column(Float)
    radio_metros: Mapped[int | None] = mapped_column(Integer)
