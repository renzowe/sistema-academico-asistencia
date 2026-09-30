"""Pruebas de la Fase 9: sesiones de clase y registro manual de asistencia."""
import threading
import uuid
from datetime import date, datetime, time

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Carrera,
    Curso,
    Horario,
    Institucion,
    Matricula,
    PeriodoAcademico,
    RegistroAsistencia,
    Seccion,
    SeccionDocente,
    SesionClase,
    Usuario,
)
from app.models.enums import EstadoAsistencia, EstadoMatricula, EstadoSesion, RolUsuario
from app.schemas.asistencia import MarcaAsistencia
from app.services import asistencia_service
from app.services.asistencia_service import resumir
from tests.helpers import bearer, crear_usuario, token

API = "/api/v1"


# --- Datos de prueba --------------------------------------------------------

def _seccion(db, institucion_id, sufijo=""):
    carrera = Carrera(institucion_id=institucion_id, codigo=f"SIS{sufijo}", nombre="Sistemas")
    periodo = PeriodoAcademico(
        # Solo un periodo vigente por institución: los adicionales no lo son
        institucion_id=institucion_id, nombre=f"2026-I{sufijo}", es_actual=sufijo in ("", "C"),
        fecha_inicio=date(2026, 3, 1), fecha_fin=date(2026, 12, 31),
    )
    db.add_all([carrera, periodo])
    db.flush()
    curso = Curso(institucion_id=institucion_id, carrera_id=carrera.id, codigo=f"CS{sufijo}1", nombre="Programación")
    db.add(curso)
    db.flush()
    seccion = Seccion(
        institucion_id=institucion_id, curso_id=curso.id, periodo_id=periodo.id, codigo="SEC-01", capacidad_maxima=40
    )
    db.add(seccion)
    db.flush()
    return seccion


def _matricular(db, seccion, estudiante, estado=EstadoMatricula.MATRICULADO):
    db.add(Matricula(
        institucion_id=seccion.institucion_id, seccion_id=seccion.id, estudiante_id=estudiante.id, estado=estado
    ))
    db.flush()


@pytest.fixture
def seccion(db, institucion, docente):
    s = _seccion(db, institucion.id)
    db.add(SeccionDocente(institucion_id=institucion.id, seccion_id=s.id, docente_id=docente.id, es_titular=True))
    db.flush()
    return s


@pytest.fixture
def estudiantes(db, institucion, seccion):
    lista = [
        crear_usuario(db, f"alumno{i}@prueba.com", RolUsuario.ESTUDIANTE, institucion.id) for i in range(3)
    ]
    for e in lista:
        _matricular(db, seccion, e)
    return lista


@pytest.fixture
def auth_docente(client, docente):
    return bearer(token(client, "docente@prueba.com"))


@pytest.fixture
def auth_admin(client, admin):
    return bearer(token(client, "admin@prueba.com"))


def _abrir(client, headers, seccion_id, esperado=201, **datos):
    resp = client.post(f"{API}/secciones/{seccion_id}/sesiones", json=datos or None, headers=headers)
    assert resp.status_code == esperado, resp.text
    return resp.json()


def _marca(estudiante, estado, **extra):
    return {"estudiante_id": str(estudiante.id), "estado": estado, **extra}


# --- Cálculo de estados (unitario) -----------------------------------------

def test_resumir_estados():
    A, P, T, J = (EstadoAsistencia.AUSENTE, EstadoAsistencia.PRESENTE, EstadoAsistencia.TARDANZA, EstadoAsistencia.JUSTIFICADO)
    resumen = resumir([(P, True), (P, True), (T, True), (A, True), (A, False), (J, True)])
    assert resumen.model_dump() == {
        "total": 6, "presentes": 2, "tardanzas": 1, "ausentes": 2, "justificados": 1, "sin_marcar": 1,
    }
    assert resumir([]).total == 0


# --- Apertura ---------------------------------------------------------------

def test_docente_abre_sesion_y_se_precargan_los_matriculados(client, db, auth_docente, seccion, estudiantes, institucion):
    retirado = crear_usuario(db, "retirado@prueba.com", RolUsuario.ESTUDIANTE, institucion.id)
    _matricular(db, seccion, retirado, EstadoMatricula.RETIRADO)

    sesion = _abrir(client, auth_docente, seccion.id)
    assert sesion["estado"] == "ABIERTA" and sesion["fecha"] == date.today().isoformat()
    assert sesion["resumen"] == {
        "total": 3, "presentes": 0, "tardanzas": 0, "ausentes": 3, "justificados": 0, "sin_marcar": 3,
    }
    lista = client.get(f"{API}/sesiones/{sesion['id']}/asistencias", headers=auth_docente).json()
    assert [a["estado"] for a in lista["asistencias"]] == ["AUSENTE"] * 3
    assert all(a["metodo"] is None and a["fecha_hora_marcado"] is None for a in lista["asistencias"])
    assert "retirado@prueba.com" not in {a["estudiante"]["email"] for a in lista["asistencias"]}


def test_solo_una_sesion_abierta_por_seccion(client, auth_docente, seccion):
    _abrir(client, auth_docente, seccion.id)
    resp = client.post(f"{API}/secciones/{seccion.id}/sesiones", headers=auth_docente)
    assert resp.status_code == 409 and "ya tiene una sesión abierta" in resp.json()["detail"]


def test_bd_impide_dos_sesiones_abiertas(db, seccion, docente):
    for _ in range(2):
        db.add(SesionClase(
            institucion_id=seccion.institucion_id, seccion_id=seccion.id, abierta_por_id=docente.id, fecha=date.today()
        ))
    with pytest.raises(IntegrityError):
        db.flush()


def test_sesion_se_vincula_al_horario_de_hoy(client, db, auth_docente, seccion):
    hoy = datetime.now().isoweekday()
    otro_dia = Horario(institucion_id=seccion.institucion_id, seccion_id=seccion.id,
                       dia_semana=hoy % 7 + 1, hora_inicio=time(8), hora_fin=time(10))
    de_hoy = Horario(institucion_id=seccion.institucion_id, seccion_id=seccion.id,
                     dia_semana=hoy, hora_inicio=time(0, 0), hora_fin=time(23, 59, 59))
    db.add_all([otro_dia, de_hoy])
    db.flush()
    assert _abrir(client, auth_docente, seccion.id)["horario_id"] == str(de_hoy.id)


def test_horario_indicado_debe_ser_de_la_seccion(client, db, auth_docente, seccion, institucion):
    otra = _seccion(db, institucion.id, sufijo="X")
    ajeno = Horario(institucion_id=institucion.id, seccion_id=otra.id, dia_semana=1, hora_inicio=time(8), hora_fin=time(9))
    db.add(ajeno)
    db.flush()
    _abrir(client, auth_docente, seccion.id, esperado=404, horario_id=str(ajeno.id))


def test_docente_no_asignado_no_abre_ni_consulta(client, db, seccion, institucion):
    crear_usuario(db, "otro.docente@prueba.com", RolUsuario.DOCENTE, institucion.id)
    headers = bearer(token(client, "otro.docente@prueba.com"))
    _abrir(client, headers, seccion.id, esperado=404)
    assert client.get(f"{API}/secciones/{seccion.id}/sesiones", headers=headers).status_code == 404


def test_admin_puede_abrir_sesion(client, auth_admin, seccion, estudiantes):
    assert _abrir(client, auth_admin, seccion.id)["resumen"]["total"] == 3


@pytest.mark.parametrize("email", ["estudiante@prueba.com", "super@prueba.com"])
def test_estudiante_y_superadmin_sin_acceso(client, seccion, estudiante, superadmin, email):
    headers = bearer(token(client, email))
    assert client.post(f"{API}/secciones/{seccion.id}/sesiones", headers=headers).status_code == 403


# --- Marcado ----------------------------------------------------------------

def test_marcado_manual_individual(client, auth_docente, seccion, estudiantes, docente):
    sesion = _abrir(client, auth_docente, seccion.id)
    resp = client.post(
        f"{API}/sesiones/{sesion['id']}/asistencias/manual",
        json=_marca(estudiantes[0], "TARDANZA", observaciones="  Llegó 10 min tarde  "),
        headers=auth_docente,
    )
    assert resp.status_code == 200
    datos = resp.json()
    marcado = next(a for a in datos["asistencias"] if a["estudiante"]["id"] == str(estudiantes[0].id))
    assert marcado["estado"] == "TARDANZA" and marcado["metodo"] == "MANUAL_DOCENTE"
    assert marcado["fecha_hora_marcado"] is not None and marcado["observaciones"] == "Llegó 10 min tarde"
    assert datos["sesion"]["resumen"]["tardanzas"] == 1 and datos["sesion"]["resumen"]["sin_marcar"] == 2


def test_marcado_masivo_y_actualizacion(client, db, auth_docente, seccion, estudiantes):
    sesion = _abrir(client, auth_docente, seccion.id)
    url = f"{API}/sesiones/{sesion['id']}/asistencias/masivo"
    lista = [_marca(estudiantes[0], "PRESENTE"), _marca(estudiantes[1], "PRESENTE"), _marca(estudiantes[2], "AUSENTE")]
    resumen = client.post(url, json={"registros": lista}, headers=auth_docente).json()["sesion"]["resumen"]
    assert (resumen["presentes"], resumen["ausentes"], resumen["sin_marcar"]) == (2, 1, 0)

    # Volver a guardar actualiza (no duplica)
    client.post(url, json={"registros": [_marca(estudiantes[2], "PRESENTE")]}, headers=auth_docente)
    total = db.scalar(select(func.count(RegistroAsistencia.id)).where(RegistroAsistencia.sesion_id == uuid.UUID(sesion["id"])))
    assert total == 3


def test_masivo_es_todo_o_nada(client, db, auth_docente, seccion, estudiantes, institucion):
    no_matriculado = crear_usuario(db, "fuera@prueba.com", RolUsuario.ESTUDIANTE, institucion.id)
    sesion = _abrir(client, auth_docente, seccion.id)
    resp = client.post(
        f"{API}/sesiones/{sesion['id']}/asistencias/masivo",
        json={"registros": [_marca(estudiantes[0], "PRESENTE"), _marca(no_matriculado, "PRESENTE")]},
        headers=auth_docente,
    )
    assert resp.status_code == 409 and "no matriculado" in resp.json()["detail"]
    lista = client.get(f"{API}/sesiones/{sesion['id']}/asistencias", headers=auth_docente).json()
    assert lista["sesion"]["resumen"]["presentes"] == 0  # no se guardó nada


@pytest.mark.parametrize(
    "registros",
    [
        "duplicado",
        [{"estudiante_id": str(uuid.uuid4()), "estado": "JUSTIFICADO"}],
        [{"estudiante_id": str(uuid.uuid4()), "estado": "OTRO"}],
        [],
    ],
)
def test_masivo_validaciones(client, auth_docente, seccion, estudiantes, registros):
    sesion = _abrir(client, auth_docente, seccion.id)
    if registros == "duplicado":
        registros = [_marca(estudiantes[0], "PRESENTE"), _marca(estudiantes[0], "AUSENTE")]
    resp = client.post(
        f"{API}/sesiones/{sesion['id']}/asistencias/masivo", json={"registros": registros}, headers=auth_docente
    )
    assert resp.status_code == 422


def test_estudiante_matriculado_despues_de_abrir(client, db, auth_docente, seccion, estudiantes, institucion):
    sesion = _abrir(client, auth_docente, seccion.id)
    tardio = crear_usuario(db, "tardio@prueba.com", RolUsuario.ESTUDIANTE, institucion.id)
    _matricular(db, seccion, tardio)
    lista = client.get(f"{API}/sesiones/{sesion['id']}/asistencias", headers=auth_docente).json()
    item = next(a for a in lista["asistencias"] if a["estudiante"]["email"] == "tardio@prueba.com")
    assert item["estado"] is None and item["registro_id"] is None
    resp = client.post(
        f"{API}/sesiones/{sesion['id']}/asistencias/manual", json=_marca(tardio, "PRESENTE"), headers=auth_docente
    )
    assert resp.status_code == 200


# --- Cierre -----------------------------------------------------------------

def test_cierre_fija_los_estados_para_el_docente(client, auth_docente, auth_admin, seccion, estudiantes):
    sesion = _abrir(client, auth_docente, seccion.id)
    url_manual = f"{API}/sesiones/{sesion['id']}/asistencias/manual"
    client.post(url_manual, json=_marca(estudiantes[0], "PRESENTE"), headers=auth_docente)

    cerrada = client.patch(f"{API}/sesiones/{sesion['id']}/cerrar", headers=auth_docente)
    assert cerrada.status_code == 200
    assert cerrada.json()["estado"] == "FINALIZADA" and cerrada.json()["hora_cierre"] is not None
    assert client.patch(f"{API}/sesiones/{sesion['id']}/cerrar", headers=auth_docente).status_code == 409

    # El docente ya no puede modificar
    resp = client.post(url_manual, json=_marca(estudiantes[0], "AUSENTE"), headers=auth_docente)
    assert resp.status_code == 409 and "cerrada" in resp.json()["detail"]

    # El administrador puede regularizar, y queda registrado como tal
    resp = client.post(url_manual, json=_marca(estudiantes[1], "PRESENTE", observaciones="Certificado"), headers=auth_admin)
    assert resp.status_code == 200
    item = next(a for a in resp.json()["asistencias"] if a["estudiante"]["id"] == str(estudiantes[1].id))
    assert item["metodo"] == "REGULARIZACION_ADMIN"

    # Tras cerrar se puede abrir una nueva sesión
    _abrir(client, auth_docente, seccion.id)
    historial = client.get(f"{API}/secciones/{seccion.id}/sesiones", headers=auth_docente).json()
    assert [s["estado"] for s in historial] == ["ABIERTA", "FINALIZADA"]
    solo_abiertas = client.get(f"{API}/secciones/{seccion.id}/sesiones", params={"estado": "ABIERTA"}, headers=auth_docente)
    assert len(solo_abiertas.json()) == 1


def test_docente_no_modifica_justificados(client, db, auth_docente, seccion, estudiantes):
    sesion = _abrir(client, auth_docente, seccion.id)
    registro = db.scalar(select(RegistroAsistencia).where(
        RegistroAsistencia.sesion_id == uuid.UUID(sesion["id"]), RegistroAsistencia.estudiante_id == estudiantes[0].id
    ))
    registro.estado = EstadoAsistencia.JUSTIFICADO
    db.flush()
    resp = client.post(
        f"{API}/sesiones/{sesion['id']}/asistencias/manual", json=_marca(estudiantes[0], "AUSENTE"), headers=auth_docente
    )
    assert resp.status_code == 409


def test_seccion_con_sesiones_no_se_elimina(client, db, auth_docente, auth_admin, seccion):
    _abrir(client, auth_docente, seccion.id)
    db.execute(delete(SeccionDocente).where(SeccionDocente.seccion_id == seccion.id))
    db.flush()
    resp = client.delete(f"{API}/secciones/{seccion.id}", headers=auth_admin)
    assert resp.status_code == 409 and "sesiones" in resp.json()["detail"]


# --- Aislamiento ------------------------------------------------------------

def test_otra_institucion_no_accede_a_la_sesion(client, db, auth_docente, seccion, estudiantes):
    sesion = _abrir(client, auth_docente, seccion.id)
    inst_b = Institucion(nombre="B", slug="inst-b")
    db.add(inst_b)
    db.flush()
    crear_usuario(db, "admin.b@prueba.com", RolUsuario.ADMIN_INSTITUCION, inst_b.id)
    auth_b = bearer(token(client, "admin.b@prueba.com"))
    for metodo, ruta in (
        ("get", f"/sesiones/{sesion['id']}"),
        ("get", f"/sesiones/{sesion['id']}/asistencias"),
        ("patch", f"/sesiones/{sesion['id']}/cerrar"),
    ):
        assert getattr(client, metodo)(f"{API}{ruta}", headers=auth_b).status_code == 404
    resp = client.post(
        f"{API}/sesiones/{sesion['id']}/asistencias/manual", json=_marca(estudiantes[0], "PRESENTE"), headers=auth_b
    )
    assert resp.status_code == 404


def test_no_se_marca_estudiante_de_otra_seccion(client, db, auth_docente, seccion, estudiantes, institucion):
    otra = _seccion(db, institucion.id, sufijo="Y")
    de_otra = crear_usuario(db, "otra.seccion@prueba.com", RolUsuario.ESTUDIANTE, institucion.id)
    _matricular(db, otra, de_otra)
    sesion = _abrir(client, auth_docente, seccion.id)
    resp = client.post(
        f"{API}/sesiones/{sesion['id']}/asistencias/manual", json=_marca(de_otra, "PRESENTE"), headers=auth_docente
    )
    assert resp.status_code == 409


def test_bd_rechaza_registro_con_estudiante_de_otra_institucion(db, seccion, docente):
    inst_b = Institucion(nombre="B", slug="inst-b2")
    db.add(inst_b)
    db.flush()
    ajeno = crear_usuario(db, "ajeno@prueba.com", RolUsuario.ESTUDIANTE, inst_b.id)
    sesion = SesionClase(institucion_id=seccion.institucion_id, seccion_id=seccion.id, abierta_por_id=docente.id, fecha=date.today())
    db.add(sesion)
    db.flush()
    db.add(RegistroAsistencia(
        institucion_id=seccion.institucion_id, sesion_id=sesion.id, estudiante_id=ajeno.id, estado=EstadoAsistencia.PRESENTE
    ))
    with pytest.raises(IntegrityError):
        db.flush()


# --- Concurrencia -----------------------------------------------------------

def test_marcados_concurrentes_no_duplican_registros(engine):
    """
    Varios hilos, cada uno con su propia conexión y commit, marcan a los mismos
    estudiantes a la vez: debe quedar exactamente un registro por estudiante.
    Usa datos confirmados (commit) que se eliminan al final.
    """
    sufijo = uuid.uuid4().hex[:8]
    with Session(engine) as db:
        inst = Institucion(nombre=f"Concurrencia {sufijo}", slug=f"concurrencia-{sufijo}")
        db.add(inst)
        db.flush()
        docente = crear_usuario(db, f"doc.{sufijo}@prueba.com", RolUsuario.DOCENTE, inst.id)
        alumnos = [crear_usuario(db, f"al{i}.{sufijo}@prueba.com", RolUsuario.ESTUDIANTE, inst.id) for i in range(5)]
        seccion = _seccion(db, inst.id, sufijo="C")
        db.add(SeccionDocente(institucion_id=inst.id, seccion_id=seccion.id, docente_id=docente.id))
        for a in alumnos:
            db.add(Matricula(institucion_id=inst.id, seccion_id=seccion.id, estudiante_id=a.id))
        sesion = SesionClase(institucion_id=inst.id, seccion_id=seccion.id, abierta_por_id=docente.id, fecha=date.today())
        db.add(sesion)
        db.commit()
        ids = {"inst": inst.id, "docente": docente.id, "sesion": sesion.id, "alumnos": [a.id for a in alumnos]}

    errores: list[Exception] = []
    barrera = threading.Barrier(4)

    def marcar(estado: EstadoAsistencia):
        try:
            with Session(engine) as db:
                usuario = db.get(Usuario, ids["docente"])
                barrera.wait()
                asistencia_service.marcar(
                    db, usuario, ids["sesion"],
                    [MarcaAsistencia(estudiante_id=a, estado=estado) for a in ids["alumnos"]],
                )
                db.commit()
        except Exception as e:  # pragma: no cover - se reporta en la aserción
            errores.append(e)

    hilos = [
        threading.Thread(target=marcar, args=(estado,))
        for estado in (EstadoAsistencia.PRESENTE, EstadoAsistencia.TARDANZA, EstadoAsistencia.AUSENTE, EstadoAsistencia.PRESENTE)
    ]
    try:
        for h in hilos:
            h.start()
        for h in hilos:
            h.join(timeout=30)
        assert errores == []
        with Session(engine) as db:
            por_alumno = dict(db.execute(
                select(RegistroAsistencia.estudiante_id, func.count(RegistroAsistencia.id))
                .where(RegistroAsistencia.sesion_id == ids["sesion"])
                .group_by(RegistroAsistencia.estudiante_id)
            ).all())
            assert por_alumno == {a: 1 for a in ids["alumnos"]}
    finally:
        with Session(engine) as db:
            inst_id = ids["inst"]
            for modelo in (RegistroAsistencia, SesionClase, Matricula, SeccionDocente, Seccion, Curso, PeriodoAcademico, Carrera, Usuario):
                db.execute(delete(modelo).where(modelo.institucion_id == inst_id))
            db.execute(delete(Institucion).where(Institucion.id == inst_id))
            db.commit()
