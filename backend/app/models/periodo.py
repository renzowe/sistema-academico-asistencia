from datetime import date

from sqlalchemy import Boolean, CheckConstraint, Date, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base_class import BaseModel
from app.models.tenant import TenantMixin


class PeriodoAcademico(TenantMixin, BaseModel):
    """Periodo académico (ej. '2026-I'). Solo uno puede estar vigente por institución."""
    __tablename__ = "periodo_academico"
    __table_args__ = (
        UniqueConstraint("institucion_id", "nombre", name="uq_periodo_institucion_nombre"),
        UniqueConstraint("id", "institucion_id", name="uq_periodo_id_institucion"),
        CheckConstraint("fecha_fin > fecha_inicio", name="fechas_validas"),
        # Un único periodo vigente por institución (índice único parcial)
        Index(
            "uq_periodo_actual_por_institucion",
            "institucion_id",
            unique=True,
            postgresql_where=text("es_actual"),
        ),
    )

    nombre: Mapped[str] = mapped_column(String(50), nullable=False)
    fecha_inicio: Mapped[date] = mapped_column(Date, nullable=False)
    fecha_fin: Mapped[date] = mapped_column(Date, nullable=False)
    es_actual: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )

    def __repr__(self) -> str:
        return f"<PeriodoAcademico {self.nombre}>"
