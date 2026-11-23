"""Proveedor de correo Brevo (API HTTPS), con la API simulada: no se envía nada real."""
import io
import json
import urllib.error

import pytest
from pydantic import ValidationError

from app.core.config import Settings, settings
from app.services import email as correo
from app.services.email import CorreoBrevo, Mensaje
from app.services.email import proveedores

MENSAJE = Mensaje(para="ana@prueba.com", asunto="Activa tu cuenta", texto="Hola Ana", html="<p>Hola Ana</p>")


class _Respuesta(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_envia_el_mensaje_a_la_api_de_brevo(monkeypatch):
    capturada = {}

    def urlopen_falso(peticion, timeout):
        capturada.update(url=peticion.full_url, metodo=peticion.get_method(), timeout=timeout,
                         cabeceras={k.lower(): v for k, v in peticion.header_items()},
                         cuerpo=json.loads(peticion.data))
        return _Respuesta(b'{"messageId": "<1@brevo>"}')

    monkeypatch.setattr(proveedores.urllib.request, "urlopen", urlopen_falso)
    CorreoBrevo("xkeysib-prueba", "Sistema de Asistencia <remitente@prueba.com>", timeout=7).enviar(MENSAJE)

    assert capturada["url"] == "https://api.brevo.com/v3/smtp/email"
    assert capturada["metodo"] == "POST" and capturada["timeout"] == 7
    assert capturada["cabeceras"]["api-key"] == "xkeysib-prueba"
    assert capturada["cuerpo"] == {
        "sender": {"email": "remitente@prueba.com", "name": "Sistema de Asistencia"},
        "to": [{"email": "ana@prueba.com"}],
        "subject": "Activa tu cuenta",
        "textContent": "Hola Ana",
        "htmlContent": "<p>Hola Ana</p>",
    }


def test_remitente_sin_nombre():
    assert CorreoBrevo("k", "remitente@prueba.com").remitente == {"email": "remitente@prueba.com"}


def test_rechazo_de_brevo_incluye_el_motivo(monkeypatch):
    def urlopen_falso(peticion, timeout):
        raise urllib.error.HTTPError(peticion.full_url, 400, "Bad Request", {},
                                     io.BytesIO(b'{"message": "sender not valid"}'))

    monkeypatch.setattr(proveedores.urllib.request, "urlopen", urlopen_falso)
    with pytest.raises(RuntimeError, match=r"HTTP 400.*sender not valid"):
        CorreoBrevo("k", "remitente@prueba.com").enviar(MENSAJE)


def test_configuracion_brevo_exige_la_clave():
    base = {"DATABASE_URL": "postgresql://u:p@h/db", "SECRET_KEY": "x" * 40, "_env_file": None}
    with pytest.raises(ValidationError, match="BREVO_API_KEY"):
        Settings(EMAIL_BACKEND="brevo", **base)
    assert Settings(EMAIL_BACKEND="brevo", BREVO_API_KEY="xkeysib-prueba", **base).EMAIL_BACKEND == "brevo"


def test_email_backend_brevo_selecciona_el_proveedor(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_BACKEND", "brevo")
    monkeypatch.setattr(settings, "BREVO_API_KEY", "xkeysib-prueba")
    monkeypatch.setattr(settings, "EMAIL_FROM", "Sistema <remitente@prueba.com>")
    correo._desde_configuracion.cache_clear()
    try:
        proveedor = correo._desde_configuracion()
        assert isinstance(proveedor, CorreoBrevo)
        assert proveedor.api_key == "xkeysib-prueba"
        assert proveedor.remitente == {"email": "remitente@prueba.com", "name": "Sistema"}
    finally:
        correo._desde_configuracion.cache_clear()
