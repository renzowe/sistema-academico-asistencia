"""Esquemas de la Fase 12: justificaciones de inasistencias."""
import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.models.enums import EstadoAsistencia, EstadoJustificacion, MetodoAsistencia
from app.schemas.academico import CursoResumen, PeriodoResumen
from app.schemas.vinculos import UsuarioResumen

MOTIVO_MIN, MOTIVO_MAX = 10, 2000


class JustificacionResponse(BaseModel):
    id: uuid.UUID
    asistencia_id: uuid.UUID
    motivo: str
    estado_original: EstadoAsistencia
    estado: EstadoJustificacion
    tiene_documento: bool
    documento_nombre: str | None
    fecha_solicitud: datetime
    fecha_resolucion: datetime | None
    comentario_resolucion: str | None
    revisado_por_nombre: str | None
    # Contexto de la clase
    sesion_id: uuid.UUID
    fecha_clase: date
    curso: CursoResumen
    seccion_codigo: str
    estudiante: UsuarioResumen
    # Si quien consulta puede aprobar/rechazar (bandeja docente/admin)
    puede_resolver: bool = False


class ResolverJustificacion(BaseModel):
    decision: Literal[EstadoJustificacion.APROBADA, EstadoJustificacion.RECHAZADA]
    comentario: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _comentario_al_rechazar(self):
        self.comentario = (self.comentario or "").strip() or None
        if self.decision == EstadoJustificacion.RECHAZADA and not self.comentario:
            raise ValueError("Indique el motivo del rechazo para el estudiante")
        return self


class JustificacionResumen(BaseModel):
    id: uuid.UUID
    estado: EstadoJustificacion


class MiAsistenciaItem(BaseModel):
    """Una clase (sesión cerrada) del estudiante con su estado y opción de justificar."""
    registro_id: uuid.UUID
    sesion_id: uuid.UUID
    fecha_clase: date
    curso: CursoResumen
    seccion_codigo: str
    estado: EstadoAsistencia
    metodo: MetodoAsistencia | None
    justificacion: JustificacionResumen | None
    puede_justificar: bool
    # Último día para solicitar la justificación (si aplica)
    plazo_hasta: date | None


class MisAsistencias(BaseModel):
    periodo: PeriodoResumen | None
    items: list[MiAsistenciaItem]
