import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.institucion import CONFIGURACION_INSTITUCION_DEFAULT as _DEFAULT
from app.schemas.usuario import UsuarioDatosBase

SLUG_REGEX = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"


def _texto_opcional(valor: str | None) -> str | None:
    """Convierte cadenas vacías en None y recorta espacios."""
    if valor is None:
        return None
    valor = valor.strip()
    return valor or None


class ConfiguracionInstitucion(BaseModel):
    """Políticas de asistencia de la institución (columna JSONB `configuracion`)."""
    model_config = ConfigDict(extra="forbid")

    tolerancia_tardanza_minutos: int = Field(
        default=_DEFAULT["tolerancia_tardanza_minutos"], ge=0, le=120
    )
    umbral_inasistencia: int = Field(
        default=_DEFAULT["umbral_inasistencia"], ge=1, le=100,
        description="Porcentaje de inasistencias para alerta/inhabilitación",
    )
    modo_geo_por_defecto: Literal["DESACTIVADO", "OPCIONAL", "OBLIGATORIO"] = _DEFAULT[
        "modo_geo_por_defecto"
    ]
    radio_geo_por_defecto_metros: int = Field(
        default=_DEFAULT["radio_geo_por_defecto_metros"], ge=5, le=5000
    )
    plazo_justificacion_dias: int = Field(
        default=_DEFAULT["plazo_justificacion_dias"], ge=0, le=365,
        description="Días desde la fecha de la clase para solicitar una justificación",
    )
    docente_resuelve_justificaciones: bool = Field(
        default=_DEFAULT["docente_resuelve_justificaciones"],
        description="Si los docentes pueden aprobar/rechazar justificaciones de sus secciones",
    )
    tardanzas_por_falta: int = Field(
        default=_DEFAULT["tardanzas_por_falta"], ge=0, le=20,
        description="Cuántas tardanzas equivalen a una falta en el cómputo de inasistencias (0 = ninguna)",
    )


def configuracion_efectiva(guardada: dict | None) -> ConfiguracionInstitucion:
    """Configuración con valores por defecto para las claves que la institución no tiene."""
    return ConfiguracionInstitucion.model_validate({**_DEFAULT, **(guardada or {})})


class _InstitucionBase(BaseModel):
    nombre: str = Field(min_length=2, max_length=200)
    slug: str = Field(min_length=2, max_length=100, pattern=SLUG_REGEX)
    dominio: str | None = Field(default=None, max_length=255)
    logo_url: str | None = Field(default=None, max_length=500)
    configuracion: ConfiguracionInstitucion = Field(default_factory=ConfiguracionInstitucion)

    @field_validator("nombre")
    @classmethod
    def _recortar_nombre(cls, valor: str) -> str:
        return valor.strip()

    @field_validator("slug", mode="before")
    @classmethod
    def _normalizar_slug(cls, valor: str) -> str:
        return valor.strip().lower() if isinstance(valor, str) else valor

    @field_validator("dominio", mode="before")
    @classmethod
    def _normalizar_dominio(cls, valor: str | None) -> str | None:
        valor = _texto_opcional(valor)
        return valor.lower() if valor else None

    @field_validator("logo_url", mode="before")
    @classmethod
    def _validar_logo(cls, valor: str | None) -> str | None:
        valor = _texto_opcional(valor)
        if valor and not valor.startswith(("http://", "https://")):
            raise ValueError("El logo debe ser una URL http(s)")
        return valor


class AdministradorCreate(UsuarioDatosBase):
    """
    ADMIN_INSTITUCION creado por el SUPERADMIN (al crear la institución o después).
    Sin contraseña: la define con el enlace de invitación (Fase 16).
    """


class InstitucionCreate(_InstitucionBase):
    admin_inicial: AdministradorCreate | None = None


class InstitucionUpdate(_InstitucionBase):
    """PUT: reemplaza los datos editables. El estado se cambia con PATCH /status."""


class InstitucionStatusUpdate(BaseModel):
    esta_activa: bool


class InstitucionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nombre: str
    slug: str
    dominio: str | None
    logo_url: str | None
    esta_activa: bool
    configuracion: ConfiguracionInstitucion
    total_usuarios: int = 0
    created_at: datetime
    updated_at: datetime


class InstitucionesEstadisticas(BaseModel):
    """Panel del SUPERADMIN: estado de la plataforma (conteos agregados, sin listados)."""
    total: int
    activas: int
    suspendidas: int
    total_usuarios: int
    administradores: int
    docentes: int
    estudiantes: int
    # Instituciones activas sin ningún ADMIN_INSTITUCION activo: nadie puede operarlas
    activas_sin_administrador: int
    # Uso real de la plataforma en los últimos 7 días (sesiones de clase abiertas)
    sesiones_ultimos_7_dias: int
    instituciones_con_actividad: int


class PeriodoVigente(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nombre: str
    fecha_inicio: date
    fecha_fin: date


class ResumenInstitucional(BaseModel):
    """Panel del ADMIN_INSTITUCION: conteos de su institución (periodo vigente cuando aplica)."""
    periodo: PeriodoVigente | None
    estudiantes_activos: int
    docentes_activos: int
    carreras_activas: int
    cursos: int
    secciones: int
    matriculas: int
    justificaciones_pendientes: int
