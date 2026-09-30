"""Pruebas de la Fase 13: reportes, analítica y exportación con umbrales configurables."""
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from io import BytesIO

import pytest
from openpyxl import load_workbook
from sqlalchemy import insert

from app.models import (
    Carrera,
    Curso,
    Institucion,
    Matricula,
    PeriodoAcademico,
    RegistroAsistencia,
    Seccion,
    SeccionDocente,
    SesionClase,
)
from app.models.enums import EstadoAsistencia, EstadoMatricula, EstadoSesion, RolUsuario
from app.schemas.reportes import PoliticaAsistencia
from app.services.attendance_service import Conteo, calcular_indicadores
from tests.helpers import bearer, crear_usuario, token

API = "/api/v1/reportes"
P, T, A, J = (EstadoAsistencia.PRESENTE, EstadoAsistencia.TARDANZA, EstadoAsistencia.AUSENTE, EstadoAsistencia.JUSTIFICADO)


# --- Cálculo (unitario) ------------------------------------------------------

def _politica(umbral=30, tardanzas=0):
    return PoliticaAsistencia(umbral_inasistencia=umbral, tardanzas_por_falta=tardanzas)


def test_indicadores_basicos():
    ind = calcular_indicadores(Conteo(presentes=6, tardanzas=1, ausentes=2, justificados=1), _politica())
    assert (ind.total_sesiones, ind.faltas_computables) == (10, 2)
    assert ind.porcentaje_asistencia == 70.0 and ind.porcentaje_inasistencia == 20.0
    assert ind.en_riesgo is False


@pytest.mark.parametrize("umbral, en_riesgo", [(20, True), (25, True), (30, False)])
def test_alerta_segun_el_umbral_de_la_institucion(umbral, en_riesgo):
    # 1 falta de 4 sesiones = 25 %
    ind = calcular_indicadores(Conteo(presentes=3, ausentes=1), _politica(umbral))
    assert ind.porcentaje_inasistencia == 25.0 and ind.en_riesgo is en_riesgo


def test_tardanzas_acumulan_faltas_si_la_institucion_lo_define():
    conteo = Conteo(presentes=3, tardanzas=7)
    assert calcular_indicadores(conteo, _politica(tardanzas=0)).faltas_computables == 0
    con_regla = calcular_indicadores(conteo, _politica(tardanzas=3))
    assert con_regla.faltas_computables == 2 and con_regla.porcentaje_inasistencia == 20.0


def test_justificadas_no_cuentan_y_sin_sesiones_no_hay_riesgo():
    assert calcular_indicadores(Conteo(justificados=5), _politica(umbral=1)).en_riesgo is False
    assert calcular_indicadores(Conteo(), _politica(umbral=1)).en_riesgo is False


# --- Datos de prueba ---------------------------------------------------------

def _seccion(db, institucion_id, sufijo="", es_actual=True):
    carrera = Carrera(institucion_id=institucion_id, codigo=f"S{sufijo}", nombre="Sistemas")
    periodo = PeriodoAcademico(
        institucion_id=institucion_id, nombre=f"2026-I{sufijo}", es_actual=es_actual,
        fecha_inicio=date(2026, 1, 1), fecha_fin=date(2026, 12, 31),
    )
    db.add_all([carrera, periodo])
    db.flush()
    curso = Curso(institucion_id=institucion_id, carrera_id=carrera.id, codigo=f"CS{sufijo}1", nombre=f"Programación {sufijo}".strip())
    db.add(curso)
    db.flush()
    s = Seccion(institucion_id=institucion_id, curso_id=curso.id, periodo_id=periodo.id, codigo="SEC-01", capacidad_maxima=60)
    db.add(s)
    db.flush()
    return s


def _sesiones(db, seccion, docente, estados_por_estudiante, inicio=date(2026, 9, 1), estado=EstadoSesion.FINALIZADA):
    """Crea una sesión por columna; estados_por_estudiante = {estudiante: [estado|None, ...]}."""
    n = len(next(iter(estados_por_estudiante.values())))
    sesiones = []
    for i in range(n):
        apertura = datetime(2026, 9, 1, 8, tzinfo=timezone.utc) + timedelta(days=i)
        s = SesionClase(
            institucion_id=seccion.institucion_id, seccion_id=seccion.id, abierta_por_id=docente.id,
            fecha=inicio + timedelta(days=i), estado=estado, hora_apertura=apertura,
            hora_cierre=apertura if estado == EstadoSesion.FINALIZADA else None,
        )
        db.add(s)
        sesiones.append(s)
    db.flush()
    for estudiante, estados in estados_por_estudiante.items():
        for s, e in zip(sesiones, estados):
            if e is not None:
                db.add(RegistroAsistencia(
                    institucion_id=seccion.institucion_id, sesion_id=s.id, estudiante_id=estudiante.id, estado=e,
                    fecha_hora_marcado=s.hora_apertura,
                ))
    db.flush()
    return sesiones


def _matricular(db, seccion, *estudiantes, estado=EstadoMatricula.MATRICULADO):
    for e in estudiantes:
        db.add(Matricula(institucion_id=seccion.institucion_id, seccion_id=seccion.id, estudiante_id=e.id, estado=estado))
    db.flush()


@pytest.fixture
def escenario(db, institucion, docente, estudiante):
    """Sección con 3 alumnos y 4 sesiones cerradas + 1 abierta."""
    seccion = _seccion(db, institucion.id)
    db.add(SeccionDocente(institucion_id=institucion.id, seccion_id=seccion.id, docente_id=docente.id, es_titular=True))
    ana = crear_usuario(db, "ana@prueba.com", RolUsuario.ESTUDIANTE, institucion.id)
    nuevo = crear_usuario(db, "nuevo@prueba.com", RolUsuario.ESTUDIANTE, institucion.id)
    retirado = crear_usuario(db, "retirado@prueba.com", RolUsuario.ESTUDIANTE, institucion.id)
    ana.apellidos, estudiante.apellidos, nuevo.apellidos, retirado.apellidos = "Alvarez", "Benitez", "Castro", "Zúñiga"
    _matricular(db, seccion, estudiante, ana, nuevo)
    _matricular(db, seccion, retirado, estado=EstadoMatricula.RETIRADO)
    sesiones = _sesiones(db, seccion, docente, {
        estudiante: [P, A, A, T],      # 50 % de inasistencia
        ana: [P, P, J, P],             # 0 %
        nuevo: [None, None, P, P],     # matriculado tarde
        retirado: [A, A, A, A],
    })
    _sesiones(db, seccion, docente, {estudiante: [A]}, inicio=date(2026, 9, 30), estado=EstadoSesion.ABIERTA)
    return {"seccion": seccion, "sesiones": sesiones, "estudiante": estudiante, "ana": ana, "nuevo": nuevo}


@pytest.fixture
def auth_admin(client, admin):
    return bearer(token(client, "admin@prueba.com"))


@pytest.fixture
def auth_docente(client, docente):
    return bearer(token(client, "docente@prueba.com"))


@pytest.fixture
def auth_estudiante(client, estudiante):
    return bearer(token(client, "estudiante@prueba.com"))


# --- Sábana ------------------------------------------------------------------

def test_sabana_lista_matriculados_y_sesiones_cerradas(client, auth_docente, escenario):
    datos = client.get(f"{API}/secciones/{escenario['seccion'].id}/sabana", headers=auth_docente).json()
    assert [s["fecha"] for s in datos["sesiones"]] == ["2026-09-01", "2026-09-02", "2026-09-03", "2026-09-04"]
    assert [f["estudiante"]["apellidos"] for f in datos["filas"]] == ["Alvarez", "Benitez", "Castro"]  # sin retirados
    benitez = datos["filas"][1]
    assert benitez["estados"] == ["PRESENTE", "AUSENTE", "AUSENTE", "TARDANZA"]
    assert benitez["indicadores"]["porcentaje_inasistencia"] == 50.0 and benitez["indicadores"]["en_riesgo"] is True
    assert datos["filas"][2]["estados"] == [None, None, "PRESENTE", "PRESENTE"]
    assert datos["estudiantes_en_riesgo"] == 1
    assert datos["politica"] == {"umbral_inasistencia": 30, "tardanzas_por_falta": 0}
    assert datos["resumen"]["total_sesiones"] == 10 and datos["resumen"]["ausentes"] == 2


def test_sabana_filtra_por_rango_de_fechas(client, auth_admin, escenario):
    url = f"{API}/secciones/{escenario['seccion'].id}/sabana"
    datos = client.get(url, params={"desde": "2026-09-02", "hasta": "2026-09-03"}, headers=auth_admin).json()
    assert [s["fecha"] for s in datos["sesiones"]] == ["2026-09-02", "2026-09-03"]
    assert datos["filas"][1]["estados"] == ["AUSENTE", "AUSENTE"]
    assert client.get(url, params={"desde": "2026-09-05", "hasta": "2026-09-01"}, headers=auth_admin).status_code == 400


def test_el_umbral_institucional_cambia_las_alertas(client, db, auth_admin, escenario, institucion):
    url = f"{API}/secciones/{escenario['seccion'].id}/sabana"
    institucion.configuracion = {**institucion.configuracion, "umbral_inasistencia": 60}
    db.flush()
    assert client.get(url, headers=auth_admin).json()["estudiantes_en_riesgo"] == 0
    institucion.configuracion = {**institucion.configuracion, "umbral_inasistencia": 50}
    db.flush()
    assert client.get(url, headers=auth_admin).json()["estudiantes_en_riesgo"] == 1


def test_sabana_permisos(client, db, escenario, institucion, auth_estudiante):
    url = f"{API}/secciones/{escenario['seccion'].id}/sabana"
    crear_usuario(db, "otro.doc@prueba.com", RolUsuario.DOCENTE, institucion.id)
    assert client.get(url, headers=bearer(token(client, "otro.doc@prueba.com"))).status_code == 404
    assert client.get(url, headers=auth_estudiante).status_code == 403
    inst_b = Institucion(nombre="B", slug="inst-b")
    db.add(inst_b)
    db.flush()
    crear_usuario(db, "admin.b@prueba.com", RolUsuario.ADMIN_INSTITUCION, inst_b.id)
    assert client.get(url, headers=bearer(token(client, "admin.b@prueba.com"))).status_code == 404


# --- Excel -------------------------------------------------------------------

def test_exportar_excel_legible(client, auth_docente, escenario):
    resp = client.get(f"{API}/secciones/{escenario['seccion'].id}/exportar-excel", headers=auth_docente)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert "attachment" in resp.headers["content-disposition"]
    assert "asistencia_CS1_SEC-01_2026-I.xlsx" in resp.headers["content-disposition"]

    hoja = load_workbook(BytesIO(resp.content)).active  # falla si el archivo está corrupto
    filas = list(hoja.iter_rows(values_only=True))
    cabecera = next(f for f in filas if f and f[0] == "Apellidos")
    assert cabecera[:7] == ("Apellidos", "Nombres", "Documento", "01/09", "02/09", "03/09", "04/09")
    assert cabecera[-3:] == ("% asistencia", "% inasistencia", "Condición")
    benitez = next(f for f in filas if f and f[0] == "Benitez")
    assert benitez[3:7] == ("P", "A", "A", "T")
    assert benitez[-2] == pytest.approx(0.5) and benitez[-1] == "En riesgo"
    castro = next(f for f in filas if f and f[0] == "Castro")
    assert castro[3:5] == ("—", "—")
    assert any(f and f[0] == "Umbral de inasistencia" and f[1] == "30 %" for f in filas)


def test_exportar_excel_sin_sesiones(client, db, auth_admin, institucion):
    vacia = _seccion(db, institucion.id, sufijo="V", es_actual=False)
    resp = client.get(f"{API}/secciones/{vacia.id}/exportar-excel", headers=auth_admin)
    assert resp.status_code == 200
    load_workbook(BytesIO(resp.content))


# --- Resumen del estudiante --------------------------------------------------

def test_resumen_del_propio_estudiante(client, auth_estudiante, escenario):
    datos = client.get(f"{API}/estudiante/{escenario['estudiante'].id}/resumen", headers=auth_estudiante).json()
    assert datos["periodo"]["nombre"] == "2026-I"
    [curso] = datos["cursos"]
    assert curso["curso"]["codigo"] == "CS1"
    assert curso["indicadores"]["porcentaje_asistencia"] == 50.0 and curso["indicadores"]["en_riesgo"] is True


def test_resumen_de_otro_estudiante_no_permitido(client, auth_estudiante, escenario):
    resp = client.get(f"{API}/estudiante/{escenario['ana'].id}/resumen", headers=auth_estudiante)
    assert resp.status_code == 404


def test_resumen_admin_y_docente(client, db, auth_admin, auth_docente, escenario, institucion, docente):
    url = f"{API}/estudiante/{escenario['ana'].id}/resumen"
    assert len(client.get(url, headers=auth_admin).json()["cursos"]) == 1
    # Otra sección de Ana que el docente no dicta: no aparece
    ajena = _seccion(db, institucion.id, sufijo="X", es_actual=False)
    ajena.periodo_id = escenario["seccion"].periodo_id
    _matricular(db, ajena, escenario["ana"])
    assert len(client.get(url, headers=auth_admin).json()["cursos"]) == 2
    assert len(client.get(url, headers=auth_docente).json()["cursos"]) == 1
    # Un estudiante que no está en sus secciones: 404 para el docente
    ajeno = crear_usuario(db, "ajeno@prueba.com", RolUsuario.ESTUDIANTE, institucion.id)
    assert client.get(f"{API}/estudiante/{ajeno.id}/resumen", headers=auth_docente).status_code == 404


def test_resumen_sin_periodo_vigente(client, auth_estudiante, estudiante):
    datos = client.get(f"{API}/estudiante/{estudiante.id}/resumen", headers=auth_estudiante).json()
    assert datos["periodo"] is None and datos["cursos"] == []


# --- KPIs y comparativos -----------------------------------------------------

def test_kpis_de_la_institucion(client, db, auth_admin, escenario, institucion, docente, estudiante):
    otra = _seccion(db, institucion.id, sufijo="B", es_actual=False)
    otra.periodo_id = escenario["seccion"].periodo_id
    _matricular(db, otra, estudiante)
    _sesiones(db, otra, docente, {estudiante: [A, A, P]})
    datos = client.get(f"{API}/institucion/kpis", headers=auth_admin).json()
    assert datos["sesiones_cerradas"] == 7
    assert datos["matriculas_en_riesgo"] == 2
    # Ordenadas de mayor a menor ausentismo
    assert [s["curso"]["codigo"] for s in datos["secciones"]] == ["CSB1", "CS1"]
    assert datos["secciones"][0]["indicadores"]["porcentaje_inasistencia"] == pytest.approx(66.7)
    assert datos["secciones"][1]["total_estudiantes"] == 3


def test_kpis_solo_para_el_administrador(client, auth_docente, escenario):
    assert client.get(f"{API}/institucion/kpis", headers=auth_docente).status_code == 403


def test_comparativo_del_docente_solo_sus_secciones(client, db, auth_docente, escenario, institucion):
    ajena = _seccion(db, institucion.id, sufijo="Z", es_actual=False)
    ajena.periodo_id = escenario["seccion"].periodo_id
    db.flush()
    datos = client.get(f"{API}/docente/secciones", headers=auth_docente).json()
    assert [s["seccion_id"] for s in datos["secciones"]] == [str(escenario["seccion"].id)]
    assert datos["secciones"][0]["estudiantes_en_riesgo"] == 1


# --- Configuración de la institución (admin) --------------------------------

def test_admin_consulta_y_actualiza_la_configuracion(client, auth_admin, escenario):
    url = "/api/v1/institucion/configuracion"
    actual = client.get(url, headers=auth_admin).json()
    assert actual["umbral_inasistencia"] == 30 and actual["tardanzas_por_falta"] == 0
    nueva = {**actual, "umbral_inasistencia": 20, "tardanzas_por_falta": 2}
    assert client.put(url, json=nueva, headers=auth_admin).json()["umbral_inasistencia"] == 20
    kpis = client.get(f"{API}/institucion/kpis", headers=auth_admin).json()
    assert kpis["politica"] == {"umbral_inasistencia": 20, "tardanzas_por_falta": 2}
    assert client.put(url, json={**nueva, "umbral_inasistencia": 0}, headers=auth_admin).status_code == 422


def test_solo_el_admin_edita_la_configuracion_de_su_institucion(client, auth_docente, superadmin):
    url = "/api/v1/institucion/configuracion"
    assert client.get(url, headers=auth_docente).status_code == 403
    assert client.get(url, headers=bearer(token(client, "super@prueba.com"))).status_code == 403


# --- Rendimiento -------------------------------------------------------------

def test_sabana_de_50_alumnos_y_30_sesiones_en_menos_de_500ms(client, db, auth_admin, institucion, docente):
    seccion = _seccion(db, institucion.id, sufijo="R", es_actual=False)
    alumnos = [crear_usuario(db, f"perf{i}@prueba.com", RolUsuario.ESTUDIANTE, institucion.id) for i in range(50)]
    _matricular(db, seccion, *alumnos)
    sesiones = []
    for i in range(30):
        apertura = datetime(2026, 9, 1, 8, tzinfo=timezone.utc) + timedelta(days=i)
        s = SesionClase(
            institucion_id=institucion.id, seccion_id=seccion.id, abierta_por_id=docente.id,
            fecha=date(2026, 9, 1) + timedelta(days=i), estado=EstadoSesion.FINALIZADA,
            hora_apertura=apertura, hora_cierre=apertura,
        )
        db.add(s)
        sesiones.append(s)
    db.flush()
    estados = [P, P, P, T, A]
    db.execute(insert(RegistroAsistencia), [
        {"id": uuid.uuid4(), "institucion_id": institucion.id, "sesion_id": s.id, "estudiante_id": a.id,
         "estado": estados[(i + j) % 5]}
        for i, s in enumerate(sesiones) for j, a in enumerate(alumnos)
    ])
    db.flush()

    url = f"{API}/secciones/{seccion.id}/sabana"
    client.get(url, headers=auth_admin)  # calentamiento (planes de consulta, imports)
    inicio = time.perf_counter()
    resp = client.get(url, headers=auth_admin)
    duracion_ms = (time.perf_counter() - inicio) * 1000

    assert resp.status_code == 200
    datos = resp.json()
    assert len(datos["filas"]) == 50 and len(datos["sesiones"]) == 30
    print(f"\nSábana 50 alumnos × 30 sesiones: {duracion_ms:.0f} ms")
    assert duracion_ms < 500, f"La sábana tardó {duracion_ms:.0f} ms"
