"""
Seguridad perimetral HTTP (Fase 14), en un único middleware ASGI:

- Contexto de la petición (IP real y User-Agent) para la bitácora de auditoría.
- Rechazo temprano de cuerpos demasiado grandes (413) y de caracteres NUL en
  la URL o en cuerpos JSON (400): PostgreSQL no admite NUL en textos y, sin
  este filtro, llegarían a la base de datos como error 500.
- Cabeceras de seguridad en todas las respuestas (CSP, X-Frame-Options, ...).
"""
from contextvars import ContextVar
from dataclasses import dataclass

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings


@dataclass(frozen=True)
class ContextoPeticion:
    ip: str | None = None
    user_agent: str | None = None


_contexto: ContextVar[ContextoPeticion] = ContextVar("contexto_peticion", default=ContextoPeticion())


def contexto_actual() -> ContextoPeticion:
    """IP y User-Agent de la petición en curso (vacío fuera de una petición HTTP)."""
    return _contexto.get()


def ip_cliente(scope: Scope, headers: Headers) -> str | None:
    """
    IP del cliente. Detrás de N proxies de confianza se toma la N-ésima entrada
    desde el final de X-Forwarded-For (las anteriores las controla el cliente).
    """
    hops = settings.PROXY_HOPS_CONFIABLES
    if hops:
        reenviadas = [ip.strip() for ip in headers.get("x-forwarded-for", "").split(",") if ip.strip()]
        if len(reenviadas) >= hops:
            return reenviadas[-hops][:45]
    cliente = scope.get("client")
    return cliente[0][:45] if cliente else None


# La API solo devuelve JSON y archivos: nada que cargar, ni embeber en marcos
CSP_API = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
# Swagger UI y ReDoc cargan sus recursos desde jsDelivr y usan scripts en línea
CSP_DOCS = (
    "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com; img-src 'self' data: https://fastapi.tiangolo.com "
    "https://cdn.redoc.ly; worker-src 'self' blob:; frame-ancestors 'none'"
)
RUTAS_DOCS = ("/docs", "/redoc")

CABECERAS_FIJAS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
}


def max_cuerpo_bytes() -> int:
    """El cuerpo más grande legítimo es un comprobante de justificación (+1 MB de margen)."""
    return (settings.JUSTIFICACION_MAX_MB + 1) * 1024 * 1024


class MiddlewareSeguridad:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        ruta: str = scope.get("path", "")
        user_agent = headers.get("user-agent")
        token = _contexto.set(
            ContextoPeticion(ip=ip_cliente(scope, headers), user_agent=user_agent[:500] if user_agent else None)
        )
        enviar = self._con_cabeceras(send, ruta)
        try:
            if b"%00" in scope.get("query_string", b"") or "\x00" in ruta:
                await _error(400, "La solicitud contiene caracteres no permitidos")(scope, receive, enviar)
                return

            longitud = headers.get("content-length", "")
            if longitud.isdigit() and int(longitud) > max_cuerpo_bytes():
                await _error(413, "La solicitud excede el tamaño máximo permitido")(scope, receive, enviar)
                return

            if headers.get("content-type", "").startswith("application/json"):
                cuerpo = await _leer_cuerpo(receive)
                if cuerpo is None:
                    await _error(413, "La solicitud excede el tamaño máximo permitido")(scope, receive, enviar)
                    return
                if b"\\u0000" in cuerpo or b"\x00" in cuerpo:
                    await _error(400, "La solicitud contiene caracteres no permitidos")(scope, receive, enviar)
                    return
                receive = _reproducir(cuerpo, receive)

            await self.app(scope, receive, enviar)
        finally:
            _contexto.reset(token)

    @staticmethod
    def _con_cabeceras(send: Send, ruta: str) -> Send:
        es_docs = ruta.startswith(RUTAS_DOCS)

        async def enviar(mensaje: Message) -> None:
            if mensaje["type"] == "http.response.start":
                cabeceras = MutableHeaders(scope=mensaje)
                for nombre, valor in CABECERAS_FIJAS.items():
                    cabeceras.setdefault(nombre, valor)
                cabeceras.setdefault("Content-Security-Policy", CSP_DOCS if es_docs else CSP_API)
                if ruta.startswith("/api/"):
                    # Respuestas con datos personales: que ningún caché intermedio las guarde
                    cabeceras.setdefault("Cache-Control", "no-store")
                if settings.HSTS_HABILITADO:
                    cabeceras.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
            await send(mensaje)

        return enviar


def _error(codigo: int, detalle: str) -> JSONResponse:
    return JSONResponse(status_code=codigo, content={"detail": detalle})


async def _leer_cuerpo(receive: Receive) -> bytes | None:
    """Lee el cuerpo completo; None si supera el máximo (aunque no declare Content-Length)."""
    partes: list[bytes] = []
    total = 0
    while True:
        mensaje = await receive()
        if mensaje["type"] == "http.disconnect":
            break
        parte = mensaje.get("body", b"")
        total += len(parte)
        if total > max_cuerpo_bytes():
            return None
        partes.append(parte)
        if not mensaje.get("more_body", False):
            break
    return b"".join(partes)


def _reproducir(cuerpo: bytes, original: Receive) -> Receive:
    """
    Entrega a la aplicación el cuerpo ya leído, como si llegara de la red; las
    lecturas posteriores esperan en el canal real (p. ej. la desconexión).
    """
    entregado = False

    async def receive() -> Message:
        nonlocal entregado
        if not entregado:
            entregado = True
            return {"type": "http.request", "body": cuerpo, "more_body": False}
        return await original()

    return receive
