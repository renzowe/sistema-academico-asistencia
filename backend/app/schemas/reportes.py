"""Esquemas de la Fase 13: reportes y analítica de asistencia."""
import uuid
from datetime import date, datetime

from pydantic import BaseModel

from app.models.enums import EstadoAsistencia
from app.schemas.academico import CursoResumen, PeriodoResumen
from app.schemas.vinculos import UsuarioResumen


class Indicadores(BaseModel):
    """Métricas de asistencia sobre sesiones cerradas."""
    total_sesiones: int
    presentes: int
    tardanzas: int
    ausentes: int
    justificados: int
    # Ausencias injustificadas + tardanzas convertidas según la institución
    faltas_computables: int
    porcentaje_asistencia: float
    porcentaje_inasistencia: float
    en_riesgo: bool


class PoliticaAsistencia(BaseModel):
    """Parámetros de la institución con que se calcularon los indicadores."""
    umbral_inasistencia: int
    tardanzas_por_falta: int


class SesionColumna(BaseModel):
    id: uuid.UUID
    fecha: date
    hora_apertura: datetime


class FilaSabana(BaseModel):
    estudiante: UsuarioResumen
    # Un estado por sesión, en el mismo orden que `sesiones` (None: sin registro)
    estados: list[EstadoAsistencia | None]
    indicadores: Indicadores


class SabanaSeccion(BaseModel):
    seccion_id: uuid.UUID
    seccion_codigo: str
    curso: CursoResumen
    periodo: PeriodoResumen
    politica: PoliticaAsistencia
    desde: date | None
    hasta: date | None
    sesiones: list[SesionColumna]
    filas: list[FilaSabana]
    resumen: Indicadores
    estudiantes_en_riesgo: int


class CursoDelEstudiante(BaseModel):
    seccion_id: uuid.UUID
    seccion_codigo: str
    curso: CursoResumen
    indicadores: Indicadores


class ResumenEstudiante(BaseModel):
    estudiante: UsuarioResumen
    periodo: PeriodoResumen | None
    politica: PoliticaAsistencia
    cursos: list[CursoDelEstudiante]


class SeccionIndicadores(BaseModel):
    """Una sección con sus indicadores agregados (para comparativos)."""
    seccion_id: uuid.UUID
    seccion_codigo: str
    curso: CursoResumen
    total_estudiantes: int
    estudiantes_en_riesgo: int
    indicadores: Indicadores


class KPIsInstitucion(BaseModel):
    periodo: PeriodoResumen | None
    politica: PoliticaAsistencia
    sesiones_cerradas: int
    indicadores: Indicadores
    # Pares estudiante-sección que alcanzan el umbral de inasistencia
    matriculas_en_riesgo: int
    # Ordenadas de mayor a menor ausentismo
    secciones: list[SeccionIndicadores]


class ReporteDocente(BaseModel):
    periodo: PeriodoResumen | None
    politica: PoliticaAsistencia
    secciones: list[SeccionIndicadores]
