"""
Correo saliente desacoplado (Fase 16).

- `obtener_proveedor()` elige la implementación según EMAIL_BACKEND.
- `despachar()` programa el envío en segundo plano (BackgroundTasks), después
  de confirmar la transacción: si la operación falla no sale ningún correo.
- Los errores de envío se registran sin el contenido (que incluye el enlace).
"""
import logging
from functools import lru_cache

from fastapi import BackgroundTasks

from app.core.config import settings
from app.services.email.base import Mensaje, ProveedorCorreo
from app.services.email.proveedores import CorreoBrevo, CorreoConsola, CorreoMemoria, CorreoSMTP

__all__ = [
    "Mensaje", "ProveedorCorreo", "CorreoBrevo", "CorreoConsola", "CorreoMemoria", "CorreoSMTP",
    "despachar", "obtener_proveedor",
]

logger = logging.getLogger("app.email")

_proveedor_forzado: ProveedorCorreo | None = None


@lru_cache
def _desde_configuracion() -> ProveedorCorreo:
    if settings.EMAIL_BACKEND == "smtp":
        return CorreoSMTP(
            host=settings.SMTP_HOST or "",
            puerto=settings.SMTP_PORT,
            remitente=settings.EMAIL_FROM,
            usuario=settings.SMTP_USER,
            password=settings.SMTP_PASSWORD,
            seguridad=settings.SMTP_SEGURIDAD,
            timeout=settings.SMTP_TIMEOUT_SEGUNDOS,
        )
    if settings.EMAIL_BACKEND == "brevo":
        return CorreoBrevo(
            api_key=settings.BREVO_API_KEY or "",
            remitente=settings.EMAIL_FROM,
            timeout=settings.SMTP_TIMEOUT_SEGUNDOS,
        )
    return CorreoConsola()


def obtener_proveedor() -> ProveedorCorreo:
    return _proveedor_forzado or _desde_configuracion()


def usar_proveedor(proveedor: ProveedorCorreo | None) -> None:
    """Sustituye el proveedor (pruebas). None vuelve al configurado."""
    global _proveedor_forzado
    _proveedor_forzado = proveedor


def _enviar_seguro(mensaje: Mensaje) -> None:
    try:
        obtener_proveedor().enviar(mensaje)
    except Exception:  # un fallo de correo no debe romper la petición ya respondida
        logger.exception("No se pudo enviar el correo '%s' a %s", mensaje.asunto, mensaje.para)


def despachar(tareas: BackgroundTasks, *mensajes: Mensaje | None) -> None:
    for mensaje in mensajes:
        if mensaje is not None:
            tareas.add_task(_enviar_seguro, mensaje)
