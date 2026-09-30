"""Pruebas de la Fase 14: rate limiting del login y seguridad perimetral HTTP."""
import pytest
from sqlalchemy import select

from app.core import rate_limit
from app.core.config import settings
from app.core.rate_limit import LimitadorIntentos
from app.models import Auditoria
from app.models.enums import AccionAuditoria
from tests.helpers import AUTH, PASSWORD, bearer, login, token

ORIGEN = "http://localhost:5173"


# --- Limitador (unitario, con reloj simulado) --------------------------------

def test_limitador_ventana_deslizante():
    ahora = [1000.0]
    limitador = LimitadorIntentos(reloj=lambda: ahora[0])
    assert limitador.registrar_fallo("k", 3, 60) is False
    ahora[0] += 10
    assert limitador.registrar_fallo("k", 3, 60) is False
    assert limitador.segundos_bloqueo("k", 3, 60) == 0
    assert limitador.registrar_fallo("k", 3, 60) is True  # alcanza el máximo justo ahora
    assert limitador.segundos_bloqueo("k", 3, 60) == 50  # vence el primer fallo (t=1000) en t=1060
    assert limitador.segundos_bloqueo("otra", 3, 60) == 0

    ahora[0] += 51  # el primer fallo salió de la ventana
    assert limitador.segundos_bloqueo("k", 3, 60) == 0
    limitador.reiniciar("k")
    assert limitador.segundos_bloqueo("k", 1, 60) == 0


# --- Login: fuerza bruta (criterio de aceptación) ----------------------------

def test_fallos_consecutivos_bloquean_la_cuenta_con_429(client, db, docente):
    for _ in range(settings.LOGIN_MAX_FALLOS_CUENTA):
        assert login(client, password="incorrecta").status_code == 401

    resp = login(client)  # incluso con la contraseña correcta
    assert resp.status_code == 429
    assert "Demasiados intentos" in resp.json()["detail"]
    assert 0 < int(resp.headers["Retry-After"]) <= settings.LOGIN_VENTANA_SEGUNDOS
    assert "refresh_token" not in resp.cookies

    [evento] = db.scalars(select(Auditoria).where(Auditoria.accion == AccionAuditoria.LOGIN_BLOQUEADO.value)).all()
    assert evento.valores_nuevos["email"] == "docente@prueba.com"
    assert evento.valores_nuevos["limite_por"] == ["cuenta"]
    assert evento.institucion_id is None and evento.ip_address == "testclient"


def test_bloqueo_por_ip_aunque_rote_de_cuenta(client, docente, admin, monkeypatch):
    monkeypatch.setattr(settings, "LOGIN_MAX_FALLOS_IP", 4)
    for i in range(4):
        assert login(client, email=f"no-existe-{i}@prueba.com", password="x").status_code == 401
    # Otra cuenta, credenciales válidas: la IP ya agotó sus intentos
    assert login(client, email="admin@prueba.com").status_code == 429


def test_el_bloqueo_vence_con_la_ventana(client, docente, monkeypatch):
    ahora = [0.0]
    monkeypatch.setattr(rate_limit.limitador_login, "_reloj", lambda: ahora[0])
    for _ in range(settings.LOGIN_MAX_FALLOS_CUENTA):
        login(client, password="incorrecta")
    assert login(client).status_code == 429
    ahora[0] += settings.LOGIN_VENTANA_SEGUNDOS + 1
    assert login(client).status_code == 200


def test_login_exitoso_reinicia_el_contador_de_la_cuenta(client, docente):
    for _ in range(settings.LOGIN_MAX_FALLOS_CUENTA - 1):
        login(client, password="incorrecta")
    assert login(client).status_code == 200
    for _ in range(settings.LOGIN_MAX_FALLOS_CUENTA - 1):
        assert login(client, password="incorrecta").status_code == 401
    assert login(client).status_code == 200


def test_cuenta_inactiva_no_suma_fallos(client, db, docente):
    docente.esta_activo = False
    db.flush()
    for _ in range(settings.LOGIN_MAX_FALLOS_CUENTA + 1):
        assert login(client).status_code == 403  # la contraseña era correcta


def test_ip_real_detras_de_proxy(client, db, superadmin, monkeypatch):
    cabecera = {"X-Forwarded-For": "6.6.6.6, 203.0.113.9"}  # el cliente falsifica la primera entrada
    client.post(f"{AUTH}/login", json={"email": "super@prueba.com", "password": PASSWORD}, headers=cabecera)
    monkeypatch.setattr(settings, "PROXY_HOPS_CONFIABLES", 1)
    client.post(f"{AUTH}/login", json={"email": "super@prueba.com", "password": PASSWORD}, headers=cabecera)

    ips = [e.ip_address for e in db.scalars(select(Auditoria).order_by(Auditoria.created_at))]
    assert ips == ["testclient", "203.0.113.9"]  # sin proxy configurado se ignora la cabecera


# --- Cabeceras de seguridad ----------------------------------------------------

def test_cabeceras_de_seguridad_en_la_api(client, docente):
    resp = client.get("/api/v1/auth/me", headers=bearer(token(client, "docente@prueba.com")))
    h = resp.headers
    assert h["X-Content-Type-Options"] == "nosniff"
    assert h["X-Frame-Options"] == "DENY"
    assert h["Referrer-Policy"] == "no-referrer"
    assert "default-src 'none'" in h["Content-Security-Policy"]
    assert "frame-ancestors 'none'" in h["Content-Security-Policy"]
    assert h["Cache-Control"] == "no-store"
    assert "Strict-Transport-Security" not in h


def test_cabeceras_tambien_en_errores_y_hsts_configurable(client, monkeypatch):
    assert client.get("/api/v1/auth/me").headers["X-Frame-Options"] == "DENY"  # 401
    monkeypatch.setattr(settings, "HSTS_HABILITADO", True)
    assert "max-age=" in client.get("/health").headers["Strict-Transport-Security"]


def test_la_documentacion_tiene_una_csp_propia(client):
    csp = client.get("/docs").headers["Content-Security-Policy"]
    assert "https://cdn.jsdelivr.net" in csp and "frame-ancestors 'none'" in csp


# --- Filtros de entrada ----------------------------------------------------------

def test_caracter_nul_en_json_rechazado(client, docente):
    resp = client.post(
        f"{AUTH}/login", content=b'{"email": "docente@prueba.com\\u0000", "password": "x"}',
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 400
    assert resp.json()["detail"] == "La solicitud contiene caracteres no permitidos"


def test_caracter_nul_en_la_url_rechazado(client, admin):
    resp = client.get("/api/v1/usuarios?q=a%00b", headers=bearer(token(client, "admin@prueba.com")))
    assert resp.status_code == 400


def test_cuerpo_demasiado_grande(client):
    limite = (settings.JUSTIFICACION_MAX_MB + 1) * 1024 * 1024
    resp = client.post(f"{AUTH}/login", content=b"x" * (limite + 1), headers={"Content-Type": "application/json"})
    assert resp.status_code == 413


def test_json_valido_sigue_funcionando(client, docente):
    """El cuerpo que lee el middleware se entrega intacto a la aplicación."""
    assert login(client).status_code == 200


# --- CORS restrictivo --------------------------------------------------------

def test_cors_permite_el_origen_configurado(client):
    resp = client.options(f"{AUTH}/login", headers={
        "Origin": ORIGEN, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type",
    })
    assert resp.status_code == 200
    assert resp.headers["access-control-allow-origin"] == ORIGEN
    assert resp.headers["access-control-allow-credentials"] == "true"


@pytest.mark.parametrize("cabeceras", [
    {"Origin": "https://sitio-malicioso.example", "Access-Control-Request-Method": "POST"},
    {"Origin": ORIGEN, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "x-cabecera-rara"},
])
def test_cors_rechaza_origenes_y_cabeceras_no_permitidos(client, cabeceras):
    resp = client.options(f"{AUTH}/login", headers=cabeceras)
    assert resp.status_code == 400


def test_cors_expone_content_disposition(client):
    resp = client.get("/health", headers={"Origin": ORIGEN})
    assert "content-disposition" in resp.headers["access-control-expose-headers"].lower()
