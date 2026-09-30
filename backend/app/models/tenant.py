import uuid

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, declared_attr, mapped_column


class TenantMixin:
    """
    Columna `institucion_id` obligatoria e indexada para las entidades de una
    institución (plan, sección 8.1). La integridad entre entidades del mismo
    tenant se refuerza con llaves foráneas compuestas (id, institucion_id).
    """

    @declared_attr
    def institucion_id(cls) -> Mapped[uuid.UUID]:
        return mapped_column(
            ForeignKey("institucion.id", ondelete="RESTRICT"), nullable=False, index=True
        )
