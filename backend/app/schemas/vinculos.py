"""Esquemas de la Fase 8: asignaciones docentes, matrículas, horarios y "mis cursos"."""
import uuid
from datetime import datetime, time
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.models.enums import EstadoMatricula
from app.schemas.academico import CursoResumen, PeriodoResumen


def _texto_opcional(valor: str | None) -> str | None:
    if valor is None:
        return None
    return valor.strip() or None


class UsuarioResumen(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nombres: str
    apellidos: str
    email: str
    numero_documento: str | None
    esta_activo: bool


# ---------------------------------------------------------------------------
# Asignación de docentes
# ---------------------------------------------------------------------------

class AsignacionDocenteCreate(BaseModel):
    docente_id: uuid.UUID
    es_titular: bool = False


class AsignacionDocenteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    seccion_id: uuid.UUID
    es_titular: bool
    docente: UsuarioResumen
    created_at: datetime


# ---------------------------------------------------------------------------
# Matrículas
# ---------------------------------------------------------------------------

class MatriculaCreate(BaseModel):
    estudiante_id: uuid.UUID


class MatriculaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    seccion_id: uuid.UUID
    estado: EstadoMatricula
    fecha_matricula: datetime
    estudiante: UsuarioResumen


# ---------------------------------------------------------------------------
# Horarios
# ---------------------------------------------------------------------------

class HorarioCreate(BaseModel):
    dia_semana: int = Field(ge=1, le=7, description="1 = lunes … 7 = domingo")
    hora_inicio: time
    hora_fin: time
    aula: Annotated[str | None, AfterValidator(_texto_opcional)] = Field(default=None, max_length=100)
    latitud: float | None = Field(default=None, ge=-90, le=90)
    longitud: float | None = Field(default=None, ge=-180, le=180)
    radio_metros: int | None = Field(default=None, ge=1, le=5000)

    @model_validator(mode="after")
    def _validar(self):
        if self.hora_fin <= self.hora_inicio:
            raise ValueError("La hora de fin debe ser posterior a la hora de inicio")
        if (self.latitud is None) != (self.longitud is None):
            raise ValueError("Indique latitud y longitud juntas, o ninguna")
        if self.radio_metros is not None and self.latitud is None:
            raise ValueError("El radio requiere las coordenadas del aula")
        return self


class HorarioUpdate(HorarioCreate):
    pass


class HorarioResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    seccion_id: uuid.UUID
    dia_semana: int
    hora_inicio: time
    hora_fin: time
    aula: str | None
    latitud: float | None
    longitud: float | None
    radio_metros: int | None


# ---------------------------------------------------------------------------
# Mis cursos (docente / estudiante)
# ---------------------------------------------------------------------------

class SeccionBasica(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    codigo: str
    capacidad_maxima: int


class DocenteDeSeccion(BaseModel):
    nombres: str
    apellidos: str
    es_titular: bool


class SeccionDocenteItem(BaseModel):
    """Una sección asignada al docente en sesión."""
    seccion: SeccionBasica
    curso: CursoResumen
    periodo: PeriodoResumen
    es_titular: bool
    total_matriculados: int
    horarios: list[HorarioResponse]


class SeccionEstudianteItem(BaseModel):
    """Una sección en la que está matriculado el estudiante en sesión."""
    seccion: SeccionBasica
    curso: CursoResumen
    periodo: PeriodoResumen
    fecha_matricula: datetime
    docentes: list[DocenteDeSeccion]
    horarios: list[HorarioResponse]


class MisCursosDocente(BaseModel):
    periodo: PeriodoResumen | None
    secciones: list[SeccionDocenteItem]


class MisCursosEstudiante(BaseModel):
    periodo: PeriodoResumen | None
    secciones: list[SeccionEstudianteItem]
