import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKeyConstraint, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import BaseModel
from app.models.enums import EstadoMatricula
from app.models.tenant import TenantMixin
from app.models.usuario import Usuario


class Matricula(TenantMixin, BaseModel):
    """
    Inscripción de un estudiante en una sección. Retirar no borra el registro
    (estado RETIRADO) para conservar el historial de asistencia.
    """
    __tablename__ = "matricula"
    __table_args__ = (
        UniqueConstraint("seccion_id", "estudiante_id", name="uq_matricula_seccion_estudiante"),
        ForeignKeyConstraint(
            ["seccion_id", "institucion_id"],
            ["seccion.id", "seccion.institucion_id"],
            name="fk_matricula_seccion_misma_institucion",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["estudiante_id", "institucion_id"],
            ["usuario.id", "usuario.institucion_id"],
            name="fk_matricula_usuario_misma_institucion",
            ondelete="RESTRICT",
        ),
    )

    seccion_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    estudiante_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    estado: Mapped[EstadoMatricula] = mapped_column(
        Enum(EstadoMatricula, name="estado_matricula"),
        nullable=False,
        default=EstadoMatricula.MATRICULADO,
        server_default=EstadoMatricula.MATRICULADO.value,
    )
    fecha_matricula: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    estudiante: Mapped[Usuario] = relationship(
        foreign_keys=[estudiante_id], primaryjoin="Matricula.estudiante_id == Usuario.id", viewonly=True
    )
