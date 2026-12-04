"""Pruebas de la Fase 12: justificaciones de inasistencias."""
import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.models import (
    Carrera,
    Curso,
    Institucion,
    Justificacion,
    Matricula,
    PeriodoAcademico,
    RegistroAsistencia,
    Seccion,
    SeccionDocente,
    SesionClase,
)
from app.models.enums import EstadoAsistencia, EstadoSesion, RolUsuario
from app.services.almacenamiento import detectar_tipo, obtener_almacenamiento
from app.services.justificacion_service import motivo_no_justificable
from tests.helpers import bearer, crear_usuario, token

API = "/api/v1"
PDF = b"%PDF-1.4\n% comprobante de prueba\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
MOTIVO = "Cita médica programada en el hospital"


# --- Reglas puras -----------------------------------------------------------

def test_motivo_no_justificable():
    hoy = date(2026, 9, 28)
    A, P, T, J = (EstadoAsistencia.AUSENTE, EstadoAsistencia.PRESENTE, EstadoAsistencia.TARDANZA, EstadoAsistencia.JUSTIFICADO)
    F, AB = EstadoSesion.FINALIZADA, EstadoSesion.ABIERTA
    assert motivo_no_justificable(A, F, False, hoy, 7, hoy) is None
    assert motivo_no_justificable(T, F, False, hoy - timedelta(days=7), 7, hoy) is None  # último día
    assert "Venció el plazo" in motivo_no_justificable(A, F, False, hoy - timedelta(days=8), 7, hoy)
    assert "Solo se pueden justificar" in motivo_no_justificable(P, F, False, hoy, 7, hoy)
    assert "Solo se pueden justificar" in motivo_no_justificable(J, F, False, hoy, 7, hoy)
    assert "cierre la sesión" in motivo_no_justificable(A, AB, False, hoy, 7, hoy)
    assert "Ya presentaste" in motivo_no_justificable(A, F, True, hoy, 7, hoy)


def test_detectar_tipo_por_contenido():
    assert detectar_tipo(PDF) == ("application/pdf", ".pdf")
    assert detectar_tipo(PNG) == ("image/png", ".png")
    assert detectar_tipo(b"\xff\xd8\xff\xe0resto") == ("image/jpeg", ".jpg")
    assert detectar_tipo(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == ("image/webp", ".webp")
    assert detectar_tipo(b"<html>no soy un pdf</html>") is None


# --- Datos de prueba --------------------------------------------------------

@pytest.fixture(autouse=True)
def media_temporal(tmp_path, monkeypatch):
    """Los comprobantes de las pruebas se guardan en una carpeta temporal."""
    monkeypatch.setattr(settings, "MEDIA_ROOT", str(tmp_path / "media"))
    return tmp_path / "media"


def _seccion(db, institucion_id, sufijo=""):
    carrera = Carrera(institucion_id=institucion_id, codigo=f"S{sufijo}", nombre="Sistemas")
    periodo = PeriodoAcademico(
        institucion_id=institucion_id, nombre=f"2026-I{sufijo}", es_actual=sufijo == "",
        fecha_inicio=date(2026, 1, 1), fecha_fin=date(2026, 12, 31),
    )
    db.add_all([carrera, periodo])
    db.flush()
    curso = Curso(institucion_id=institucion_id, carrera_id=carrera.id, codigo=f"CS{sufijo}1", nombre=f"Programación{sufijo}")
    db.add(curso)
    db.flush()
    s = Seccion(institucion_id=institucion_id, curso_id=curso.id, periodo_id=periodo.id, codigo="SEC-01", capacidad_maxima=40)
    db.add(s)
    db.flush()
    return s


def _sesion_con_registro(db, seccion, docente, estudiante, *, estado=EstadoAsistencia.AUSENTE,
                         estado_sesion=EstadoSesion.FINALIZADA, fecha=None):
    ahora = datetime.now(timezone.utc)
    sesion = SesionClase(
        institucion_id=seccion.institucion_id, seccion_id=seccion.id, abierta_por_id=docente.id,
        fecha=fecha or date.today(), estado=estado_sesion, hora_apertura=ahora,
        hora_cierre=ahora if estado_sesion == EstadoSesion.FINALIZADA else None,
    )
    db.add(sesion)
    db.flush()
    registro = RegistroAsistencia(
        institucion_id=seccion.institucion_id, sesion_id=sesion.id, estudiante_id=estudiante.id, estado=estado,
        fecha_hora_marcado=ahora,
    )
    db.add(registro)
    db.flush()
    return registro


@pytest.fixture
def seccion(db, institucion, docente, estudiante):
    s = _seccion(db, institucion.id)
    db.add(SeccionDocente(institucion_id=institucion.id, seccion_id=s.id, docente_id=docente.id, es_titular=True))
    db.add(Matricula(institucion_id=institucion.id, seccion_id=s.id, estudiante_id=estudiante.id))
    db.flush()
    return s


@pytest.fixture
def ausencia(db, seccion, docente, estudiante):
    return _sesion_con_registro(db, seccion, docente, estudiante)


@pytest.fixture
def auth_estudiante(client, estudiante):
    return bearer(token(client, "estudiante@prueba.com"))


@pytest.fixture
def auth_docente(client, docente):
    return bearer(token(client, "docente@prueba.com"))


@pytest.fixture
def auth_admin(client, admin):
    return bearer(token(client, "admin@prueba.com"))


def _justificar(client, headers, registro_id, motivo=MOTIVO, archivo=None, esperado=201):
    files = {"archivo": archivo} if archivo else None
    resp = client.post(f"{API}/asistencias/{registro_id}/justificar", data={"motivo": motivo}, files=files, headers=headers)
    assert resp.status_code == esperado, resp.text
    return resp.json()


def _resolver(client, headers, justificacion_id, decision, comentario=None, esperado=200):
    cuerpo = {"decision": decision} | ({"comentario": comentario} if comentario is not None else {})
    resp = client.patch(f"{API}/justificaciones/{justificacion_id}/resolver", json=cuerpo, headers=headers)
    assert resp.status_code == esperado, resp.text
    return resp.json()


# --- Solicitud --------------------------------------------------------------

def test_estudiante_justifica_con_comprobante(client, auth_estudiante, ausencia, media_temporal):
    j = _justificar(client, auth_estudiante, ausencia.id, archivo=("certificado médico.pdf", PDF, "application/pdf"))
    assert j["estado"] == "PENDIENTE" and j["estado_original"] == "AUSENTE"
    assert j["tiene_documento"] is True and j["documento_nombre"] == "certificado médico.pdf"
    assert j["curso"]["codigo"] == "CS1" and j["fecha_clase"] == date.today().isoformat()
    guardados = list(media_temporal.rglob("*.pdf"))
    assert len(guardados) == 1 and guardados[0].read_bytes() == PDF
    assert "certificado" not in guardados[0].name  # nombre aleatorio, sin datos del usuario


def test_justificar_sin_comprobante(client, auth_estudiante, ausencia):
    assert _justificar(client, auth_estudiante, ausencia.id)["tiene_documento"] is False


def test_tardanza_tambien_se_justifica(client, db, auth_estudiante, seccion, docente, estudiante):
    tarde = _sesion_con_registro(db, seccion, docente, estudiante, estado=EstadoAsistencia.TARDANZA)
    assert _justificar(client, auth_estudiante, tarde.id)["estado_original"] == "TARDANZA"


@pytest.mark.parametrize(
    "archivo, detalle",
    [
        (("notas.txt", b"texto plano", "text/plain"), "Formato no permitido"),
        (("falso.pdf", b"<html>renombrado</html>", "application/pdf"), "Formato no permitido"),
        (("vacio.pdf", b"", "application/pdf"), "vacío"),
    ],
)
def test_comprobante_invalido_no_deja_rastro(client, db, auth_estudiante, ausencia, media_temporal, archivo, detalle):
    resp = client.post(
        f"{API}/asistencias/{ausencia.id}/justificar", data={"motivo": MOTIVO}, files={"archivo": archivo},
        headers=auth_estudiante,
    )
    assert resp.status_code == 400 and detalle in resp.json()["detail"]
    assert not list(media_temporal.rglob("*.*"))
    assert db.scalar(select(Justificacion).where(Justificacion.asistencia_id == ausencia.id)) is None


def test_comprobante_demasiado_grande(client, auth_estudiante, ausencia, monkeypatch):
    monkeypatch.setattr(settings, "JUSTIFICACION_MAX_MB", 1)
    grande = PDF + b"0" * (1024 * 1024)
    resp = client.post(
        f"{API}/asistencias/{ausencia.id}/justificar", data={"motivo": MOTIVO},
        files={"archivo": ("grande.pdf", grande, "application/pdf")}, headers=auth_estudiante,
    )
    assert resp.status_code == 400 and "1 MB" in resp.json()["detail"]


def test_motivo_demasiado_corto(client, auth_estudiante, ausencia):
    _justificar(client, auth_estudiante, ausencia.id, motivo="corto", esperado=422)
    _justificar(client, auth_estudiante, ausencia.id, motivo="   espacios   ", esperado=400)


def test_solo_sus_propias_asistencias(client, db, ausencia, institucion):
    crear_usuario(db, "otro.est@prueba.com", RolUsuario.ESTUDIANTE, institucion.id)
    _justificar(client, bearer(token(client, "otro.est@prueba.com")), ausencia.id, esperado=404)


def test_no_se_justifica_una_asistencia_presente(client, db, auth_estudiante, seccion, docente, estudiante):
    presente = _sesion_con_registro(db, seccion, docente, estudiante, estado=EstadoAsistencia.PRESENTE)
    resp = client.post(f"{API}/asistencias/{presente.id}/justificar", data={"motivo": MOTIVO}, headers=auth_estudiante)
    assert resp.status_code == 409 and "Solo se pueden justificar" in resp.json()["detail"]


def test_no_se_justifica_con_la_sesion_abierta(client, db, auth_estudiante, seccion, docente, estudiante):
    abierta = _sesion_con_registro(db, seccion, docente, estudiante, estado_sesion=EstadoSesion.ABIERTA)
    _justificar(client, auth_estudiante, abierta.id, esperado=409)


def test_plazo_vencido_segun_la_institucion(client, db, auth_estudiante, seccion, docente, estudiante, institucion):
    institucion.configuracion = {**institucion.configuracion, "plazo_justificacion_dias": 3}
    vieja = _sesion_con_registro(db, seccion, docente, estudiante, fecha=date.today() - timedelta(days=4))
    resp = client.post(f"{API}/asistencias/{vieja.id}/justificar", data={"motivo": MOTIVO}, headers=auth_estudiante)
    assert resp.status_code == 409 and "Venció el plazo" in resp.json()["detail"]


def test_una_sola_solicitud_por_registro(client, auth_estudiante, ausencia):
    _justificar(client, auth_estudiante, ausencia.id)
    _justificar(client, auth_estudiante, ausencia.id, esperado=409)


def test_solo_estudiantes_solicitan(client, auth_docente, ausencia):
    _justificar(client, auth_docente, ausencia.id, esperado=403)


# --- Consultas del estudiante -----------------------------------------------

def test_mis_asistencias_indica_que_se_puede_justificar(client, db, auth_estudiante, seccion, docente, estudiante, ausencia):
    _sesion_con_registro(db, seccion, docente, estudiante, estado=EstadoAsistencia.PRESENTE, fecha=date.today() - timedelta(days=1))
    _sesion_con_registro(db, seccion, docente, estudiante, estado_sesion=EstadoSesion.ABIERTA)  # no aparece
    datos = client.get(f"{API}/estudiantes/mis-asistencias", headers=auth_estudiante).json()
    assert datos["periodo"]["nombre"] == "2026-I"
    assert [(i["estado"], i["puede_justificar"]) for i in datos["items"]] == [("AUSENTE", True), ("PRESENTE", False)]
    assert datos["items"][0]["plazo_hasta"] == (date.today() + timedelta(days=7)).isoformat()

    _justificar(client, auth_estudiante, ausencia.id)
    item = client.get(f"{API}/estudiantes/mis-asistencias", headers=auth_estudiante).json()["items"][0]
    assert item["puede_justificar"] is False and item["justificacion"]["estado"] == "PENDIENTE"


# --- Bandeja y permisos -----------------------------------------------------

def test_bandeja_del_docente_solo_de_sus_secciones(client, db, auth_estudiante, auth_docente, auth_admin, ausencia, institucion, docente, estudiante):
    ajena = _seccion(db, institucion.id, sufijo="X")
    otro_doc = crear_usuario(db, "otro.doc@prueba.com", RolUsuario.DOCENTE, institucion.id)
    db.add(SeccionDocente(institucion_id=institucion.id, seccion_id=ajena.id, docente_id=otro_doc.id))
    db.add(Matricula(institucion_id=institucion.id, seccion_id=ajena.id, estudiante_id=estudiante.id))
    db.flush()
    registro_ajeno = _sesion_con_registro(db, ajena, otro_doc, estudiante)
    mia = _justificar(client, auth_estudiante, ausencia.id)
    _justificar(client, auth_estudiante, registro_ajeno.id)

    del_docente = client.get(f"{API}/justificaciones/pendientes", headers=auth_docente).json()
    assert [j["id"] for j in del_docente["items"]] == [mia["id"]]
    assert del_docente["items"][0]["puede_resolver"] is True
    assert del_docente["items"][0]["estudiante"]["email"] == "estudiante@prueba.com"
    assert client.get(f"{API}/justificaciones/pendientes", headers=auth_admin).json()["total"] == 2


def test_docente_no_resuelve_de_otros_colegas(client, db, auth_estudiante, ausencia, institucion):
    j = _justificar(client, auth_estudiante, ausencia.id)
    crear_usuario(db, "otro.doc@prueba.com", RolUsuario.DOCENTE, institucion.id)
    otro = bearer(token(client, "otro.doc@prueba.com"))
    _resolver(client, otro, j["id"], "APROBADA", esperado=404)


def test_sin_delegacion_el_docente_no_resuelve_pero_el_admin_si(client, db, auth_estudiante, auth_docente, auth_admin, ausencia, institucion):
    institucion.configuracion = {**institucion.configuracion, "docente_resuelve_justificaciones": False}
    db.flush()
    j = _justificar(client, auth_estudiante, ausencia.id)
    assert client.get(f"{API}/justificaciones/pendientes", headers=auth_docente).json()["items"][0]["puede_resolver"] is False
    _resolver(client, auth_docente, j["id"], "APROBADA", esperado=403)
    assert _resolver(client, auth_admin, j["id"], "APROBADA")["estado"] == "APROBADA"


def test_estudiante_no_resuelve(client, auth_estudiante, ausencia):
    j = _justificar(client, auth_estudiante, ausencia.id)
    _resolver(client, auth_estudiante, j["id"], "APROBADA", esperado=403)


def test_admin_de_otra_institucion_no_accede(client, db, auth_estudiante, ausencia):
    j = _justificar(client, auth_estudiante, ausencia.id, archivo=("c.pdf", PDF, "application/pdf"))
    inst_b = Institucion(nombre="B", slug="inst-b")
    db.add(inst_b)
    db.flush()
    crear_usuario(db, "admin.b@prueba.com", RolUsuario.ADMIN_INSTITUCION, inst_b.id)
    auth_b = bearer(token(client, "admin.b@prueba.com"))
    assert client.get(f"{API}/justificaciones/pendientes", headers=auth_b).json()["total"] == 0
    _resolver(client, auth_b, j["id"], "APROBADA", esperado=404)
    assert client.get(f"{API}/justificaciones/{j['id']}/documento", headers=auth_b).status_code == 404


# --- Flujo de estados y consistencia ----------------------------------------

def test_aprobar_marca_la_asistencia_como_justificada(client, db, auth_estudiante, auth_docente, ausencia, docente):
    j = _justificar(client, auth_estudiante, ausencia.id)
    resuelta = _resolver(client, auth_docente, j["id"], "APROBADA")
    assert resuelta["estado"] == "APROBADA" and resuelta["fecha_resolucion"] is not None
    assert resuelta["revisado_por_nombre"] == "Nombre Apellido"
    db.expire_all()
    assert db.get(RegistroAsistencia, ausencia.id).estado == EstadoAsistencia.JUSTIFICADO
    justificacion = db.get(Justificacion, uuid.UUID(j["id"]))
    assert justificacion.revisado_por == docente.id

    # Ya no está pendiente y no se resuelve dos veces
    assert client.get(f"{API}/justificaciones/pendientes", headers=auth_docente).json()["total"] == 0
    _resolver(client, auth_docente, j["id"], "RECHAZADA", comentario="Cambio de opinión", esperado=409)


def test_rechazar_exige_comentario_y_mantiene_la_inasistencia(client, db, auth_estudiante, auth_admin, ausencia):
    j = _justificar(client, auth_estudiante, ausencia.id)
    _resolver(client, auth_admin, j["id"], "RECHAZADA", esperado=422)
    _resolver(client, auth_admin, j["id"], "RECHAZADA", comentario="   ", esperado=422)
    rechazada = _resolver(client, auth_admin, j["id"], "RECHAZADA", comentario="El certificado no corresponde a la fecha")
    assert rechazada["estado"] == "RECHAZADA"
    db.expire_all()
    assert db.get(RegistroAsistencia, ausencia.id).estado == EstadoAsistencia.AUSENTE

    # El estudiante lee el motivo del rechazo
    mias = client.get(f"{API}/justificaciones/mis-solicitudes", headers=auth_estudiante).json()
    assert mias[0]["estado"] == "RECHAZADA"
    assert mias[0]["comentario_resolucion"] == "El certificado no corresponde a la fecha"


def test_asistencia_justificada_no_se_modifica_a_mano(client, db, auth_estudiante, auth_admin, ausencia, estudiante):
    j = _justificar(client, auth_estudiante, ausencia.id)
    _resolver(client, auth_admin, j["id"], "APROBADA")
    resp = client.post(
        f"{API}/sesiones/{ausencia.sesion_id}/asistencias/manual",
        json={"estudiante_id": str(estudiante.id), "estado": "AUSENTE"},
        headers=auth_admin,
    )
    assert resp.status_code == 409 and "justificación aprobada" in resp.json()["detail"]


def test_no_se_aprueba_si_la_asistencia_ya_fue_regularizada(client, db, auth_estudiante, auth_admin, ausencia, estudiante):
    j = _justificar(client, auth_estudiante, ausencia.id)
    client.post(
        f"{API}/sesiones/{ausencia.sesion_id}/asistencias/manual",
        json={"estudiante_id": str(estudiante.id), "estado": "PRESENTE"},
        headers=auth_admin,
    )
    resp = client.patch(f"{API}/justificaciones/{j['id']}/resolver", json={"decision": "APROBADA"}, headers=auth_admin)
    assert resp.status_code == 409
    db.expire_all()
    assert db.get(RegistroAsistencia, ausencia.id).estado == EstadoAsistencia.PRESENTE


def test_bandeja_filtra_por_estado(client, db, auth_estudiante, auth_admin, seccion, docente, estudiante, ausencia):
    otra = _sesion_con_registro(db, seccion, docente, estudiante, fecha=date.today() - timedelta(days=1))
    j1 = _justificar(client, auth_estudiante, ausencia.id)
    _justificar(client, auth_estudiante, otra.id)
    _resolver(client, auth_admin, j1["id"], "APROBADA")
    def contar(params):
        return client.get(f"{API}/justificaciones/pendientes", params=params, headers=auth_admin).json()["total"]
    assert contar({}) == 1
    assert contar({"estado": "APROBADA"}) == 1
    assert contar({"todas": True}) == 2


# --- Comprobante ------------------------------------------------------------

def test_descarga_del_comprobante_con_permisos(client, db, auth_estudiante, auth_docente, auth_admin, ausencia, institucion):
    j = _justificar(client, auth_estudiante, ausencia.id, archivo=("certificado médico.pdf", PDF, "application/pdf"))
    url = f"{API}/justificaciones/{j['id']}/documento"
    for headers in (auth_estudiante, auth_docente, auth_admin):
        resp = client.get(url, headers=headers)
        assert resp.status_code == 200 and resp.content == PDF
        assert resp.headers["content-type"] == "application/pdf"
        assert resp.headers["cache-control"] == "no-store"
        assert "certificado%20m%C3%A9dico.pdf" in resp.headers["content-disposition"]

    crear_usuario(db, "otro.doc@prueba.com", RolUsuario.DOCENTE, institucion.id)
    crear_usuario(db, "otro.est@prueba.com", RolUsuario.ESTUDIANTE, institucion.id)
    assert client.get(url, headers=bearer(token(client, "otro.doc@prueba.com"))).status_code == 404
    assert client.get(url, headers=bearer(token(client, "otro.est@prueba.com"))).status_code == 404


def test_descarga_sin_comprobante(client, auth_estudiante, ausencia):
    j = _justificar(client, auth_estudiante, ausencia.id)
    assert client.get(f"{API}/justificaciones/{j['id']}/documento", headers=auth_estudiante).status_code == 404


def test_comprobante_cuyo_archivo_ya_no_existe(client, db, auth_estudiante, ausencia):
    """Si el archivo se perdió (disco efímero), la API responde 404 con un mensaje, no un 500."""
    j = _justificar(client, auth_estudiante, ausencia.id, archivo=("certificado.pdf", PDF, "application/pdf"))
    clave = db.get(Justificacion, uuid.UUID(j["id"])).documento_clave
    obtener_almacenamiento().eliminar(clave)
    resp = client.get(f"{API}/justificaciones/{j['id']}/documento", headers=auth_estudiante)
    assert resp.status_code == 404
    assert resp.json()["detail"] == "El archivo del comprobante ya no está disponible en el servidor"
