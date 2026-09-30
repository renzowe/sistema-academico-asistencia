import uuid

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import BaseModel
from app.models.curso import Curso
from app.models.periodo import PeriodoAcademico
from app.models.tenant import TenantMixin


class Seccion(TenantMixin, BaseModel):
    """Sección (grupo de clase) de un curso en un periodo académico."""
    __tablename__ = "seccion"
    __table_args__ = (
        UniqueConstraint("curso_id", "periodo_id", "codigo", name="uq_seccion_curso_periodo_codigo"),
        UniqueConstraint("id", "institucion_id", name="uq_seccion_id_institucion"),
        CheckConstraint("capacidad_maxima > 0", name="capacidad_positiva"),
        # Curso y periodo deben pertenecer a la MISMA institución que la sección
        ForeignKeyConstraint(
            ["curso_id", "institucion_id"],
            ["curso.id", "curso.institucion_id"],
            name="fk_seccion_curso_misma_institucion",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["periodo_id", "institucion_id"],
            ["periodo_academico.id", "periodo_academico.institucion_id"],
            name="fk_seccion_periodo_misma_institucion",
            ondelete="RESTRICT",
        ),
    )

    curso_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    periodo_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    codigo: Mapped[str] = mapped_column(String(30), nullable=False)
    capacidad_maxima: Mapped[int] = mapped_column(Integer, nullable=False)

    curso: Mapped[Curso] = relationship(
        foreign_keys=[curso_id], primaryjoin="Seccion.curso_id == Curso.id", viewonly=True
    )
    periodo: Mapped[PeriodoAcademico] = relationship(
        foreign_keys=[periodo_id],
        primaryjoin="Seccion.periodo_id == PeriodoAcademico.id",
        viewonly=True,
    )

    def __repr__(self) -> str:
        return f"<Seccion {self.codigo}>"
