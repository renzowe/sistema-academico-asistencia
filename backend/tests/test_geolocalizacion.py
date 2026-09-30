"""Pruebas de la Fase 11: validación por geolocalización (geocercas)."""
import math
import uuid
from datetime import date, datetime, time

import pytest
from jose import jwt
from sqlalchemy import select

from app.core.config import settings
from app.core.exceptions import SolicitudInvalidaError
from app.models import (
    Carrera,
    Curso,
    Horario,
    Matricula,
    PeriodoAcademico,
    RegistroAsistencia,
    Seccion,
    SeccionDocente,
)
from app.models.enums import ModoGeo
from app.services.geo_service import (
    MSG_GEO_OBLIGATORIA,
    RADIO_TIERRA_M,
    Ubicacion,
    evaluar,
    haversine_metros,
)
from tests.helpers import bearer, token

API = "/api/v1"
AULA = (-12.0561, -77.0844)  # punto de referencia del aula
# ~1 grado de latitud ≈ 111 195 m → 0.00027° ≈ 30 m y 0.0018° ≈ 200 m al norte
CERCA = {"latitud": AULA[0] + 0.00027, "longitud": AULA[1]}
LEJOS = {"latitud": AULA[0] + 0.0018, "longitud": AULA[1]}


# --- Haversine (unitario) ---------------------------------------------------

def test_haversine_casos_conocidos():
    assert haversine_metros(*AULA, *AULA) == 0
    # 1° de longitud sobre el ecuador = 2πR / 360
    assert haversine_metros(0, 0, 0, 1) == pytest.approx(2 * math.pi * RADIO_TIERRA_M / 360, rel=1e-9)
    # Polo a polo = πR
    assert haversine_metros(90, 0, -90, 0) == pytest.approx(math.pi * RADIO_TIERRA_M, rel=1e-9)
    # Puntos antípodas en el ecuador (sin error de dominio por redondeo)
    assert haversine_metros(0, 0, 0, 180) == pytest.approx(math.pi * RADIO_TIERRA_M, rel=1e-9)
    # LAX → JFK, distancia de círculo máximo de referencia ≈ 3 974 km
    assert haversine_metros(33.9425, -118.4081, 40.6397, -73.7789) == pytest.approx(3_974_000, rel=5e-3)


def test_haversine_simetrica_y_distancias_cortas():
    a, b = (-12.0561, -77.0844), (-12.0464, -77.0428)
    assert haversine_metros(*a, *b) == pytest.approx(haversine_metros(*b, *a))
    assert haversine_metros(*AULA, CERCA["latitud"], CERCA["longitud"]) == pytest.approx(30.0, abs=0.5)
    assert haversine_metros(*AULA, LEJOS["latitud"], LEJOS["longitud"]) == pytest.approx(200.2, abs=0.5)


# --- Evaluación de la geocerca (unitario) -----------------------------------

def _ubicacion(punto, precision=None):
    return Ubicacion(punto["latitud"], punto["longitud"], precision)


def test_evaluar_desactivado_ignora_la_ubicacion():
    resultado = evaluar(ModoGeo.DESACTIVADO, None, None, None, _ubicacion(LEJOS))
    assert resultado.latitud is None and resultado.es_valido is None


def test_evaluar_opcional():
    assert evaluar(ModoGeo.OPCIONAL, *AULA, 50, None).es_valido is None
    dentro = evaluar(ModoGeo.OPCIONAL, *AULA, 50, _ubicacion(CERCA))
    assert dentro.es_valido is True and dentro.distancia_metros == pytest.approx(30, abs=0.5)
    fuera = evaluar(ModoGeo.OPCIONAL, *AULA, 50, _ubicacion(LEJOS))
    assert fuera.es_valido is False  # se registra igual, marcado como fuera de rango


def test_evaluar_obligatorio():
    assert evaluar(ModoGeo.OBLIGATORIO, *AULA, 50, _ubicacion(CERCA)).es_valido is True
    with pytest.raises(SolicitudInvalidaError, match=MSG_GEO_OBLIGATORIA):
        evaluar(ModoGeo.OBLIGATORIO, *AULA, 50, None)
    with pytest.raises(SolicitudInvalidaError) as error:
        evaluar(ModoGeo.OBLIGATORIO, *AULA, 50, _ubicacion(LEJOS))
    assert error.value.detail == (
        "Ubicación fuera del rango permitido. Distancia calculada: 200 m, Radio máximo: 50 m"
    )


def test_la_incertidumbre_amplia_el_radio_con_tope():
    # A ~60 m de un aula con radio 50 m
    punto = {"latitud": AULA[0] + 0.00054, "longitud": AULA[1]}
    with pytest.raises(SolicitudInvalidaError):
        evaluar(ModoGeo.OBLIGATORIO, *AULA, 50, _ubicacion(punto, precision=5))
    assert evaluar(ModoGeo.OBLIGATORIO, *AULA, 50, _ubicacion(punto, precision=15)).es_valido is True
    # Una precisión enorme no "estira" el radio más allá del tope configurado
    tope = settings.GEO_MARGEN_INCERTIDUMBRE_MAX_METROS
    lejano = {"latitud": AULA[0] + (50 + tope + 10) / 111_195, "longitud": AULA[1]}
    with pytest.raises(SolicitudInvalidaError):
        evaluar(ModoGeo.OBLIGATORIO, *AULA, 50, _ubicacion(lejano, precision=5000))


# --- Integración ------------------------------------------------------------

@pytest.fixture
def seccion(db, institucion, docente, estudiante):
    carrera = Carrera(institucion_id=institucion.id, codigo="SIS", nombre="Sistemas")
    periodo = PeriodoAcademico(
        institucion_id=institucion.id, nombre="2026-I", es_actual=True,
        fecha_inicio=date(2026, 1, 1), fecha_fin=date(2026, 12, 31),
    )
    db.add_all([carrera, periodo])
    db.flush()
    curso = Curso(institucion_id=institucion.id, carrera_id=carrera.id, codigo="CS101", nombre="Programación I")
    db.add(curso)
    db.flush()
    s = Seccion(institucion_id=institucion.id, curso_id=curso.id, periodo_id=periodo.id, codigo="SEC-01", capacidad_maxima=40)
    db.add(s)
    db.flush()
    db.add(SeccionDocente(institucion_id=institucion.id, seccion_id=s.id, docente_id=docente.id, es_titular=True))
    db.add(Matricula(institucion_id=institucion.id, seccion_id=s.id, estudiante_id=estudiante.id))
    db.flush()
    return s


@pytest.fixture
def auth_docente(client, docente):
    return bearer(token(client, "docente@prueba.com"))


@pytest.fixture
def auth_estudiante(client, estudiante):
    return bearer(token(client, "estudiante@prueba.com"))


def _abrir(client, headers, seccion, esperado=201, **datos):
    resp = client.post(f"{API}/secciones/{seccion.id}/sesiones", json=datos or None, headers=headers)
    assert resp.status_code == esperado, resp.text
    return resp.json()


def _geocerca(modo, radio=50):
    return {"modo_geo": modo, "latitud_aula": AULA[0], "longitud_aula": AULA[1], "radio_permitido_metros": radio}


def _marcar(client, auth_docente, auth_estudiante, sesion_id, ubicacion=None):
    qr = client.get(f"{API}/sesiones/{sesion_id}/qr-token", headers=auth_docente).json()["token"]
    cuerpo = {"token": qr} | ({"ubicacion": ubicacion} if ubicacion else {})
    return client.post(f"{API}/asistencias/marcar-qr", json=cuerpo, headers=auth_estudiante)


# Configuración de la geocerca al abrir la sesión

def test_abrir_con_geocerca_explicita(client, auth_docente, seccion):
    sesion = _abrir(client, auth_docente, seccion, **_geocerca("OBLIGATORIO", radio=40))
    assert sesion["modo_geo"] == "OBLIGATORIO"
    assert (sesion["latitud_aula"], sesion["longitud_aula"], sesion["radio_permitido_metros"]) == (*AULA, 40)


def test_por_defecto_usa_el_modo_de_la_institucion(client, auth_docente, seccion):
    sesion = _abrir(client, auth_docente, seccion)
    assert sesion["modo_geo"] == "DESACTIVADO" and sesion["latitud_aula"] is None


def test_toma_coordenadas_del_horario_y_radio_de_la_institucion(client, db, auth_docente, seccion, institucion):
    institucion.configuracion = {**institucion.configuracion, "modo_geo_por_defecto": "OPCIONAL", "radio_geo_por_defecto_metros": 70}
    db.add(Horario(
        institucion_id=institucion.id, seccion_id=seccion.id, dia_semana=datetime.now().isoweekday(),
        hora_inicio=time(0, 0), hora_fin=time(23, 59, 59), latitud=AULA[0], longitud=AULA[1],
    ))
    db.flush()
    sesion = _abrir(client, auth_docente, seccion)
    assert sesion["modo_geo"] == "OPCIONAL"
    assert (sesion["latitud_aula"], sesion["longitud_aula"], sesion["radio_permitido_metros"]) == (*AULA, 70)


def test_geolocalizacion_sin_coordenadas_del_aula_se_rechaza(client, auth_docente, seccion):
    resp = client.post(f"{API}/secciones/{seccion.id}/sesiones", json={"modo_geo": "OBLIGATORIO"}, headers=auth_docente)
    assert resp.status_code == 409 and "coordenadas del aula" in resp.json()["detail"]


def test_desactivada_no_guarda_coordenadas_del_aula(client, auth_docente, seccion):
    sesion = _abrir(client, auth_docente, seccion, **_geocerca("DESACTIVADO"))
    assert sesion["latitud_aula"] is None and sesion["radio_permitido_metros"] is None


@pytest.mark.parametrize(
    "datos",
    [{"modo_geo": "SIEMPRE"}, {"latitud_aula": -12.0}, {**_geocerca("OPCIONAL"), "latitud_aula": 95}, {**_geocerca("OPCIONAL", radio=0)}],
)
def test_validaciones_de_la_geocerca(client, auth_docente, seccion, datos):
    _abrir(client, auth_docente, seccion, esperado=422, **datos)


def test_el_token_qr_informa_el_modo(client, auth_docente, seccion):
    sesion = _abrir(client, auth_docente, seccion, **_geocerca("OBLIGATORIO"))
    qr = client.get(f"{API}/sesiones/{sesion['id']}/qr-token", headers=auth_docente).json()["token"]
    assert jwt.get_unverified_claims(qr)["geo"] == "OBLIGATORIO"


# Marcado en los tres modos

def test_modo_desactivado_marca_sin_ubicacion_y_no_guarda_la_enviada(client, db, auth_docente, auth_estudiante, seccion, estudiante):
    sesion = _abrir(client, auth_docente, seccion, **_geocerca("DESACTIVADO"))
    resp = _marcar(client, auth_docente, auth_estudiante, sesion["id"], ubicacion=LEJOS)
    assert resp.status_code == 200 and resp.json()["es_valido_geo"] is None
    registro = db.scalar(select(RegistroAsistencia).where(RegistroAsistencia.estudiante_id == estudiante.id))
    db.refresh(registro)
    assert registro.latitud_marcado is None and registro.distancia_metros_calculada is None


def test_modo_opcional_sin_gps_registra_igual(client, auth_docente, auth_estudiante, seccion):
    sesion = _abrir(client, auth_docente, seccion, **_geocerca("OPCIONAL"))
    resp = _marcar(client, auth_docente, auth_estudiante, sesion["id"])
    assert resp.status_code == 200
    assert resp.json()["estado"] == "PRESENTE" and resp.json()["es_valido_geo"] is None


def test_modo_opcional_con_gps_audita_coordenadas(client, db, auth_docente, auth_estudiante, seccion, estudiante):
    sesion = _abrir(client, auth_docente, seccion, **_geocerca("OPCIONAL"))
    resp = _marcar(client, auth_docente, auth_estudiante, sesion["id"], ubicacion={**LEJOS, "precision_metros": 12})
    assert resp.status_code == 200
    assert resp.json()["es_valido_geo"] is False and resp.json()["distancia_metros"] == pytest.approx(200.2, abs=0.5)
    registro = db.scalar(select(RegistroAsistencia).where(RegistroAsistencia.estudiante_id == estudiante.id))
    db.refresh(registro)
    assert (registro.latitud_marcado, registro.longitud_marcado) == (LEJOS["latitud"], LEJOS["longitud"])
    assert registro.precision_marcado_metros == 12


def test_modo_obligatorio_dentro_del_radio(client, auth_docente, auth_estudiante, seccion):
    sesion = _abrir(client, auth_docente, seccion, **_geocerca("OBLIGATORIO"))
    resp = _marcar(client, auth_docente, auth_estudiante, sesion["id"], ubicacion=CERCA)
    assert resp.status_code == 200
    assert resp.json()["es_valido_geo"] is True and resp.json()["distancia_metros"] == pytest.approx(30, abs=0.5)


def test_modo_obligatorio_fuera_del_radio_se_rechaza(client, db, auth_docente, auth_estudiante, seccion, estudiante):
    sesion = _abrir(client, auth_docente, seccion, **_geocerca("OBLIGATORIO"))
    resp = _marcar(client, auth_docente, auth_estudiante, sesion["id"], ubicacion=LEJOS)
    assert resp.status_code == 400
    assert resp.json()["detail"] == "Ubicación fuera del rango permitido. Distancia calculada: 200 m, Radio máximo: 50 m"
    registro = db.scalar(select(RegistroAsistencia).where(RegistroAsistencia.estudiante_id == estudiante.id))
    db.refresh(registro)
    assert registro.fecha_hora_marcado is None  # sigue sin marcar


def test_modo_obligatorio_sin_ubicacion_se_rechaza(client, auth_docente, auth_estudiante, seccion):
    sesion = _abrir(client, auth_docente, seccion, **_geocerca("OBLIGATORIO"))
    resp = _marcar(client, auth_docente, auth_estudiante, sesion["id"])
    assert resp.status_code == 400
    assert resp.json()["detail"] == "La geolocalización es obligatoria para esta sesión"


def test_ubicacion_con_coordenadas_invalidas(client, auth_docente, auth_estudiante, seccion):
    sesion = _abrir(client, auth_docente, seccion, **_geocerca("OBLIGATORIO"))
    resp = _marcar(client, auth_docente, auth_estudiante, sesion["id"], ubicacion={"latitud": 120, "longitud": 0})
    assert resp.status_code == 422


# Lo que ve el docente

def test_docente_ve_distancia_y_validez_pero_no_coordenadas(client, auth_docente, auth_estudiante, seccion):
    sesion = _abrir(client, auth_docente, seccion, **_geocerca("OPCIONAL"))
    _marcar(client, auth_docente, auth_estudiante, sesion["id"], ubicacion=CERCA)
    lista = client.get(f"{API}/sesiones/{sesion['id']}/asistencias", headers=auth_docente).json()
    item = lista["asistencias"][0]
    assert item["es_valido_geo"] is True and item["distancia_metros_calculada"] == pytest.approx(30, abs=0.5)
    assert "latitud_marcado" not in item and "longitud_marcado" not in item
    assert lista["sesion"]["modo_geo"] == "OPCIONAL"


def test_el_marcado_manual_limpia_la_ubicacion_del_escaneo(client, db, auth_docente, auth_estudiante, seccion, estudiante):
    sesion = _abrir(client, auth_docente, seccion, **_geocerca("OPCIONAL"))
    _marcar(client, auth_docente, auth_estudiante, sesion["id"], ubicacion=CERCA)
    client.post(
        f"{API}/sesiones/{sesion['id']}/asistencias/manual",
        json={"estudiante_id": str(estudiante.id), "estado": "TARDANZA"},
        headers=auth_docente,
    )
    registro = db.scalar(select(RegistroAsistencia).where(RegistroAsistencia.sesion_id == uuid.UUID(sesion["id"])))
    db.refresh(registro)
    assert registro.metodo.value == "MANUAL_DOCENTE"
    assert registro.latitud_marcado is None and registro.es_valido_geo is None
