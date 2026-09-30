"""
Almacenamiento de comprobantes de justificación (plan, decisión pendiente n.º 1).

Adaptador desacoplado: en desarrollo guarda en disco (MEDIA_ROOT); en producción
(Fase 17) se sustituirá por un bucket privado (Supabase Storage) implementando
la misma interfaz. Los archivos nunca se sirven como estáticos: se entregan por
un endpoint que verifica permisos.
"""
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from app.core.config import settings
from app.core.exceptions import SolicitudInvalidaError

# Firmas (magic bytes) de los tipos aceptados: se valida el contenido, no solo la extensión
_FIRMAS: dict[str, tuple[str, str]] = {
    "pdf": ("application/pdf", ".pdf"),
    "jpeg": ("image/jpeg", ".jpg"),
    "png": ("image/png", ".png"),
    "webp": ("image/webp", ".webp"),
}


def detectar_tipo(contenido: bytes) -> tuple[str, str] | None:
    """(tipo MIME, extensión) según la firma del archivo, o None si no es un tipo aceptado."""
    if contenido.startswith(b"%PDF-"):
        return _FIRMAS["pdf"]
    if contenido.startswith(b"\xff\xd8\xff"):
        return _FIRMAS["jpeg"]
    if contenido.startswith(b"\x89PNG\r\n\x1a\n"):
        return _FIRMAS["png"]
    if contenido[:4] == b"RIFF" and contenido[8:12] == b"WEBP":
        return _FIRMAS["webp"]
    return None


@dataclass(frozen=True)
class ArchivoGuardado:
    clave: str
    tipo_mime: str
    tamano_bytes: int


def validar_comprobante(contenido: bytes) -> tuple[str, str]:
    """Valida tamaño y tipo; retorna (tipo MIME, extensión). Lanza 400 con un motivo claro."""
    maximo = settings.JUSTIFICACION_MAX_MB * 1024 * 1024
    if not contenido:
        raise SolicitudInvalidaError("El comprobante está vacío")
    if len(contenido) > maximo:
        raise SolicitudInvalidaError(f"El comprobante supera el máximo de {settings.JUSTIFICACION_MAX_MB} MB")
    tipo = detectar_tipo(contenido)
    if tipo is None:
        raise SolicitudInvalidaError("Formato no permitido. Adjunte un PDF o una imagen JPG, PNG o WEBP")
    return tipo


class Almacenamiento(Protocol):
    def guardar(self, carpeta: str, contenido: bytes) -> ArchivoGuardado: ...
    def leer(self, clave: str) -> bytes: ...
    def eliminar(self, clave: str) -> None: ...


class AlmacenamientoLocal:
    """Guarda en disco bajo MEDIA_ROOT con nombres aleatorios (sin datos del usuario)."""

    def __init__(self, raiz: Path) -> None:
        self.raiz = raiz.resolve()

    def _ruta(self, clave: str) -> Path:
        ruta = (self.raiz / clave).resolve()
        # Defensa ante claves manipuladas ("../"): la ruta debe quedar dentro de la raíz
        if self.raiz not in ruta.parents:
            raise ValueError("Clave de almacenamiento inválida")
        return ruta

    def guardar(self, carpeta: str, contenido: bytes) -> ArchivoGuardado:
        tipo_mime, extension = validar_comprobante(contenido)
        clave = f"{carpeta}/{uuid.uuid4().hex}{extension}"
        ruta = self._ruta(clave)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_bytes(contenido)
        return ArchivoGuardado(clave=clave, tipo_mime=tipo_mime, tamano_bytes=len(contenido))

    def leer(self, clave: str) -> bytes:
        return self._ruta(clave).read_bytes()

    def eliminar(self, clave: str) -> None:
        self._ruta(clave).unlink(missing_ok=True)


def obtener_almacenamiento() -> Almacenamiento:
    return AlmacenamientoLocal(Path(settings.MEDIA_ROOT))
