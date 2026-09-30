from sqlalchemy import Boolean, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base_class import BaseModel
from app.models.tenant import TenantMixin


class Carrera(TenantMixin, BaseModel):
    """Carrera o programa académico de una institución."""
    __tablename__ = "carrera"
    __table_args__ = (
        UniqueConstraint("institucion_id", "codigo", name="uq_carrera_institucion_codigo"),
        # Destino de las FK compuestas (curso -> carrera de la misma institución)
        UniqueConstraint("id", "institucion_id", name="uq_carrera_id_institucion"),
    )

    codigo: Mapped[str] = mapped_column(String(30), nullable=False)
    nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    descripcion: Mapped[str | None] = mapped_column(Text)
    esta_activa: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )

    def __repr__(self) -> str:
        return f"<Carrera {self.codigo}>"
