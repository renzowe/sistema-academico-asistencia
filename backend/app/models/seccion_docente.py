import uuid

from sqlalchemy import Boolean, ForeignKeyConstraint, Index, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import BaseModel
from app.models.tenant import TenantMixin
from app.models.usuario import Usuario


class SeccionDocente(TenantMixin, BaseModel):
    """Asignación de un docente (titular o auxiliar) a una sección."""
    __tablename__ = "seccion_docente"
    __table_args__ = (
        UniqueConstraint("seccion_id", "docente_id", name="uq_seccion_docente"),
        # Un único titular por sección
        Index(
            "uq_seccion_un_titular",
            "seccion_id",
            unique=True,
            postgresql_where=text("es_titular"),
        ),
        ForeignKeyConstraint(
            ["seccion_id", "institucion_id"],
            ["seccion.id", "seccion.institucion_id"],
            name="fk_seccion_docente_seccion_misma_institucion",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["docente_id", "institucion_id"],
            ["usuario.id", "usuario.institucion_id"],
            name="fk_seccion_docente_usuario_misma_institucion",
            ondelete="RESTRICT",
        ),
    )

    seccion_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    docente_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    es_titular: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )

    docente: Mapped[Usuario] = relationship(
        foreign_keys=[docente_id], primaryjoin="SeccionDocente.docente_id == Usuario.id", viewonly=True
    )
