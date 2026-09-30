import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import BaseModel
from app.models.enums import EstadoSesion, ModoGeo
from app.models.seccion import Seccion
from app.models.tenant import TenantMixin


class SesionClase(TenantMixin, BaseModel):
    """
    Sesión (clase dictada) de una sección. Mientras está ABIERTA se registra la
    asistencia; al FINALIZAR los estados quedan fijados para el docente.
    La geocerca (Fase 11) define si el marcado por QR exige ubicación y dónde.
    """
    __tablename__ = "sesion_clase"
    __table_args__ = (
        UniqueConstraint("id", "institucion_id", name="uq_sesion_id_institucion"),
        CheckConstraint("hora_cierre IS NULL OR hora_cierre >= hora_apertura", name="cierre_posterior"),
        # Con geolocalización activa, el punto del aula y el radio son obligatorios
        CheckConstraint(
            "modo_geo = 'DESACTIVADO' OR "
            "(latitud_aula IS NOT NULL AND longitud_aula IS NOT NULL AND radio_permitido_metros IS NOT NULL)",
            name="geocerca_completa",
        ),
        CheckConstraint("latitud_aula IS NULL OR latitud_aula BETWEEN -90 AND 90", name="latitud_aula_valida"),
        CheckConstraint("longitud_aula IS NULL OR longitud_aula BETWEEN -180 AND 180", name="longitud_aula_valida"),
        CheckConstraint("radio_permitido_metros IS NULL OR radio_permitido_metros > 0", name="radio_positivo"),
        # Una única sesión abierta por sección
        Index(
            "uq_sesion_abierta_por_seccion",
            "seccion_id",
            unique=True,
            postgresql_where=text("estado = 'ABIERTA'"),
        ),
        ForeignKeyConstraint(
            ["seccion_id", "institucion_id"],
            ["seccion.id", "seccion.institucion_id"],
            name="fk_sesion_seccion_misma_institucion",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["abierta_por_id", "institucion_id"],
            ["usuario.id", "usuario.institucion_id"],
            name="fk_sesion_usuario_misma_institucion",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["horario_id"], ["horario.id"], name="fk_sesion_horario", ondelete="SET NULL"
        ),
    )

    seccion_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    # Docente (o administrador) que abrió la sesión
    abierta_por_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    horario_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    fecha: Mapped[date] = mapped_column(Date, nullable=False)
    hora_apertura: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    hora_cierre: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    estado: Mapped[EstadoSesion] = mapped_column(
        Enum(EstadoSesion, name="estado_sesion"),
        nullable=False,
        default=EstadoSesion.ABIERTA,
        server_default=EstadoSesion.ABIERTA.value,
    )

    # Secreto aleatorio incluido (firmado) en cada token QR de la sesión. Se genera
    # al abrir y se borra al cerrar: todos los códigos emitidos quedan invalidados.
    clave_qr_rotativa: Mapped[str | None] = mapped_column(String(64))

    # Geocerca (Fase 11)
    modo_geo: Mapped[ModoGeo] = mapped_column(
        Enum(ModoGeo, name="modo_geo"),
        nullable=False,
        default=ModoGeo.DESACTIVADO,
        server_default=ModoGeo.DESACTIVADO.value,
    )
    latitud_aula: Mapped[float | None] = mapped_column(Float)
    longitud_aula: Mapped[float | None] = mapped_column(Float)
    radio_permitido_metros: Mapped[int | None] = mapped_column(Integer)

    seccion: Mapped[Seccion] = relationship(
        foreign_keys=[seccion_id], primaryjoin="SesionClase.seccion_id == Seccion.id", viewonly=True
    )
