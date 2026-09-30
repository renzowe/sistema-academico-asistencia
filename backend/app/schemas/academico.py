"""Esquemas de la estructura académica: carreras, periodos, cursos y secciones."""
import re
import uuid
from datetime import date, datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

CODIGO_REGEX = re.compile(r"^[A-Z0-9][A-Z0-9._-]*$")


def _normalizar_codigo(valor: str) -> str:
    valor = valor.strip().upper()
    if not CODIGO_REGEX.match(valor):
        raise ValueError("Use solo letras, números, puntos, guiones o guiones bajos (ej. CS101, SEC-01)")
    return valor


def _texto_obligatorio(valor: str) -> str:
    valor = valor.strip()
    if not valor:
        raise ValueError("Campo obligatorio")
    return valor


def _texto_opcional(valor: str | None) -> str | None:
    if valor is None:
        return None
    return valor.strip() or None


Codigo = Annotated[str, Field(min_length=1, max_length=30), AfterValidator(_normalizar_codigo)]
Nombre = Annotated[str, Field(min_length=1, max_length=200), AfterValidator(_texto_obligatorio)]


class _Respuesta(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Carreras
# ---------------------------------------------------------------------------

class CarreraCreate(BaseModel):
    codigo: Codigo
    nombre: Nombre
    descripcion: Annotated[str | None, AfterValidator(_texto_opcional)] = Field(
        default=None, max_length=2000
    )


class CarreraUpdate(CarreraCreate):
    esta_activa: bool = True


class CarreraResponse(_Respuesta):
    codigo: str
    nombre: str
    descripcion: str | None
    esta_activa: bool
    total_cursos: int = 0


class CarreraResumen(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    codigo: str
    nombre: str


# ---------------------------------------------------------------------------
# Periodos académicos
# ---------------------------------------------------------------------------

class PeriodoCreate(BaseModel):
    nombre: Annotated[str, Field(min_length=1, max_length=50), AfterValidator(_texto_obligatorio)]
    fecha_inicio: date
    fecha_fin: date

    @model_validator(mode="after")
    def _validar_fechas(self):
        if self.fecha_fin <= self.fecha_inicio:
            raise ValueError("La fecha de fin debe ser posterior a la fecha de inicio")
        return self


class PeriodoUpdate(PeriodoCreate):
    """PUT: nombre y fechas. El periodo vigente se marca con PATCH /periodos/{id}/actual."""


class PeriodoResponse(_Respuesta):
    nombre: str
    fecha_inicio: date
    fecha_fin: date
    es_actual: bool
    total_secciones: int = 0


class PeriodoResumen(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nombre: str
    es_actual: bool


# ---------------------------------------------------------------------------
# Cursos
# ---------------------------------------------------------------------------

class CursoCreate(BaseModel):
    carrera_id: uuid.UUID
    codigo: Codigo
    nombre: Nombre
    creditos: int = Field(default=0, ge=0, le=30)


class CursoUpdate(CursoCreate):
    pass


class CursoResponse(_Respuesta):
    carrera_id: uuid.UUID
    codigo: str
    nombre: str
    creditos: int
    carrera: CarreraResumen
    total_secciones: int = 0


class CursoResumen(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    codigo: str
    nombre: str
    carrera_id: uuid.UUID


# ---------------------------------------------------------------------------
# Secciones
# ---------------------------------------------------------------------------

class SeccionCreate(BaseModel):
    curso_id: uuid.UUID
    periodo_id: uuid.UUID
    codigo: Codigo
    capacidad_maxima: int = Field(ge=1, le=1000)


class SeccionUpdate(SeccionCreate):
    pass


class SeccionResponse(_Respuesta):
    curso_id: uuid.UUID
    periodo_id: uuid.UUID
    codigo: str
    capacidad_maxima: int
    curso: CursoResumen
    periodo: PeriodoResumen
