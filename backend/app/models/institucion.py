from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import BaseModel

if TYPE_CHECKING:
    from app.models.usuario import Usuario


# Valores por defecto de la configuración institucional (campo JSONB).
# Cada institución puede sobrescribirlos (Fase 5 / Fase 13).
CONFIGURACION_INSTITUCION_DEFAULT: dict[str, Any] = {
    "tolerancia_tardanza_minutos": 10,
    "umbral_inasistencia": 30,
    "modo_geo_por_defecto": "DESACTIVADO",
    "radio_geo_por_defecto_metros": 50,
    # Fase 12: días desde la fecha de la clase para solicitar una justificación
    "plazo_justificacion_dias": 7,
    # Fase 12: si los docentes pueden dictaminar justificaciones de sus secciones
    "docente_resuelve_justificaciones": True,
    # Fase 13: cuántas tardanzas equivalen a una falta (0 = no se acumulan)
    "tardanzas_por_falta": 0,
}


class Institucion(BaseModel):
    """Entidad tenant: cada institución educativa registrada en la plataforma."""
    __tablename__ = "institucion"

    nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    dominio: Mapped[str | None] = mapped_column(String(255))
    logo_url: Mapped[str | None] = mapped_column(String(500))
    esta_activa: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    configuracion: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )

    usuarios: Mapped[list["Usuario"]] = relationship(back_populates="institucion")

    def __repr__(self) -> str:
        return f"<Institucion {self.slug}>"
