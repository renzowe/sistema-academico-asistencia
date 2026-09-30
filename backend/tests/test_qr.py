"""Pruebas de la Fase 10: asistencia mediante código QR dinámico."""
import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from jose import jwt
from sqlalchemy import select

from app.core.config import settings
from app.core.exceptions import SolicitudInvalidaError
from app.core.security import create_access_token
from app.models import (
    Carrera,
    Curso,
    Institucion,
    Matricula,
    PeriodoAcademico,
    RegistroAsistencia,
    Seccion,
    SeccionDocente,
    SesionClase,
)
from app.models.enums import EstadoAsistencia, EstadoMatricula, RolUsuario
from app.services import qr_service
from app.services.qr_service import MSG_EXPIRADO, MSG_INVALIDO, calcular_estado, emitir_token, verificar_token
from tests.helpers import bearer, crear_usuario, token

API = "/api/v1"
SID, IID, CLAVE = uuid.uuid4(), uuid.uuid4(), "clave-de-prueba"


# --- Token (unitario) -------------------------------------------------------

def test_token_vigente_se_verifica():
    token_qr, expira = emitir_token(SID, IID, CLAVE)
    contenido = verificar_token(token_qr)
    assert (contenido.sesion_id, contenido.institucion_id, contenido.clave) == (SID, IID, CLAVE)
    assert timedelta(seconds=settings.QR_TOKEN_TTL_SECONDS - 1) < expira - datetime.now(timezone.utc) <= timedelta(
        seconds=settings.QR_TOKEN_TTL_SECONDS
    )


def test_token_expirado_mas_alla_de_la_gracia():
    antes = datetime.now(timezone.utc) - timedelta(seconds=settings.QR_TOKEN_TTL_SECONDS + settings.QR_GRACIA_SEGUNDOS + 2)
    token_qr, _ = emitir_token(SID, IID, CLAVE, ahora=antes)
    with pytest.raises(SolicitudInvalidaError, match=MSG_EXPIRADO):
        verificar_token(token_qr)


def test_token_recien_vencido_se_acepta_dentro_de_la_gracia():
    emitido = datetime.now(timezone.utc) - timedelta(seconds=settings.QR_TOKEN_TTL_SECONDS + 1)
    token_qr, _ = emitir_token(SID, IID, CLAVE, ahora=emitido)
    assert verificar_token(token_qr).sesion_id == SID


@pytest.mark.parametrize(
    "token_qr",
    [
        "no-es-un-jwt",
        jwt.encode({"type": "qr", "sid": str(SID), "iid": str(IID), "k": CLAVE, "exp": 9999999999},
                   "otra-clave-secreta-completamente-distinta-000", algorithm="HS256"),
        jwt.encode({"type": "qr", "sid": "no-uuid", "iid": str(IID), "k": CLAVE, "exp": 9999999999},
                   settings.SECRET_KEY, algorithm="HS256"),
        create_access_token(uuid.uuid4(), "ESTUDIANTE", IID),  # un access token no sirve como QR
    ],
)
def test_token_invalido(token_qr):
    with pytest.raises(SolicitudInvalidaError, match=MSG_INVALIDO):
        verificar_token(token_qr)


def test_calcular_estado_segun_tolerancia():
    inicio = datetime(2026, 9, 28, 8, 0)
    assert calcular_estado(datetime(2026, 9, 28, 7, 55), inicio, 10) == EstadoAsistencia.PRESENTE
    assert calcular_estado(datetime(2026, 9, 28, 8, 10), inicio, 10) == EstadoAsistencia.PRESENTE  # límite exacto
    assert calcular_estado(datetime(2026, 9, 28, 8, 10, 1), inicio, 10) == EstadoAsistencia.TARDANZA
    assert calcular_estado(datetime(2026, 9, 28, 8, 1), inicio, 0) == EstadoAsistencia.TARDANZA


# --- Integración ------------------------------------------------------------

def _seccion(db, institucion_id, sufijo=""):
    carrera = Carrera(institucion_id=institucion_id, codigo=f"S{sufijo}", nombre="Sistemas")
    periodo = PeriodoAcademico(
        institucion_id=institucion_id, nombre=f"P{sufijo}", es_actual=False,
        fecha_inicio=date(2026, 1, 1), fecha_fin=date(2026, 12, 31),
    )
    db.add_all([carrera, periodo])
    db.flush()
    curso = Curso(institucion_id=institucion_id, carrera_id=carrera.id, codigo=f"CS{sufijo}", nombre="Programación I")
    db.add(curso)
    db.flush()
    seccion = Seccion(institucion_id=institucion_id, curso_id=curso.id, periodo_id=periodo.id, codigo="SEC-01", capacidad_maxima=40)
    db.add(seccion)
    db.flush()
    return seccion


@pytest.fixture
def seccion(db, institucion, docente, estudiante):
    s = _seccion(db, institucion.id)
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


@pytest.fixture
def sesion(client, db, auth_docente, seccion):
    resp = client.post(f"{API}/secciones/{seccion.id}/sesiones", headers=auth_docente)
    assert resp.status_code == 201
    return db.get(SesionClase, uuid.UUID(resp.json()["id"]))


def _token_qr(client, headers, sesion_id):
    resp = client.get(f"{API}/sesiones/{sesion_id}/qr-token", headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


def _marcar(client, headers, token_qr):
    return client.post(f"{API}/asistencias/marcar-qr", json={"token": token_qr}, headers=headers)


def _registro(db, sesion, estudiante):
    db.expire_all()
    return db.scalar(select(RegistroAsistencia).where(
        RegistroAsistencia.sesion_id == sesion.id, RegistroAsistencia.estudiante_id == estudiante.id
    ))


def test_docente_obtiene_token_que_rota(client, auth_docente, sesion):
    primero = _token_qr(client, auth_docente, sesion.id)
    assert primero["vigencia_segundos"] == settings.QR_TOKEN_TTL_SECONDS
    assert verificar_token(primero["token"]).sesion_id == sesion.id
    assert sesion.clave_qr_rotativa is not None


def test_token_qr_permisos(client, db, auth_docente, sesion, admin, institucion):
    for email in ("admin@prueba.com", "estudiante@prueba.com"):
        headers = bearer(token(client, email))
        assert client.get(f"{API}/sesiones/{sesion.id}/qr-token", headers=headers).status_code == 403
    crear_usuario(db, "no.asignado@prueba.com", RolUsuario.DOCENTE, institucion.id)
    otro = bearer(token(client, "no.asignado@prueba.com"))
    assert client.get(f"{API}/sesiones/{sesion.id}/qr-token", headers=otro).status_code == 404


def test_estudiante_registra_presente_con_qr_vigente(client, db, auth_docente, auth_estudiante, sesion, estudiante):
    resp = _marcar(client, auth_estudiante, _token_qr(client, auth_docente, sesion.id)["token"])
    assert resp.status_code == 200, resp.text
    datos = resp.json()
    assert datos["estado"] == "PRESENTE" and datos["ya_registrado"] is False
    assert datos["curso"]["nombre"] == "Programación I" and datos["seccion_codigo"] == "SEC-01"

    registro = _registro(db, sesion, estudiante)
    assert registro.metodo.value == "QR_DINAMICO" and registro.marcado_por_id == estudiante.id


def test_tardanza_si_escanea_despues_de_la_tolerancia(client, db, auth_docente, auth_estudiante, sesion, institucion):
    institucion.configuracion = {**institucion.configuracion, "tolerancia_tardanza_minutos": 10}
    sesion.hora_apertura = datetime.now(timezone.utc) - timedelta(minutes=45)
    db.flush()
    resp = _marcar(client, auth_estudiante, _token_qr(client, auth_docente, sesion.id)["token"])
    assert resp.json()["estado"] == "TARDANZA"


def test_no_hay_doble_registro(client, db, auth_docente, auth_estudiante, sesion, estudiante):
    token_qr = _token_qr(client, auth_docente, sesion.id)["token"]
    primero = _marcar(client, auth_estudiante, token_qr).json()
    sesion.hora_apertura = datetime.now(timezone.utc) - timedelta(hours=2)  # ahora sería tardanza
    db.flush()
    segundo = _marcar(client, auth_estudiante, token_qr).json()
    assert segundo["ya_registrado"] is True and segundo["estado"] == primero["estado"] == "PRESENTE"
    total = len(db.scalars(select(RegistroAsistencia).where(RegistroAsistencia.sesion_id == sesion.id)).all())
    assert total == 1


def test_qr_corrige_un_ausente_marcado_por_el_docente(client, db, auth_docente, auth_estudiante, sesion, estudiante):
    client.post(
        f"{API}/sesiones/{sesion.id}/asistencias/manual",
        json={"estudiante_id": str(estudiante.id), "estado": "AUSENTE"},
        headers=auth_docente,
    )
    datos = _marcar(client, auth_estudiante, _token_qr(client, auth_docente, sesion.id)["token"]).json()
    assert datos["estado"] == "PRESENTE" and datos["ya_registrado"] is False


def test_qr_expirado_devuelve_400(client, auth_estudiante, sesion):
    viejo, _ = emitir_token(
        sesion.id, sesion.institucion_id, sesion.clave_qr_rotativa,
        ahora=datetime.now(timezone.utc) - timedelta(minutes=2),
    )
    resp = _marcar(client, auth_estudiante, viejo)
    assert resp.status_code == 400
    assert resp.json()["detail"] == "Código QR expirado, escanee el código actual"


def test_no_matriculado_devuelve_403(client, db, auth_docente, sesion, institucion):
    crear_usuario(db, "ajeno@prueba.com", RolUsuario.ESTUDIANTE, institucion.id)
    resp = _marcar(client, bearer(token(client, "ajeno@prueba.com")), _token_qr(client, auth_docente, sesion.id)["token"])
    assert resp.status_code == 403
    assert resp.json()["detail"] == "No matriculado en este curso"


def test_matricula_retirada_devuelve_403(client, db, auth_docente, auth_estudiante, sesion, estudiante):
    matricula = db.scalar(select(Matricula).where(Matricula.estudiante_id == estudiante.id))
    matricula.estado = EstadoMatricula.RETIRADO
    db.flush()
    resp = _marcar(client, auth_estudiante, _token_qr(client, auth_docente, sesion.id)["token"])
    assert resp.status_code == 403


def test_estudiante_de_otra_institucion_devuelve_403(client, db, auth_docente, sesion):
    inst_b = Institucion(nombre="B", slug="inst-b")
    db.add(inst_b)
    db.flush()
    crear_usuario(db, "est.b@prueba.com", RolUsuario.ESTUDIANTE, inst_b.id)
    resp = _marcar(client, bearer(token(client, "est.b@prueba.com")), _token_qr(client, auth_docente, sesion.id)["token"])
    assert resp.status_code == 403 and resp.json()["detail"] == "No matriculado en este curso"


def test_cerrar_la_sesion_invalida_los_codigos(client, db, auth_docente, auth_estudiante, sesion):
    token_qr = _token_qr(client, auth_docente, sesion.id)["token"]
    client.patch(f"{API}/sesiones/{sesion.id}/cerrar", headers=auth_docente)
    db.expire_all()
    assert db.get(SesionClase, sesion.id).clave_qr_rotativa is None
    resp = _marcar(client, auth_estudiante, token_qr)
    assert resp.status_code == 409
    assert client.get(f"{API}/sesiones/{sesion.id}/qr-token", headers=auth_docente).status_code == 409


def test_token_con_clave_distinta_es_invalido(client, auth_estudiante, sesion):
    falso, _ = emitir_token(sesion.id, sesion.institucion_id, qr_service.generar_clave())
    resp = _marcar(client, auth_estudiante, falso)
    assert resp.status_code == 400 and resp.json()["detail"] == MSG_INVALIDO


def test_solo_estudiantes_marcan_con_qr(client, auth_docente, sesion):
    token_qr = _token_qr(client, auth_docente, sesion.id)["token"]
    assert _marcar(client, auth_docente, token_qr).status_code == 403


def test_resumen_del_docente_refleja_el_marcado_qr(client, auth_docente, auth_estudiante, sesion):
    _marcar(client, auth_estudiante, _token_qr(client, auth_docente, sesion.id)["token"])
    lista = client.get(f"{API}/sesiones/{sesion.id}/asistencias", headers=auth_docente).json()
    assert lista["sesion"]["resumen"]["presentes"] == 1
    assert lista["asistencias"][0]["metodo"] == "QR_DINAMICO"
