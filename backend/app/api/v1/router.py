from fastapi import APIRouter

from app.api.v1.endpoints import (
    administradores,
    auditoria,
    auth,
    carreras,
    cursos,
    instituciones,
    justificaciones,
    mi_institucion,
    mis_cursos,
    periodos,
    qr,
    reportes,
    secciones,
    sesiones,
    usuarios,
    vinculos,
)

# Router principal v1 — se incluirán sub-routers fase por fase
router = APIRouter()

router.include_router(auth.router, prefix="/auth", tags=["Autenticación"])
router.include_router(instituciones.router, prefix="/instituciones", tags=["Instituciones"])
router.include_router(
    administradores.router, prefix="/instituciones", tags=["Administradores institucionales"]
)
router.include_router(usuarios.router, prefix="/usuarios", tags=["Usuarios"])
router.include_router(carreras.router, prefix="/carreras", tags=["Estructura académica"])
router.include_router(periodos.router, prefix="/periodos", tags=["Estructura académica"])
router.include_router(cursos.router, prefix="/cursos", tags=["Estructura académica"])
router.include_router(secciones.router, prefix="/secciones", tags=["Estructura académica"])
router.include_router(vinculos.router, tags=["Matrículas, docentes y horarios"])
router.include_router(mis_cursos.router, tags=["Mis cursos"])
router.include_router(sesiones.router, tags=["Sesiones y asistencia"])
router.include_router(qr.router, tags=["Asistencia por QR"])
router.include_router(justificaciones.router, tags=["Justificaciones"])
router.include_router(reportes.router, tags=["Reportes"])
router.include_router(mi_institucion.router, tags=["Mi institución"])
router.include_router(auditoria.router, tags=["Auditoría"])
