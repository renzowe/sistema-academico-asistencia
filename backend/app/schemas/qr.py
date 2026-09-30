"""Esquemas de la Fase 10: código QR dinámico."""
import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import EstadoAsistencia
from app.schemas.academico import CursoResumen


class QRTokenResponse(BaseModel):
    token: str
    expira_en: datetime
    vigencia_segundos: int


class UbicacionMarcado(BaseModel):
    """Posición del dispositivo en el instante del escaneo (HTML5 Geolocation)."""
    latitud: float = Field(ge=-90, le=90)
    longitud: float = Field(ge=-180, le=180)
    # Radio de incertidumbre reportado por el navegador (coords.accuracy), en metros
    precision_metros: float | None = Field(default=None, ge=0, le=100_000)


class MarcarQRRequest(BaseModel):
    token: str = Field(min_length=1, max_length=2000)
    # Omitida si la sesión no usa geolocalización o el dispositivo no pudo obtenerla
    ubicacion: UbicacionMarcado | None = None


class MarcarQRResponse(BaseModel):
    sesion_id: uuid.UUID
    estado: EstadoAsistencia
    fecha_hora_marcado: datetime | None
    # True si el estudiante ya tenía la asistencia registrada (no se modifica)
    ya_registrado: bool
    curso: CursoResumen
    seccion_codigo: str
    # Resultado de la geocerca (None si la sesión no la usa o no se aportó ubicación)
    distancia_metros: float | None = None
    es_valido_geo: bool | None = None
