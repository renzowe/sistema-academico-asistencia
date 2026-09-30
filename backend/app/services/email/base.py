from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Mensaje:
    """Correo listo para enviar: la lógica de negocio solo construye esto."""
    para: str
    asunto: str
    texto: str
    html: str


class ProveedorCorreo(Protocol):
    """
    Interfaz común de envío. Cambiar de proveedor (consola, SMTP de Gmail,
    Brevo, SendGrid, Mailpit...) es cuestión de configuración: la activación y
    la recuperación de contraseña no dependen de la implementación.
    """

    def enviar(self, mensaje: Mensaje) -> None: ...
