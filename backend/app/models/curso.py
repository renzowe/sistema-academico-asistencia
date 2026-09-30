import uuid

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import BaseModel
from app.models.carrera import Carrera
from app.models.tenant import TenantMixin


class Curso(TenantMixin, BaseModel):
    """Curso (asignatura) de una carrera."""
    __tablename__ = "curso"
    __table_args__ = (
        UniqueConstraint("institucion_id", "codigo", name="uq_curso_institucion_codigo"),
        UniqueConstraint("id", "institucion_id", name="uq_curso_id_institucion"),
        CheckConstraint("creditos >= 0", name="creditos_no_negativos"),
        # La carrera debe pertenecer a la MISMA institución que el curso
        ForeignKeyConstraint(
            ["carrera_id", "institucion_id"],
            ["carrera.id", "carrera.institucion_id"],
            name="fk_curso_carrera_misma_institucion",
            ondelete="RESTRICT",
        ),
    )

    carrera_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    codigo: Mapped[str] = mapped_column(String(30), nullable=False)
    nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    creditos: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")

    carrera: Mapped[Carrera] = relationship(
        foreign_keys=[carrera_id], primaryjoin="Curso.carrera_id == Carrera.id", viewonly=True
    )

    def __repr__(self) -> str:
        return f"<Curso {self.codigo}>"
