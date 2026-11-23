"""Implementaciones de ProveedorCorreo."""
import json
import smtplib
import ssl
import threading
import urllib.error
import urllib.request
from email.message import EmailMessage
from email.utils import formatdate, make_msgid, parseaddr

from app.services.email.base import Mensaje


class CorreoConsola:
    """
    Desarrollo: imprime el correo en la terminal del backend en lugar de enviarlo.
    Muestra el enlace completo a propósito (para poder abrirlo); no usar en producción.
    """

    def enviar(self, mensaje: Mensaje) -> None:
        linea = "=" * 72
        print(
            f"\n{linea}\n[CORREO · consola] Para: {mensaje.para}\nAsunto: {mensaje.asunto}\n{'-' * 72}\n"
            f"{mensaje.texto}\n{linea}\n",
            flush=True,
        )


class CorreoMemoria:
    """Pruebas: guarda los mensajes enviados para inspeccionarlos."""

    def __init__(self) -> None:
        self.enviados: list[Mensaje] = []
        self._lock = threading.Lock()

    def enviar(self, mensaje: Mensaje) -> None:
        with self._lock:
            self.enviados.append(mensaje)

    def para(self, email: str) -> list[Mensaje]:
        return [m for m in self.enviados if m.para == email]


class CorreoSMTP:
    """
    Envío real por SMTP. Sirve para cualquier proveedor que ofrezca SMTP:
    - Gmail: smtp.gmail.com, 587, starttls, usuario = la cuenta, contraseña de aplicación.
    - Brevo / SendGrid / Mailgun: su host SMTP y credenciales.
    - Mailpit (pruebas locales): localhost, 1025, ninguna.
    """

    def __init__(
        self,
        host: str,
        puerto: int,
        remitente: str,
        usuario: str | None = None,
        password: str | None = None,
        seguridad: str = "starttls",
        timeout: int = 15,
    ) -> None:
        self.host, self.puerto, self.remitente = host, puerto, remitente
        self.usuario, self.password = usuario, password
        self.seguridad, self.timeout = seguridad, timeout

    def _construir(self, mensaje: Mensaje) -> EmailMessage:
        correo = EmailMessage()
        correo["From"] = self.remitente
        correo["To"] = mensaje.para
        correo["Subject"] = mensaje.asunto
        correo["Date"] = formatdate(localtime=True)
        dominio = parseaddr(self.remitente)[1].rpartition("@")[2] or None
        correo["Message-ID"] = make_msgid(domain=dominio)
        correo.set_content(mensaje.texto)
        correo.add_alternative(mensaje.html, subtype="html")
        return correo

    def enviar(self, mensaje: Mensaje) -> None:
        correo = self._construir(mensaje)
        contexto = ssl.create_default_context()
        if self.seguridad == "ssl":
            servidor = smtplib.SMTP_SSL(self.host, self.puerto, timeout=self.timeout, context=contexto)
        else:
            servidor = smtplib.SMTP(self.host, self.puerto, timeout=self.timeout)
        with servidor:
            if self.seguridad == "starttls":
                servidor.starttls(context=contexto)
            if self.usuario:
                servidor.login(self.usuario, self.password or "")
            servidor.send_message(correo)


class CorreoBrevo:
    """
    Envío real por la API HTTP de Brevo (https://developers.brevo.com).
    Útil donde el SMTP saliente está bloqueado (p. ej. el plan gratuito de Render):
    usa HTTPS (puerto 443). El remitente de EMAIL_FROM debe estar verificado en Brevo.
    """

    URL = "https://api.brevo.com/v3/smtp/email"

    def __init__(self, api_key: str, remitente: str, timeout: int = 15) -> None:
        self.api_key, self.timeout = api_key, timeout
        nombre, email = parseaddr(remitente)
        self.remitente = {"email": email, **({"name": nombre} if nombre else {})}

    def _cuerpo(self, mensaje: Mensaje) -> dict:
        return {
            "sender": self.remitente,
            "to": [{"email": mensaje.para}],
            "subject": mensaje.asunto,
            "textContent": mensaje.texto,
            "htmlContent": mensaje.html,
        }

    def enviar(self, mensaje: Mensaje) -> None:
        peticion = urllib.request.Request(
            self.URL,
            data=json.dumps(self._cuerpo(mensaje)).encode("utf-8"),
            headers={"api-key": self.api_key, "Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(peticion, timeout=self.timeout) as respuesta:
                respuesta.read()
        except urllib.error.HTTPError as error:
            # El detalle de Brevo explica el rechazo (clave inválida, remitente no verificado...)
            detalle = error.read().decode("utf-8", "replace")[:300]
            raise RuntimeError(f"Brevo rechazó el envío (HTTP {error.code}): {detalle}") from None
