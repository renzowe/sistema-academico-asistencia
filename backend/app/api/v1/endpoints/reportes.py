"""Reportes y analítica de asistencia (Fase 13)."""
import uuid
from datetime import date
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, require_tenant_roles
from app.core.exceptions import SolicitudInvalidaError
from app.models import Usuario
from app.models.enums import RolUsuario
from app.schemas.reportes import KPIsInstitucion, ReporteDocente, ResumenEstudiante, SabanaSeccion
from app.services import attendance_service
from app.services.excel_service import nombre_archivo, sabana_a_excel

router = APIRouter(prefix="/reportes")

admin_o_docente = [Depends(require_tenant_roles(RolUsuario.ADMIN_INSTITUCION, RolUsuario.DOCENTE))]
PERIODO_QUERY = Query(None, description="Por defecto, el periodo vigente")


def _validar_rango(desde: date | None, hasta: date | None) -> None:
    if desde and hasta and desde > hasta:
        raise SolicitudInvalidaError("La fecha inicial debe ser anterior o igual a la final")


@router.get(
    "/estudiante/{estudiante_id}/resumen",
    response_model=ResumenEstudiante,
    summary="Asistencia acumulada por asignatura de un estudiante",
    dependencies=[
        Depends(require_tenant_roles(RolUsuario.ESTUDIANTE, RolUsuario.DOCENTE, RolUsuario.ADMIN_INSTITUCION))
    ],
)
def resumen_estudiante(
    estudiante_id: uuid.UUID,
    periodo_id: uuid.UUID | None = PERIODO_QUERY,
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return attendance_service.resumen_estudiante(db, usuario, estudiante_id, periodo_id)


@router.get(
    "/secciones/{seccion_id}/sabana",
    response_model=SabanaSeccion,
    summary="Matriz de asistencia: alumnos × sesiones cerradas",
    dependencies=admin_o_docente,
)
def sabana(
    seccion_id: uuid.UUID,
    desde: date | None = Query(None),
    hasta: date | None = Query(None),
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _validar_rango(desde, hasta)
    return attendance_service.sabana(db, usuario, seccion_id, desde, hasta)


@router.get(
    "/secciones/{seccion_id}/exportar-excel",
    summary="Descarga la matriz de asistencia en Excel (.xlsx)",
    dependencies=admin_o_docente,
    response_class=Response,
)
def exportar_excel(
    seccion_id: uuid.UUID,
    desde: date | None = Query(None),
    hasta: date | None = Query(None),
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _validar_rango(desde, hasta)
    datos = attendance_service.sabana(db, usuario, seccion_id, desde, hasta)
    return Response(
        content=sabana_a_excel(datos),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(nombre_archivo(datos))}",
            "Cache-Control": "no-store",
        },
    )


@router.get(
    "/institucion/kpis",
    response_model=KPIsInstitucion,
    summary="Métricas de la institución (tasa global, secciones con mayor ausentismo)",
    dependencies=[Depends(require_tenant_roles(RolUsuario.ADMIN_INSTITUCION))],
)
def kpis_institucion(
    periodo_id: uuid.UUID | None = PERIODO_QUERY,
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return attendance_service.kpis_institucion(db, usuario, periodo_id)


@router.get(
    "/docente/secciones",
    response_model=ReporteDocente,
    summary="Comparativo de las secciones del docente en sesión",
    dependencies=[Depends(require_tenant_roles(RolUsuario.DOCENTE))],
)
def reporte_docente(
    periodo_id: uuid.UUID | None = PERIODO_QUERY,
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return attendance_service.reporte_docente(db, usuario, periodo_id)
