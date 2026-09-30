import uuid
from datetime import datetime

from sqlalchemy import DateTime, MetaData, Uuid, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Convención de nombres para constraints e índices: Alembic genera nombres
# deterministas y las migraciones (incluido el downgrade) son reproducibles.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """
    Clase base declarativa de SQLAlchemy para todos los modelos ORM.
    Todos los modelos deben heredar de esta clase (directamente o vía BaseModel).
    """
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class BaseModel(Base):
    """
    Base abstracta con los campos comunes de las entidades del sistema:
    id (UUID), created_at y updated_at.
    """
    __abstract__ = True

    # UUIDv7 (ordenado por tiempo): las inserciones van al final del índice de la
    # PK en lugar de repartirse al azar, lo que evita fragmentación en tablas que
    # crecen mucho (asistencias, auditoría). La aplicación siempre genera el id;
    # server_default queda como respaldo para inserciones SQL manuales (v4, ya
    # que uuidv7() solo existe desde PostgreSQL 18).
    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid7,
        server_default=text("gen_random_uuid()"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
