"""
Fase 16 · Activación de cuentas por invitación y recuperación de contraseña.

Los correos se capturan con CorreoMemoria (fixture `correo` de conftest): las
pruebas leen el enlace como lo haría el usuario desde su bandeja.
"""
import threading
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import delete, select, text, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import SolicitudInvalidaError
from app.core.security import hash_token
from app.models import Auditoria, Institucion, RefreshToken, TokenCuenta, Usuario
from app.models.enums import AccionAuditoria, RolUsuario, TipoTokenCuenta
from app.services import token_cuenta_service
from app.services.email import CorreoConsola, CorreoSMTP, Mensaje, plantillas
from tests.helpers import AUTH, PASSWORD, bearer, crear_usuario, login, token, token_del_correo

API = "/api/v1"
NUEVA = "Mi-Clave-Propia-2026"


@pytest.fixture
def auth_admin(client, admin):
    return bearer(token(client, "admin@prueba.com"))


def _crear_docente(client, auth_admin, email="nuevo@prueba.com", nombres="Lucía"):
    resp = client.post(f"{API}/usuarios", json={
        "email": email, "nombres": nombres, "apellidos": "Torres", "rol": "DOCENTE",
    }, headers=auth_admin)
    assert resp.status_code == 201, resp.text
    return resp.json()


def _enlace(correo, email) -> str:
    return token_del_correo(correo.para(email)[-1])


def _activar(client, tok, password=NUEVA):
    return client.post(f"{AUTH}/activar", json={"token": tok, "password": password})


def _restablecer(client, tok, password=NUEVA):
    return client.post(f"{AUTH}/restablecer-password", json={"token": tok, "password": password})


# --- Invitación y activación (ciclo completo) ----------------------------------

def test_creacion_invitacion_activacion_y_login(client, db, auth_admin, correo):
    creado = _crear_docente(client, auth_admin)
    assert creado["estado_cuenta"] == "PENDIENTE_ACTIVACION"

    [invitacion] = correo.para("nuevo@prueba.com")
    assert invitacion.asunto == "Activa tu cuenta · Instituto Prueba"
    assert f"{settings.frontend_url}/activar-cuenta#token=" in invitacion.texto
    assert "72 horas" in invitacion.texto and "Lucía" in invitacion.html
    tok = token_del_correo(invitacion)

    # La cuenta pendiente no puede iniciar sesión
    pendiente = login(client, "nuevo@prueba.com", "loquesea")
    assert pendiente.status_code == 403 and "pendiente de activación" in pendiente.json()["detail"]

    # La página verifica el enlace (sin consumirlo) y muestra datos mínimos
    info = client.post(f"{AUTH}/verificar-token", json={"token": tok})
    assert info.status_code == 200
    assert info.json() | {"expira_en": None} == {
        "tipo": "INVITACION", "nombres": "Lucía", "email": "n***@prueba.com",
        "institucion": "Instituto Prueba", "expira_en": None,
    }
    assert client.post(f"{AUTH}/verificar-token", json={"token": tok}).status_code == 200  # sigue vigente

    assert _activar(client, tok).status_code == 200
    assert login(client, "nuevo@prueba.com", NUEVA).status_code == 200
    usuario = client.get(f"{API}/usuarios/{creado['id']}", headers=auth_admin).json()
    assert usuario["estado_cuenta"] == "ACTIVADA" and usuario["invitacion_expira_en"] is None

    # El mismo enlace no se puede volver a usar
    otra_vez = _activar(client, tok, "Otra-Clave-2026")
    assert otra_vez.status_code == 400 and "no es válido" in otra_vez.json()["detail"]
    assert client.post(f"{AUTH}/verificar-token", json={"token": tok}).status_code == 400


def test_password_debil_se_rechaza_sin_consumir_el_enlace(client, auth_admin, correo):
    _crear_docente(client, auth_admin)
    tok = _enlace(correo, "nuevo@prueba.com")
    assert _activar(client, tok, "corta").status_code == 422
    assert _activar(client, tok).status_code == 200


def test_enlace_vencido_y_reenvio_que_invalida_el_anterior(client, db, auth_admin, correo):
    creado = _crear_docente(client, auth_admin)
    viejo = _enlace(correo, "nuevo@prueba.com")
    db.execute(update(TokenCuenta).where(TokenCuenta.token_hash == hash_token(viejo))
               .values(expires_at=datetime.now(timezone.utc) - timedelta(minutes=1)))
    assert _activar(client, viejo).status_code == 400  # vencido

    # Reenvío: nuevo enlace; el anterior deja de valer aunque se "reviva"
    resp = client.post(f"{API}/usuarios/{creado['id']}/invitacion", headers=auth_admin)
    assert resp.status_code == 202 and "nuevo@prueba.com" in resp.json()["detail"]
    nuevo = _enlace(correo, "nuevo@prueba.com")
    assert nuevo != viejo and len(correo.para("nuevo@prueba.com")) == 2
    db.execute(update(TokenCuenta).where(TokenCuenta.token_hash == hash_token(viejo))
               .values(expires_at=datetime.now(timezone.utc) + timedelta(hours=1)))
    assert _activar(client, viejo).status_code == 400
    assert _activar(client, nuevo).status_code == 200


def test_reenvio_segun_estado_de_la_cuenta(client, auth_admin, docente, correo):
    creado = _crear_docente(client, auth_admin)
    # Pendiente: se reenvía invitación, no enlace de recuperación
    rec = client.post(f"{API}/usuarios/{creado['id']}/recuperacion", headers=auth_admin)
    assert rec.status_code == 409 and "pendiente de activación" in rec.json()["detail"]
    # Activada: se envía enlace de recuperación, no invitación
    inv = client.post(f"{API}/usuarios/{docente.id}/invitacion", headers=auth_admin)
    assert inv.status_code == 409 and "ya está activada" in inv.json()["detail"]
    assert client.post(f"{API}/usuarios/{docente.id}/recuperacion", headers=auth_admin).status_code == 202


def test_limite_de_reenvios_por_usuario(client, auth_admin, correo):
    creado = _crear_docente(client, auth_admin)
    ruta = f"{API}/usuarios/{creado['id']}/invitacion"
    for _ in range(settings.REENVIOS_MAX_POR_USUARIO):
        assert client.post(ruta, headers=auth_admin).status_code == 202
    assert client.post(ruta, headers=auth_admin).status_code == 429


def test_corregir_el_correo_invalida_la_invitacion_enviada(client, auth_admin, correo):
    creado = _crear_docente(client, auth_admin, email="mal.escrito@prueba.com")
    tok = _enlace(correo, "mal.escrito@prueba.com")
    datos = {"email": "bien.escrito@prueba.com", "nombres": "Lucía", "apellidos": "Torres"}
    editado = client.put(f"{API}/usuarios/{creado['id']}", json=datos, headers=auth_admin).json()
    assert editado["invitacion_expira_en"] is None  # hay que reenviarla a la dirección correcta
    assert _activar(client, tok).status_code == 400
    client.post(f"{API}/usuarios/{creado['id']}/invitacion", headers=auth_admin)
    assert _activar(client, _enlace(correo, "bien.escrito@prueba.com")).status_code == 200


def test_si_falla_el_alta_no_sale_ningun_correo(client, auth_admin, docente, correo):
    resp = client.post(f"{API}/usuarios", json={
        "email": "docente@prueba.com", "nombres": "X", "apellidos": "Y", "rol": "DOCENTE"}, headers=auth_admin)
    assert resp.status_code == 409
    assert correo.enviados == []


# --- Estados que bloquean --------------------------------------------------------

def test_usuario_desactivado_no_puede_activar_y_el_enlace_no_se_gasta(client, db, auth_admin, correo):
    creado = _crear_docente(client, auth_admin)
    tok = _enlace(correo, "nuevo@prueba.com")
    client.patch(f"{API}/usuarios/{creado['id']}/status", json={"esta_activo": False}, headers=auth_admin)
    assert client.post(f"{AUTH}/verificar-token", json={"token": tok}).status_code == 400
    assert _activar(client, tok).status_code == 400
    # No se le puede reenviar nada mientras esté desactivado
    assert client.post(f"{API}/usuarios/{creado['id']}/invitacion", headers=auth_admin).status_code == 409
    # Al reactivarlo, el enlace original (no consumido) vuelve a servir
    client.patch(f"{API}/usuarios/{creado['id']}/status", json={"esta_activo": True}, headers=auth_admin)
    assert _activar(client, tok).status_code == 200


def test_institucion_suspendida_no_puede_activar_ni_restablecer(client, db, auth_admin, institucion, docente, correo):
    _crear_docente(client, auth_admin)
    invitacion = _enlace(correo, "nuevo@prueba.com")
    client.post(f"{AUTH}/olvide-password", json={"email": "docente@prueba.com"})
    recuperacion = _enlace(correo, "docente@prueba.com")
    institucion.esta_activa = False
    db.flush()
    assert _activar(client, invitacion).status_code == 400
    assert _restablecer(client, recuperacion).status_code == 400
    # Y ya no se emiten enlaces
    client.post(f"{AUTH}/olvide-password", json={"email": "docente@prueba.com"})
    assert len(correo.para("docente@prueba.com")) == 1


def test_un_tipo_de_enlace_no_sirve_para_el_otro(client, auth_admin, docente, correo):
    _crear_docente(client, auth_admin)
    invitacion = _enlace(correo, "nuevo@prueba.com")
    client.post(f"{AUTH}/olvide-password", json={"email": "docente@prueba.com"})
    recuperacion = _enlace(correo, "docente@prueba.com")
    assert _restablecer(client, invitacion).status_code == 400
    assert _activar(client, recuperacion).status_code == 400
    assert _activar(client, invitacion).status_code == 200
    assert _restablecer(client, recuperacion).status_code == 200


# --- Olvidé mi contraseña ----------------------------------------------------------

@pytest.mark.parametrize("email", ["docente@prueba.com", "no-existe@prueba.com", "pendiente@prueba.com", "inactivo@prueba.com"])
def test_olvide_password_responde_siempre_igual(client, db, institucion, docente, correo, email):
    pendiente = crear_usuario(db, "pendiente@prueba.com", RolUsuario.DOCENTE, institucion.id)
    pendiente.activado_at, pendiente.hashed_password = None, None
    crear_usuario(db, "inactivo@prueba.com", RolUsuario.DOCENTE, institucion.id).esta_activo = False
    db.flush()

    resp = client.post(f"{AUTH}/olvide-password", json={"email": email.upper()})
    assert resp.status_code == 202
    assert resp.json() == {"detail": (
        "Si el correo corresponde a una cuenta activa, recibirás un enlace para restablecer "
        "tu contraseña. Revisa también la carpeta de spam."
    )}
    # Solo la cuenta activa y activada recibe el correo
    assert len(correo.enviados) == (1 if email == "docente@prueba.com" else 0)


def test_recuperacion_completa_revoca_sesiones(client, db, docente, correo):
    login(client)  # sesión abierta del docente
    client.post(f"{AUTH}/olvide-password", json={"email": "docente@prueba.com"})
    [mensaje] = correo.para("docente@prueba.com")
    assert "30 minutos" in mensaje.texto and "/restablecer-password#token=" in mensaje.texto
    tok = token_del_correo(mensaje)

    info = client.post(f"{AUTH}/verificar-token", json={"token": tok}).json()
    assert info["tipo"] == "RECUPERACION" and info["email"] == "d***@prueba.com"
    assert _restablecer(client, tok).status_code == 200

    assert client.post(f"{AUTH}/refresh").status_code == 401  # sesión previa revocada
    assert db.scalars(select(RefreshToken).where(
        RefreshToken.usuario_id == docente.id, RefreshToken.is_revoked.is_(False))).all() == []
    assert login(client, password=PASSWORD).status_code == 401
    assert login(client, password=NUEVA).status_code == 200
    assert _restablecer(client, tok, "Otra-Clave-2026").status_code == 400  # un solo uso


def test_nueva_solicitud_invalida_la_anterior(client, docente, correo):
    client.post(f"{AUTH}/olvide-password", json={"email": "docente@prueba.com"})
    primero = _enlace(correo, "docente@prueba.com")
    client.post(f"{AUTH}/olvide-password", json={"email": "docente@prueba.com"})
    segundo = _enlace(correo, "docente@prueba.com")
    assert _restablecer(client, primero).status_code == 400
    assert _restablecer(client, segundo).status_code == 200


def test_el_superadmin_inicial_tambien_recupera_por_correo(client, superadmin, correo):
    client.post(f"{AUTH}/olvide-password", json={"email": "super@prueba.com"})
    assert _restablecer(client, _enlace(correo, "super@prueba.com")).status_code == 200
    assert login(client, "super@prueba.com", NUEVA).status_code == 200


# --- Límites de solicitudes -----------------------------------------------------------

def test_olvide_password_limitado_por_correo(client, docente, correo):
    for _ in range(settings.RECUPERACION_MAX_POR_CORREO):
        assert client.post(f"{AUTH}/olvide-password", json={"email": "docente@prueba.com"}).status_code == 202
    resp = client.post(f"{AUTH}/olvide-password", json={"email": "docente@prueba.com"})
    assert resp.status_code == 429 and "Retry-After" in resp.headers
    assert len(correo.enviados) == settings.RECUPERACION_MAX_POR_CORREO
    # Otro correo desde la misma IP todavía puede (el límite por IP es mayor)
    assert client.post(f"{AUTH}/olvide-password", json={"email": "otro@prueba.com"}).status_code == 202


def test_olvide_password_limitado_por_ip(client, monkeypatch):
    monkeypatch.setattr(settings, "RECUPERACION_MAX_POR_IP", 3)
    for i in range(3):
        assert client.post(f"{AUTH}/olvide-password", json={"email": f"x{i}@prueba.com"}).status_code == 202
    assert client.post(f"{AUTH}/olvide-password", json={"email": "y@prueba.com"}).status_code == 429


@pytest.mark.parametrize("ruta", ["verificar-token", "activar", "restablecer-password"])
def test_enlaces_invalidos_repetidos_se_bloquean_por_ip(client, monkeypatch, ruta):
    monkeypatch.setattr(settings, "TOKEN_MAX_FALLOS_IP", 3)
    cuerpo = {"token": "x" * 43, "password": NUEVA}
    for _ in range(3):
        assert client.post(f"{AUTH}/{ruta}", json=cuerpo).status_code == 400
    assert client.post(f"{AUTH}/{ruta}", json=cuerpo).status_code == 429


# --- Aislamiento y permisos ------------------------------------------------------------

def test_reenvios_respetan_institucion_y_rol(client, db, auth_admin, superadmin, institucion, docente, admin):
    otra = Institucion(nombre="Otra", slug="otra")
    db.add(otra)
    db.flush()
    docente_b = crear_usuario(db, "doc@otra.edu", RolUsuario.DOCENTE, otra.id)
    for accion in ("invitacion", "recuperacion"):
        # Admin de A sobre un docente de B
        assert client.post(f"{API}/usuarios/{docente_b.id}/{accion}", headers=auth_admin).status_code == 404
        # Admin de A sobre otro administrador (fuera de su matriz de permisos)
        assert client.post(f"{API}/usuarios/{admin.id}/{accion}", headers=auth_admin).status_code == 404
    auth_super = bearer(token(client, "super@prueba.com"))
    for usuario in (docente, docente_b):
        # El SUPERADMIN solo gestiona administradores
        ruta = f"{API}/instituciones/{usuario.institucion_id}/administradores/{usuario.id}/recuperacion"
        assert client.post(ruta, headers=auth_super).status_code == 404


def test_superadmin_reenvia_invitacion_a_un_administrador(client, db, superadmin, institucion, correo):
    auth_super = bearer(token(client, "super@prueba.com"))
    base = f"{API}/instituciones/{institucion.id}/administradores"
    creado = client.post(base, json={"email": "rosa@prueba.com", "nombres": "Rosa", "apellidos": "Q"}, headers=auth_super).json()
    assert client.post(f"{base}/{creado['id']}/invitacion", headers=auth_super).status_code == 202
    assert len(correo.para("rosa@prueba.com")) == 2
    assert _activar(client, _enlace(correo, "rosa@prueba.com")).status_code == 200


# --- Datos: nada en claro, trazabilidad -------------------------------------------------

def test_no_hay_tokens_en_claro_en_la_base_de_datos(client, db, auth_admin, docente, correo):
    _crear_docente(client, auth_admin)
    client.post(f"{AUTH}/olvide-password", json={"email": "docente@prueba.com"})
    enlaces = [token_del_correo(m) for m in correo.enviados]
    assert len(enlaces) == 2
    volcado = " ".join(
        str(fila) for tabla in ("token_cuenta", "auditoria", "usuario")
        for fila in db.execute(text(f"SELECT * FROM {tabla}")).all()
    )
    for tok in enlaces:
        assert tok not in volcado
        assert hash_token(tok) in volcado  # solo el hash


def test_auditoria_del_ciclo(client, db, auth_admin, admin, docente, correo):
    creado = _crear_docente(client, auth_admin)
    _activar(client, _enlace(correo, "nuevo@prueba.com"))
    client.post(f"{AUTH}/olvide-password", json={"email": "docente@prueba.com"})
    _restablecer(client, _enlace(correo, "docente@prueba.com"))

    eventos = {e.accion: e for e in db.scalars(select(Auditoria))}
    assert eventos["INVITACION_ENVIADA"].usuario_id == admin.id
    activada = eventos["CUENTA_ACTIVADA"]
    assert activada.usuario_id == uuid.UUID(creado["id"]) and activada.institucion_id == admin.institucion_id
    solicitada = eventos["RECUPERACION_SOLICITADA"]
    assert solicitada.usuario_id is None and solicitada.valores_nuevos["origen"] == "autoservicio"
    assert eventos["PASSWORD_RESTABLECIDA"].usuario_id == docente.id
    assert NUEVA not in str([e.valores_nuevos for e in eventos.values()])


# --- Consumo atómico con peticiones simultáneas (datos confirmados) ----------------------

def test_el_mismo_enlace_usado_a_la_vez_solo_funciona_una_vez(engine):
    sufijo = uuid.uuid4().hex[:8]
    with Session(engine) as db:
        inst = Institucion(nombre=f"Token {sufijo}", slug=f"token-{sufijo}")
        db.add(inst)
        db.flush()
        usuario = crear_usuario(db, f"u.{sufijo}@prueba.com", RolUsuario.DOCENTE, inst.id)
        usuario.activado_at, usuario.hashed_password = None, None
        tok = "t" + uuid.uuid4().hex * 2
        db.add(TokenCuenta(usuario_id=usuario.id, tipo=TipoTokenCuenta.INVITACION, token_hash=hash_token(tok),
                           expires_at=datetime.now(timezone.utc) + timedelta(hours=1)))
        db.commit()
        ids = (inst.id, usuario.id)

    resultados: list[str] = []
    barrera = threading.Barrier(6)

    def consumir():
        with Session(engine) as db:
            barrera.wait()
            try:
                token_cuenta_service._consumir(db, tok, TipoTokenCuenta.INVITACION)
                db.commit()
                resultados.append("ok")
            except SolicitudInvalidaError:
                db.rollback()
                resultados.append("rechazado")

    hilos = [threading.Thread(target=consumir) for _ in range(6)]
    try:
        for h in hilos:
            h.start()
        for h in hilos:
            h.join(timeout=30)
        assert sorted(resultados) == ["ok"] + ["rechazado"] * 5
    finally:
        with Session(engine) as db:
            db.execute(delete(TokenCuenta).where(TokenCuenta.usuario_id == ids[1]))
            db.execute(delete(Usuario).where(Usuario.id == ids[1]))
            db.execute(delete(Institucion).where(Institucion.id == ids[0]))
            db.commit()


# --- Servicio de correo -------------------------------------------------------------------

def test_plantillas_escapan_los_datos_del_usuario():
    mensaje = plantillas.invitacion(
        para="a@b.c", nombres='<script>alert("x")</script>', rol="DOCENTE", institucion="Uni & Co",
        enlace="http://localhost:5173/activar-cuenta#token=abc", expira=datetime.now(timezone.utc), horas=72,
    )
    assert "<script>" not in mensaje.html and "&lt;script&gt;" in mensaje.html
    assert "Uni &amp; Co" in mensaje.html
    assert "como docente" in mensaje.texto


def test_correo_por_consola_muestra_el_enlace(capsys):
    CorreoConsola().enviar(Mensaje(para="a@b.c", asunto="Hola", texto="Enlace: http://x/#token=abc", html="<p>x</p>"))
    salida = capsys.readouterr().out
    assert "Para: a@b.c" in salida and "#token=abc" in salida


class _SMTPFalso:
    """Reemplaza smtplib.SMTP/SMTP_SSL y registra lo que el proveedor hace."""
    registro: list = []

    def __init__(self, host, puerto, timeout=None, context=None):
        self.registro.append(("conectar", host, puerto, context is not None))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.registro.append(("cerrar",))

    def starttls(self, context=None):
        self.registro.append(("starttls",))

    def login(self, usuario, password):
        self.registro.append(("login", usuario, password))

    def send_message(self, correo):
        self.registro.append(("enviar", correo))


@pytest.mark.parametrize("seguridad,esperado", [
    ("starttls", ["conectar", "starttls", "login", "enviar", "cerrar"]),
    ("ssl", ["conectar", "login", "enviar", "cerrar"]),
    ("ninguna", ["conectar", "enviar", "cerrar"]),
])
def test_proveedor_smtp(monkeypatch, seguridad, esperado):
    import app.services.email.proveedores as proveedores

    _SMTPFalso.registro = []
    monkeypatch.setattr(proveedores.smtplib, "SMTP", _SMTPFalso)
    monkeypatch.setattr(proveedores.smtplib, "SMTP_SSL", _SMTPFalso)
    usuario = None if seguridad == "ninguna" else "cuenta@gmail.com"
    smtp = CorreoSMTP("smtp.gmail.com", 587, "Asistencia <cuenta@gmail.com>", usuario, "clave-app", seguridad)
    smtp.enviar(Mensaje(para="dest@x.com", asunto="Asunto", texto="Texto plano", html="<p>HTML</p>"))

    assert [paso[0] for paso in _SMTPFalso.registro] == esperado
    correo = _SMTPFalso.registro[-2][1]
    assert correo["To"] == "dest@x.com" and correo["From"] == "Asistencia <cuenta@gmail.com>"
    assert correo["Subject"] == "Asunto" and correo["Message-ID"].endswith("@gmail.com>")
    partes = [p.get_content_type() for p in correo.iter_parts()]
    assert partes == ["text/plain", "text/html"]


def test_el_proveedor_se_elige_por_configuracion(monkeypatch):
    import app.services.email as email

    email.usar_proveedor(None)
    email._desde_configuracion.cache_clear()
    try:
        monkeypatch.setattr(settings, "EMAIL_BACKEND", "console")
        assert isinstance(email.obtener_proveedor(), CorreoConsola)
        email._desde_configuracion.cache_clear()
        monkeypatch.setattr(settings, "EMAIL_BACKEND", "smtp")
        monkeypatch.setattr(settings, "SMTP_HOST", "smtp.gmail.com")
        proveedor = email.obtener_proveedor()
        assert isinstance(proveedor, CorreoSMTP) and proveedor.host == "smtp.gmail.com"
    finally:
        email._desde_configuracion.cache_clear()


def test_un_fallo_del_proveedor_no_rompe_la_peticion(client, auth_admin):
    import app.services.email as email

    class ProveedorCaido:
        def enviar(self, mensaje):
            raise ConnectionError("SMTP caído")

    email.usar_proveedor(ProveedorCaido())
    resp = client.post(f"{API}/usuarios", json={"email": "z@prueba.com", "nombres": "Z", "apellidos": "Z", "rol": "DOCENTE"}, headers=auth_admin)
    assert resp.status_code == 201  # el usuario se crea; el admin puede reenviar la invitación
