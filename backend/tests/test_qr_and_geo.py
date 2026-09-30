"""
Fase 15 · Matriz combinada QR × geocerca, a través de la API.

Cada caso abre una sesión con su modo de geolocalización, emite un QR con una
antigüedad dada y el estudiante marca desde una distancia/precisión dada. Las
reglas individuales ya se prueban en test_qr.py y test_geolocalizacion.py; aquí
se certifica su combinación y que un rechazo no deja rastro ni impide reintentar.
"""
import math
from datetime import datetime, timedelta, timezone

import pytest

from app.core.config import settings
from app.models import Matricula, RegistroAsistencia, SeccionDocente, SesionClase
from app.services.geo_service import MSG_GEO_OBLIGATORIA, RADIO_TIERRA_M
from app.services.qr_service import MSG_EXPIRADO, emitir_token
from tests.helpers import bearer, token
from tests.test_justificaciones import _seccion

API = "/api/v1"
AULA = (-12.05610, -77.08440)
RADIO = 50
TTL, GRACIA = settings.QR_TOKEN_TTL_SECONDS, settings.QR_GRACIA_SEGUNDOS
MARGEN_MAX = settings.GEO_MARGEN_INCERTIDUMBRE_MAX_METROS


def _al_norte(metros: float) -> tuple[float, float]:
    """Punto a `metros` al norte del aula (distancia exacta en la esfera del haversine)."""
    return AULA[0] + math.degrees(metros / RADIO_TIERRA_M), AULA[1]


@pytest.fixture
def escenario(client, db, institucion, docente, estudiante):
    seccion = _seccion(db, institucion.id)
    db.add(SeccionDocente(institucion_id=institucion.id, seccion_id=seccion.id, docente_id=docente.id, es_titular=True))
    db.add(Matricula(institucion_id=institucion.id, seccion_id=seccion.id, estudiante_id=estudiante.id))
    db.flush()
    return {
        "seccion": seccion,
        "docente": bearer(token(client, "docente@prueba.com")),
        "estudiante": bearer(token(client, "estudiante@prueba.com")),
    }


def _abrir(client, db, escenario, modo: str) -> SesionClase:
    cuerpo = {"modo_geo": modo}
    if modo != "DESACTIVADO":
        cuerpo |= {"latitud_aula": AULA[0], "longitud_aula": AULA[1], "radio_permitido_metros": RADIO}
    resp = client.post(f"{API}/secciones/{escenario['seccion'].id}/sesiones", json=cuerpo, headers=escenario["docente"])
    assert resp.status_code == 201, resp.text
    return db.get(SesionClase, resp.json()["id"])


def _qr(sesion: SesionClase, antiguedad_s: float) -> str:
    emitido = datetime.now(timezone.utc) - timedelta(seconds=antiguedad_s)
    return emitir_token(sesion.id, sesion.institucion_id, sesion.clave_qr_rotativa, ahora=emitido, modo_geo=sesion.modo_geo)[0]


def _ubicacion(distancia: float | None, precision: float | None):
    if distancia is None:
        return None
    lat, lon = _al_norte(distancia)
    return {"latitud": lat, "longitud": lon, "precision_metros": precision}


VIGENTE, EN_GRACIA, VENCIDO = 1, TTL + GRACIA - 2, TTL + GRACIA + 3

CASOS = [
    # (id, modo, antigüedad del QR, distancia, precisión, código esperado, es_valido_geo / detalle)
    ("desactivado-sin-gps", "DESACTIVADO", VIGENTE, None, None, 200, None),
    ("desactivado-ignora-gps-lejano", "DESACTIVADO", VIGENTE, 5000, 5, 200, None),
    ("opcional-sin-gps", "OPCIONAL", VIGENTE, None, None, 200, None),
    ("opcional-dentro", "OPCIONAL", VIGENTE, 30, 5, 200, True),
    ("opcional-fuera-se-registra-marcado", "OPCIONAL", VIGENTE, 300, 5, 200, False),
    ("obligatorio-dentro", "OBLIGATORIO", VIGENTE, 30, 5, 200, True),
    ("obligatorio-en-el-borde", "OBLIGATORIO", VIGENTE, RADIO - 1, 0, 200, True),
    ("obligatorio-fuera-cubierto-por-precision", "OBLIGATORIO", VIGENTE, RADIO + 10, 15, 200, True),
    ("obligatorio-precision-enorme-tiene-tope", "OBLIGATORIO", VIGENTE, RADIO + MARGEN_MAX + 10, 5000, 400, "fuera"),
    ("obligatorio-fuera", "OBLIGATORIO", VIGENTE, 300, 5, 400, "fuera"),
    ("obligatorio-sin-gps", "OBLIGATORIO", VIGENTE, None, None, 400, MSG_GEO_OBLIGATORIA),
    ("qr-en-periodo-de-gracia", "OBLIGATORIO", EN_GRACIA, 30, 5, 200, True),
    ("qr-vencido-aunque-este-dentro", "OBLIGATORIO", VENCIDO, 30, 5, 400, MSG_EXPIRADO),
    ("qr-vencido-y-fuera-prima-el-vencimiento", "OBLIGATORIO", VENCIDO, 300, 5, 400, MSG_EXPIRADO),
    ("qr-vencido-sin-geo", "DESACTIVADO", VENCIDO, None, None, 400, MSG_EXPIRADO),
]


@pytest.mark.parametrize("modo,antiguedad,distancia,precision,codigo,esperado", [c[1:] for c in CASOS], ids=[c[0] for c in CASOS])
def test_matriz_qr_y_geocerca(client, db, escenario, estudiante, modo, antiguedad, distancia, precision, codigo, esperado):
    sesion = _abrir(client, db, escenario, modo)
    cuerpo = {"token": _qr(sesion, antiguedad)}
    if (ubicacion := _ubicacion(distancia, precision)) is not None:
        cuerpo["ubicacion"] = ubicacion
    resp = client.post(f"{API}/asistencias/marcar-qr", json=cuerpo, headers=escenario["estudiante"])
    assert resp.status_code == codigo, resp.text

    registro = db.query(RegistroAsistencia).filter_by(sesion_id=sesion.id, estudiante_id=estudiante.id).one()
    db.refresh(registro)
    if codigo == 200:
        datos = resp.json()
        assert datos["estado"] == "PRESENTE" and datos["es_valido_geo"] is esperado
        assert registro.fecha_hora_marcado is not None and registro.metodo.value == "QR_DINAMICO"
        # Solo se guardan coordenadas si la sesión usa geolocalización
        assert (registro.latitud_marcado is not None) == (modo != "DESACTIVADO" and distancia is not None)
    else:
        assert esperado in resp.json()["detail"]
        # El rechazo no deja rastro: sigue sin marcar...
        assert registro.fecha_hora_marcado is None and registro.latitud_marcado is None
        # ...y un reintento válido (QR vigente, dentro del aula) sí registra
        reintento = {"token": _qr(sesion, VIGENTE), "ubicacion": _ubicacion(10, 5)}
        assert client.post(f"{API}/asistencias/marcar-qr", json=reintento, headers=escenario["estudiante"]).status_code == 200


def test_qr_de_una_sesion_anterior_no_sirve_en_la_nueva(client, db, escenario):
    """Cada sesión tiene su propia clave: un QR fotografiado en otra clase no vale."""
    anterior = _abrir(client, db, escenario, "DESACTIVADO")
    qr_viejo = _qr(anterior, VIGENTE)
    assert client.patch(f"{API}/sesiones/{anterior.id}/cerrar", headers=escenario["docente"]).status_code == 200
    _abrir(client, db, escenario, "DESACTIVADO")
    resp = client.post(f"{API}/asistencias/marcar-qr", json={"token": qr_viejo}, headers=escenario["estudiante"])
    assert resp.status_code in (400, 409)
