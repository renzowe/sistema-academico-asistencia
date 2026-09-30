from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.exceptions import DomainError, domain_error_handler
from app.core.seguridad_http import MiddlewareSeguridad
from app.api.v1.router import router as api_v1_router

# ---------------------------------------------------------------------------
# Instancia principal de la aplicación FastAPI
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Sistema Académico SaaS - API",
    description=(
        "API REST del Sistema de Control de Asistencia Académica Multiinstitución. "
        "Arquitectura SaaS con aislamiento multi-tenant por institucion_id."
    ),
    version="0.1.0",
    docs_url="/docs" if settings.DOCS_HABILITADOS else None,
    redoc_url="/redoc" if settings.DOCS_HABILITADOS else None,
    openapi_url="/openapi.json" if settings.DOCS_HABILITADOS else None,
)

# ---------------------------------------------------------------------------
# Middlewares. Starlette ejecuta primero el último agregado: CORS queda por
# fuera, así también las respuestas de rechazo del middleware de seguridad
# (400/413) llevan las cabeceras CORS y el frontend puede leerlas.
# ---------------------------------------------------------------------------
# Cabeceras de seguridad, filtros de entrada y contexto para la auditoría
app.add_middleware(MiddlewareSeguridad)

# CORS restrictivo: solo los orígenes configurados, con los métodos y
# cabeceras que usa el frontend (credenciales: cookie HttpOnly del refresh)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    # Nombre del Excel exportado y espera sugerida tras un 429
    expose_headers=["Content-Disposition", "Retry-After"],
    max_age=600,
)

# Errores de dominio de la capa de servicios -> respuestas HTTP {"detail": ...}
app.add_exception_handler(DomainError, domain_error_handler)

# ---------------------------------------------------------------------------
# Incluir routers de la API v1
# ---------------------------------------------------------------------------
app.include_router(api_v1_router, prefix="/api/v1")

# ---------------------------------------------------------------------------
# Endpoints de salud y diagnóstico (sin autenticación)
# ---------------------------------------------------------------------------

@app.get("/health", tags=["Sistema"], summary="Health check del servidor")
def health_check():
    """
    Verifica que el servidor FastAPI está activo y respondiendo.
    Usado por el frontend para mostrar el indicador de conectividad.
    """
    return {"status": "ok", "app": "Sistema Academico SaaS"}


@app.get("/api/v1/ping", tags=["Sistema"], summary="Ping del API v1")
def ping():
    """Endpoint de diagnóstico rápido para la versión 1 del API."""
    return {"message": "pong", "version": "v1"}
