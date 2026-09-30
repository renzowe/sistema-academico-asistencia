"""
Validación perimetral por geolocalización (Fase 11).

La fórmula de Haversine es matemáticamente exacta sobre una esfera; la
precisión física depende del dispositivo (GPS, Wi-Fi, interiores…). Por eso
el radio es configurable y la incertidumbre reportada por el navegador lo
amplía, con un tope (GEO_MARGEN_INCERTIDUMBRE_MAX_METROS).
"""
import math
from dataclasses import dataclass

from app.core.config import settings
from app.core.exceptions import SolicitudInvalidaError
from app.models.enums import ModoGeo

# Radio medio de la Tierra (IUGG), en metros
RADIO_TIERRA_M = 6_371_008.8

MSG_GEO_OBLIGATORIA = "La geolocalización es obligatoria para esta sesión"


def haversine_metros(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distancia de círculo máximo, en metros, entre dos puntos (grados decimales)."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    # min() evita errores de dominio por redondeo en puntos antípodas
    return 2 * RADIO_TIERRA_M * math.asin(min(1.0, math.sqrt(a)))


@dataclass(frozen=True)
class Ubicacion:
    latitud: float
    longitud: float
    precision_metros: float | None = None


@dataclass(frozen=True)
class ResultadoGeo:
    """Datos a guardar en el registro de asistencia (todos None si no aplica)."""
    latitud: float | None = None
    longitud: float | None = None
    precision_metros: float | None = None
    distancia_metros: float | None = None
    es_valido: bool | None = None


def evaluar(
    modo: ModoGeo,
    latitud_aula: float | None,
    longitud_aula: float | None,
    radio_metros: int | None,
    ubicacion: Ubicacion | None,
) -> ResultadoGeo:
    """
    Aplica la política de la sesión:
    - DESACTIVADO: no se valida ni se guarda ubicación (aunque llegue).
    - OPCIONAL: sin ubicación se registra igual; con ubicación se guarda distancia y validez.
    - OBLIGATORIO: sin ubicación o fuera del radio, se rechaza (400).
    """
    if modo == ModoGeo.DESACTIVADO:
        return ResultadoGeo()
    if ubicacion is None:
        if modo == ModoGeo.OBLIGATORIO:
            raise SolicitudInvalidaError(MSG_GEO_OBLIGATORIA)
        return ResultadoGeo()

    # La restricción geocerca_completa garantiza estos valores cuando el modo no es DESACTIVADO
    assert latitud_aula is not None and longitud_aula is not None and radio_metros is not None
    distancia = haversine_metros(latitud_aula, longitud_aula, ubicacion.latitud, ubicacion.longitud)
    margen = min(ubicacion.precision_metros or 0.0, float(settings.GEO_MARGEN_INCERTIDUMBRE_MAX_METROS))
    es_valido = distancia <= radio_metros + margen

    if modo == ModoGeo.OBLIGATORIO and not es_valido:
        raise SolicitudInvalidaError(
            f"Ubicación fuera del rango permitido. Distancia calculada: {round(distancia)} m, "
            f"Radio máximo: {radio_metros} m"
        )
    return ResultadoGeo(
        latitud=ubicacion.latitud,
        longitud=ubicacion.longitud,
        precision_metros=ubicacion.precision_metros,
        distancia_metros=round(distancia, 1),
        es_valido=es_valido,
    )
