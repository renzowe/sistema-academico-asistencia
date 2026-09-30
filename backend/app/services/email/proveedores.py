"""Implementaciones de ProveedorCorreo."""
import smtplib
import ssl
import threading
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
