"""Esquemas de la Fase 9: sesiones de clase y registro manual de asistencia."""
import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import EstadoAsistencia, EstadoSesion, MetodoAsistencia, ModoGeo
from app.schemas.vinculos import UsuarioResumen

# Estados que se registran a mano; JUSTIFICADO proviene de las justificaciones (Fase 12)
EstadoManual = Literal[EstadoAsistencia.PRESENTE, EstadoAsistencia.TARDANZA, EstadoAsistencia.AUSENTE]


def _texto_opcional(valor: str | None) -> str | None:
    if valor is None:
        return None
    return valor.strip() or None


class SesionCreate(BaseModel):
    """
    Todo es opcional. Lo no indicado se completa así:
    - horario: el bloque de hoy de la sección (si existe);
    - modo de geolocalización: el por defecto de la institución;
    - coordenadas del aula: las del bloque horario;
    - radio: el del bloque horario o, si no tiene, el por defecto de la institución.
    """
    horario_id: uuid.UUID | None = None
    modo_geo: ModoGeo | None = None
    latitud_aula: float | None = Field(default=None, ge=-90, le=90)
    longitud_aula: float | None = Field(default=None, ge=-180, le=180)
    radio_permitido_metros: int | None = Field(default=None, ge=1, le=5000)

    @model_validator(mode="after")
    def _coordenadas_juntas(self):
        if (self.latitud_aula is None) != (self.longitud_aula is None):
            raise ValueError("Indique latitud y longitud del aula juntas, o ninguna")
        return self


class ResumenAsistencia(BaseModel):
    total: int = 0
    presentes: int = 0
    tardanzas: int = 0
    ausentes: int = 0
    justificados: int = 0
    # Registros precargados que nadie marcó todavía (cuentan como ausentes)
    sin_marcar: int = 0


class SesionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    seccion_id: uuid.UUID
    abierta_por_id: uuid.UUID
    horario_id: uuid.UUID | None
    fecha: date
    hora_apertura: datetime
    hora_cierre: datetime | None
    estado: EstadoSesion
    modo_geo: ModoGeo
    latitud_aula: float | None
    longitud_aula: float | None
    radio_permitido_metros: int | None
    resumen: ResumenAsistencia = Field(default_factory=ResumenAsistencia)


class AsistenciaItem(BaseModel):
    """Un estudiante matriculado y su registro en la sesión (None si aún no tiene)."""
    estudiante: UsuarioResumen
    registro_id: uuid.UUID | None
    estado: EstadoAsistencia | None
    metodo: MetodoAsistencia | None
    fecha_hora_marcado: datetime | None
    observaciones: str | None
    # Solo el resultado de la geocerca: las coordenadas del estudiante no se exponen
    distancia_metros_calculada: float | None = None
    es_valido_geo: bool | None = None


class ListaAsistencia(BaseModel):
    sesion: SesionResponse
    asistencias: list[AsistenciaItem]


class MarcaAsistencia(BaseModel):
    estudiante_id: uuid.UUID
    estado: EstadoManual
    observaciones: Annotated[str | None, AfterValidator(_texto_opcional)] = Field(default=None, max_length=500)


class MarcaMasiva(BaseModel):
    registros: list[MarcaAsistencia] = Field(min_length=1, max_length=1000)

    @field_validator("registros")
    @classmethod
    def _sin_duplicados(cls, registros: list[MarcaAsistencia]) -> list[MarcaAsistencia]:
        ids = [r.estudiante_id for r in registros]
        if len(ids) != len(set(ids)):
            raise ValueError("Un estudiante aparece más de una vez en la lista")
        return registros
