"""
Excepciones de dominio lanzadas por la capa de servicios. main.py las traduce
a respuestas HTTP con el formato estándar de FastAPI: {"detail": "..."}.
"""
from fastapi import Request
from fastapi.responses import JSONResponse


class DomainError(Exception):
    status_code = 400

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class SolicitudInvalidaError(DomainError):
    status_code = 400


class ProhibidoError(DomainError):
    status_code = 403


class NotFoundError(DomainError):
    status_code = 404


class ConflictError(DomainError):
    status_code = 409


class DemasiadasSolicitudesError(DomainError):
    status_code = 429


async def domain_error_handler(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, DomainError)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
