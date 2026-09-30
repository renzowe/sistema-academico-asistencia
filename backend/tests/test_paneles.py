"""Conteos agregados de los paneles de inicio (SUPERADMIN y ADMIN_INSTITUCION)."""
from datetime import date, datetime, timedelta, timezone

import pytest

from app.models import Carrera, Institucion, Justificacion, Matricula, SesionClase
from app.models.enums import EstadoAsistencia, EstadoMatricula, EstadoSesion, RolUsuario
from tests.helpers import bearer, crear_usuario, token
from tests.test_justificaciones import _seccion, _sesion_con_registro

API = "/api/v1"


def _sesion(db, seccion, docente, fecha):
    ahora = datetime.now(timezone.utc)
    db.add(SesionClase(
        institucion_id=seccion.institucion_id, seccion_id=seccion.id, abierta_por_id=docente.id,
        fecha=fecha, estado=EstadoSesion.FINALIZADA, hora_apertura=ahora, hora_cierre=ahora,
    ))
    db.flush()


# --- SUPERADMIN ----------------------------------------------------------------

def test_estadisticas_globales_de_la_plataforma(client, db, superadmin, institucion, admin, docente, estudiante):
    # Institución activa cuyo único administrador está desactivado: nadie puede operarla
    huerfana = Institucion(nombre="Sin admin", slug="sin-admin")
    db.add(huerfana)
    db.flush()
    crear_usuario(db, "admin@huerfana.com", RolUsuario.ADMIN_INSTITUCION, huerfana.id).esta_activo = False
    # Suspendida y sin administrador: no cuenta (ya está fuera de servicio)
    db.add(Institucion(nombre="Suspendida", slug="suspendida", esta_activa=False))
    seccion = _seccion(db, institucion.id)
    _sesion(db, seccion, docente, date.today())
    _sesion(db, seccion, docente, date.today() - timedelta(days=6))
    _sesion(db, seccion, docente, date.today() - timedelta(days=7))  # fuera de la ventana
    db.flush()

    datos = client.get(f"{API}/instituciones/estadisticas", headers=bearer(token(client, "super@prueba.com"))).json()
    assert datos["total"] == 3 and datos["activas"] == 2 and datos["suspendidas"] == 1
    assert (datos["administradores"], datos["docentes"], datos["estudiantes"]) == (2, 1, 1)
    assert datos["total_usuarios"] == 4
    assert datos["activas_sin_administrador"] == 1
    assert datos["sesiones_ultimos_7_dias"] == 2
    assert datos["instituciones_con_actividad"] == 1


# --- ADMIN_INSTITUCION -----------------------------------------------------------

URL_RESUMEN = f"{API}/institucion/resumen"


def test_resumen_sin_periodo_vigente(client, admin):
    datos = client.get(URL_RESUMEN, headers=bearer(token(client, "admin@prueba.com"))).json()
    assert datos == {
        "periodo": None, "estudiantes_activos": 0, "docentes_activos": 0, "carreras_activas": 0,
        "cursos": 0, "secciones": 0, "matriculas": 0, "justificaciones_pendientes": 0,
    }


def test_resumen_de_la_institucion(client, db, admin, institucion, docente, estudiante):
    crear_usuario(db, "inactivo@prueba.com", RolUsuario.ESTUDIANTE, institucion.id).esta_activo = False
    vigente = _seccion(db, institucion.id)  # periodo vigente
    antigua = _seccion(db, institucion.id, sufijo="B")  # otro periodo (no vigente)
    db.add(Carrera(institucion_id=institucion.id, codigo="OFF", nombre="Cerrada", esta_activa=False))
    otro = crear_usuario(db, "otro@prueba.com", RolUsuario.ESTUDIANTE, institucion.id)
    db.add_all([
        Matricula(institucion_id=institucion.id, seccion_id=vigente.id, estudiante_id=estudiante.id),
        Matricula(institucion_id=institucion.id, seccion_id=vigente.id, estudiante_id=otro.id, estado=EstadoMatricula.RETIRADO),
        Matricula(institucion_id=institucion.id, seccion_id=antigua.id, estudiante_id=estudiante.id),
    ])
    db.flush()
    registro = _sesion_con_registro(db, vigente, docente, estudiante, estado=EstadoAsistencia.AUSENTE)
    db.add(Justificacion(
        institucion_id=institucion.id, asistencia_id=registro.id,
        motivo="Cita médica", estado_original=EstadoAsistencia.AUSENTE,
    ))
    db.flush()

    datos = client.get(URL_RESUMEN, headers=bearer(token(client, "admin@prueba.com"))).json()
    assert datos["periodo"]["nombre"] == "2026-I"
    assert datos["estudiantes_activos"] == 2 and datos["docentes_activos"] == 1
    assert datos["carreras_activas"] == 2 and datos["cursos"] == 2
    assert datos["secciones"] == 1  # solo las del periodo vigente
    assert datos["matriculas"] == 1  # vigentes y no retiradas
    assert datos["justificaciones_pendientes"] == 1


def test_resumen_aislado_por_institucion(client, db, admin, institucion):
    otra = Institucion(nombre="Otra", slug="otra")
    db.add(otra)
    db.flush()
    crear_usuario(db, "admin@otra.com", RolUsuario.ADMIN_INSTITUCION, otra.id)
    for i in range(3):
        crear_usuario(db, f"e{i}@otra.com", RolUsuario.ESTUDIANTE, otra.id)
    _seccion(db, otra.id)

    datos = client.get(URL_RESUMEN, headers=bearer(token(client, "admin@prueba.com"))).json()
    assert datos["estudiantes_activos"] == 0 and datos["cursos"] == 0 and datos["periodo"] is None
    assert client.get(URL_RESUMEN, headers=bearer(token(client, "admin@otra.com"))).json()["estudiantes_activos"] == 3


@pytest.mark.parametrize("email", ["docente@prueba.com", "estudiante@prueba.com", "super@prueba.com"])
def test_resumen_solo_para_el_administrador(client, docente, estudiante, superadmin, email):
    assert client.get(URL_RESUMEN, headers=bearer(token(client, email))).status_code == 403
