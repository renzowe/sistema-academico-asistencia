"""Pruebas de la Fase 8: asignaciones docentes, matrículas, horarios y "mis cursos"."""
import uuid
from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Carrera, Curso, Institucion, Matricula, PeriodoAcademico, Seccion
from app.models.enums import RolUsuario
from tests.helpers import bearer, crear_usuario, token

API = "/api/v1"


# --- Fixtures ---------------------------------------------------------------

def _estructura(db, institucion_id, *, periodo_actual=True, capacidad=30, sufijo=""):
    carrera = Carrera(institucion_id=institucion_id, codigo=f"SIS{sufijo}", nombre="Sistemas")
    periodo = PeriodoAcademico(
        institucion_id=institucion_id, nombre=f"2026-I{sufijo}", es_actual=periodo_actual,
        fecha_inicio=date(2026, 3, 1), fecha_fin=date(2026, 7, 31),
    )
    db.add_all([carrera, periodo])
    db.flush()
    curso = Curso(institucion_id=institucion_id, carrera_id=carrera.id, codigo=f"CS101{sufijo}", nombre="Programación I")
    db.add(curso)
    db.flush()
    seccion = Seccion(
        institucion_id=institucion_id, curso_id=curso.id, periodo_id=periodo.id,
        codigo="SEC-01", capacidad_maxima=capacidad,
    )
    db.add(seccion)
    db.flush()
    return seccion


@pytest.fixture
def seccion(db, institucion):
    return _estructura(db, institucion.id)


@pytest.fixture
def auth_admin(client, admin) -> dict[str, str]:
    return bearer(token(client, "admin@prueba.com"))


@pytest.fixture
def auth_docente(client, docente) -> dict[str, str]:
    return bearer(token(client, "docente@prueba.com"))


@pytest.fixture
def auth_estudiante(client, estudiante) -> dict[str, str]:
    return bearer(token(client, "estudiante@prueba.com"))


@pytest.fixture
def institucion_b(db):
    inst = Institucion(nombre="Institución B", slug="institucion-b")
    db.add(inst)
    db.flush()
    return inst


def _asignar(client, headers, seccion_id, docente_id, titular=False, esperado=201):
    resp = client.post(
        f"{API}/secciones/{seccion_id}/docentes",
        json={"docente_id": str(docente_id), "es_titular": titular},
        headers=headers,
    )
    assert resp.status_code == esperado, resp.text
    return resp.json()


def _matricular(client, headers, seccion_id, estudiante_id, esperado=201):
    resp = client.post(
        f"{API}/secciones/{seccion_id}/matriculas", json={"estudiante_id": str(estudiante_id)}, headers=headers
    )
    assert resp.status_code == esperado, resp.text
    return resp.json()


def _horario(client, headers, seccion_id, esperado=201, **datos):
    base = {"dia_semana": 1, "hora_inicio": "08:00", "hora_fin": "10:00", "aula": "A-101"}
    resp = client.post(f"{API}/secciones/{seccion_id}/horarios", json={**base, **datos}, headers=headers)
    assert resp.status_code == esperado, resp.text
    return resp.json()


# --- Asignación de docentes -------------------------------------------------

def test_asignar_docente_titular_y_auxiliar(client, db, auth_admin, seccion, docente, institucion):
    auxiliar = crear_usuario(db, "aux@prueba.com", RolUsuario.DOCENTE, institucion.id)
    titular = _asignar(client, auth_admin, seccion.id, docente.id, titular=True)
    assert titular["es_titular"] is True and titular["docente"]["email"] == "docente@prueba.com"
    _asignar(client, auth_admin, seccion.id, auxiliar.id)

    asignados = client.get(f"{API}/secciones/{seccion.id}/docentes", headers=auth_admin).json()
    assert [(a["docente"]["email"], a["es_titular"]) for a in asignados] == [
        ("docente@prueba.com", True), ("aux@prueba.com", False),
    ]


def test_un_solo_titular_y_sin_duplicados(client, db, auth_admin, seccion, docente, institucion):
    otro = crear_usuario(db, "otro@prueba.com", RolUsuario.DOCENTE, institucion.id)
    _asignar(client, auth_admin, seccion.id, docente.id, titular=True)
    _asignar(client, auth_admin, seccion.id, docente.id, esperado=409)          # ya asignado
    _asignar(client, auth_admin, seccion.id, otro.id, titular=True, esperado=409)  # segundo titular


def test_solo_se_asignan_docentes_activos_de_la_institucion(
    client, db, auth_admin, seccion, estudiante, docente, institucion_b
):
    _asignar(client, auth_admin, seccion.id, estudiante.id, esperado=404)  # rol incorrecto
    docente_b = crear_usuario(db, "doc.b@prueba.com", RolUsuario.DOCENTE, institucion_b.id)
    _asignar(client, auth_admin, seccion.id, docente_b.id, esperado=404)   # otra institución
    docente.esta_activo = False
    db.flush()
    _asignar(client, auth_admin, seccion.id, docente.id, esperado=409)     # inactivo


def test_quitar_docente(client, auth_admin, seccion, docente):
    _asignar(client, auth_admin, seccion.id, docente.id)
    ruta = f"{API}/secciones/{seccion.id}/docentes/{docente.id}"
    assert client.delete(ruta, headers=auth_admin).status_code == 204
    assert client.delete(ruta, headers=auth_admin).status_code == 404
    assert client.get(f"{API}/secciones/{seccion.id}/docentes", headers=auth_admin).json() == []


# --- Matrículas -------------------------------------------------------------

def test_matricular_y_listar(client, auth_admin, seccion, estudiante):
    matricula = _matricular(client, auth_admin, seccion.id, estudiante.id)
    assert matricula["estado"] == "MATRICULADO"
    assert matricula["estudiante"]["email"] == "estudiante@prueba.com"
    lista = client.get(f"{API}/secciones/{seccion.id}/estudiantes", headers=auth_admin).json()
    assert [m["estudiante"]["email"] for m in lista] == ["estudiante@prueba.com"]


def test_no_se_matricula_dos_veces(client, auth_admin, seccion, estudiante):
    _matricular(client, auth_admin, seccion.id, estudiante.id)
    resp = client.post(
        f"{API}/secciones/{seccion.id}/matriculas", json={"estudiante_id": str(estudiante.id)}, headers=auth_admin
    )
    assert resp.status_code == 409
    assert "ya está matriculado" in resp.json()["detail"]


def test_bd_impide_matricula_duplicada(db, seccion, estudiante, institucion):
    for _ in range(2):
        db.add(Matricula(institucion_id=institucion.id, seccion_id=seccion.id, estudiante_id=estudiante.id))
    with pytest.raises(IntegrityError):
        db.flush()


def test_solo_se_matriculan_estudiantes_activos_de_la_institucion(
    client, db, auth_admin, seccion, docente, estudiante, institucion_b
):
    _matricular(client, auth_admin, seccion.id, docente.id, esperado=404)
    estudiante_b = crear_usuario(db, "est.b@prueba.com", RolUsuario.ESTUDIANTE, institucion_b.id)
    _matricular(client, auth_admin, seccion.id, estudiante_b.id, esperado=404)
    estudiante.esta_activo = False
    db.flush()
    _matricular(client, auth_admin, seccion.id, estudiante.id, esperado=409)


def test_bd_impide_matricular_estudiante_de_otra_institucion(db, seccion, institucion, institucion_b):
    ajeno = crear_usuario(db, "ajeno@prueba.com", RolUsuario.ESTUDIANTE, institucion_b.id)
    db.add(Matricula(institucion_id=institucion.id, seccion_id=seccion.id, estudiante_id=ajeno.id))
    with pytest.raises(IntegrityError):
        db.flush()


def test_capacidad_maxima(client, db, auth_admin, institucion):
    seccion = _estructura(db, institucion.id, capacidad=2)
    for i in range(2):
        est = crear_usuario(db, f"e{i}@prueba.com", RolUsuario.ESTUDIANTE, institucion.id)
        _matricular(client, auth_admin, seccion.id, est.id)
    extra = crear_usuario(db, "extra@prueba.com", RolUsuario.ESTUDIANTE, institucion.id)
    resp = client.post(
        f"{API}/secciones/{seccion.id}/matriculas", json={"estudiante_id": str(extra.id)}, headers=auth_admin
    )
    assert resp.status_code == 409 and "capacidad máxima" in resp.json()["detail"]


def test_retirar_y_volver_a_matricular(client, auth_admin, seccion, estudiante):
    matricula = _matricular(client, auth_admin, seccion.id, estudiante.id)
    retirada = client.delete(f"{API}/matriculas/{matricula['id']}", headers=auth_admin)
    assert retirada.status_code == 200 and retirada.json()["estado"] == "RETIRADO"
    assert client.delete(f"{API}/matriculas/{matricula['id']}", headers=auth_admin).status_code == 409

    assert client.get(f"{API}/secciones/{seccion.id}/estudiantes", headers=auth_admin).json() == []
    todas = client.get(
        f"{API}/secciones/{seccion.id}/estudiantes", params={"incluir_retirados": True}, headers=auth_admin
    ).json()
    assert [m["estado"] for m in todas] == ["RETIRADO"]

    # Rematricular reactiva la misma matrícula
    nueva = _matricular(client, auth_admin, seccion.id, estudiante.id)
    assert nueva["id"] == matricula["id"] and nueva["estado"] == "MATRICULADO"


# --- Horarios ---------------------------------------------------------------

def test_horario_guarda_aula_y_coordenadas(client, auth_admin, seccion):
    creado = _horario(
        client, auth_admin, seccion.id,
        dia_semana=3, hora_inicio="14:00", hora_fin="15:30", aula="Lab 2",
        latitud=-12.0561, longitud=-77.0844, radio_metros=40,
    )
    assert creado["aula"] == "Lab 2"
    assert creado["latitud"] == pytest.approx(-12.0561) and creado["longitud"] == pytest.approx(-77.0844)
    assert creado["radio_metros"] == 40
    lista = client.get(f"{API}/secciones/{seccion.id}/horarios", headers=auth_admin).json()
    assert [(h["dia_semana"], h["hora_inicio"]) for h in lista] == [(3, "14:00:00")]


@pytest.mark.parametrize(
    "datos",
    [
        {"hora_inicio": "10:00", "hora_fin": "09:00"},
        {"dia_semana": 8},
        {"latitud": -12.05},                               # falta longitud
        {"latitud": 95, "longitud": 0},
        {"radio_metros": 30},                              # radio sin coordenadas
    ],
)
def test_horario_validaciones(client, auth_admin, seccion, datos):
    _horario(client, auth_admin, seccion.id, esperado=422, **datos)


def test_horarios_no_se_cruzan_en_la_misma_seccion(client, auth_admin, seccion):
    _horario(client, auth_admin, seccion.id, dia_semana=1, hora_inicio="08:00", hora_fin="10:00")
    resp = client.post(
        f"{API}/secciones/{seccion.id}/horarios",
        json={"dia_semana": 1, "hora_inicio": "09:00", "hora_fin": "11:00"},
        headers=auth_admin,
    )
    assert resp.status_code == 409 and "se cruza" in resp.json()["detail"]
    # Contiguo (termina 10:00, empieza 10:00) u otro día: válido
    _horario(client, auth_admin, seccion.id, dia_semana=1, hora_inicio="10:00", hora_fin="11:00")
    _horario(client, auth_admin, seccion.id, dia_semana=2, hora_inicio="09:00", hora_fin="11:00")


def test_editar_y_eliminar_horario(client, auth_admin, seccion):
    h = _horario(client, auth_admin, seccion.id)
    resp = client.put(
        f"{API}/horarios/{h['id']}",
        json={"dia_semana": 1, "hora_inicio": "08:30", "hora_fin": "10:30", "aula": "B-202"},
        headers=auth_admin,
    )
    assert resp.status_code == 200 and resp.json()["aula"] == "B-202"  # no choca consigo mismo
    assert client.delete(f"{API}/horarios/{h['id']}", headers=auth_admin).status_code == 204


# --- Sección con vínculos ---------------------------------------------------

def test_seccion_con_vinculos_no_se_elimina_ni_cambia_de_curso(client, db, auth_admin, seccion, estudiante, institucion):
    _matricular(client, auth_admin, seccion.id, estudiante.id)
    assert client.delete(f"{API}/secciones/{seccion.id}", headers=auth_admin).status_code == 409

    otro_curso = Curso(institucion_id=institucion.id, carrera_id=seccion.curso.carrera_id, codigo="MA101", nombre="Cálculo")
    db.add(otro_curso)
    db.flush()
    base = {"curso_id": str(seccion.curso_id), "periodo_id": str(seccion.periodo_id), "codigo": "SEC-01"}
    cambio = client.put(
        f"{API}/secciones/{seccion.id}", json={**base, "curso_id": str(otro_curso.id), "capacidad_maxima": 30},
        headers=auth_admin,
    )
    assert cambio.status_code == 409
    # Con 1 matriculado, bajar la capacidad a 1 sí está permitido
    cupo = client.put(f"{API}/secciones/{seccion.id}", json={**base, "capacidad_maxima": 1}, headers=auth_admin)
    assert cupo.status_code == 200


def test_capacidad_no_baja_de_los_matriculados(client, db, auth_admin, seccion, institucion):
    for i in range(3):
        est = crear_usuario(db, f"c{i}@prueba.com", RolUsuario.ESTUDIANTE, institucion.id)
        _matricular(client, auth_admin, seccion.id, est.id)
    base = {"curso_id": str(seccion.curso_id), "periodo_id": str(seccion.periodo_id), "codigo": "SEC-01"}
    resp = client.put(f"{API}/secciones/{seccion.id}", json={**base, "capacidad_maxima": 2}, headers=auth_admin)
    assert resp.status_code == 409


# --- Permisos del docente ---------------------------------------------------

def test_docente_ve_solo_secciones_asignadas(client, db, auth_admin, auth_docente, seccion, docente, estudiante, institucion):
    no_asignada = _estructura(db, institucion.id, periodo_actual=False, sufijo="B")
    _asignar(client, auth_admin, seccion.id, docente.id, titular=True)
    _matricular(client, auth_admin, seccion.id, estudiante.id)
    _horario(client, auth_admin, seccion.id)

    assert client.get(f"{API}/secciones/{seccion.id}/estudiantes", headers=auth_docente).status_code == 200
    assert client.get(f"{API}/secciones/{seccion.id}/horarios", headers=auth_docente).status_code == 200
    # Sección donde no enseña: 404 (no se revela)
    assert client.get(f"{API}/secciones/{no_asignada.id}/estudiantes", headers=auth_docente).status_code == 404
    assert client.get(f"{API}/secciones/{no_asignada.id}/horarios", headers=auth_docente).status_code == 404
    # El docente no gestiona vínculos
    assert client.post(
        f"{API}/secciones/{seccion.id}/matriculas", json={"estudiante_id": str(estudiante.id)}, headers=auth_docente
    ).status_code == 403
    assert client.get(f"{API}/secciones/{seccion.id}/docentes", headers=auth_docente).status_code == 403


def test_mis_cursos_docente(client, db, auth_admin, auth_docente, seccion, docente, estudiante, institucion):
    otra = _estructura(db, institucion.id, periodo_actual=False, sufijo="X")  # no asignada
    _asignar(client, auth_admin, seccion.id, docente.id, titular=True)
    _matricular(client, auth_admin, seccion.id, estudiante.id)
    _horario(client, auth_admin, seccion.id, dia_semana=2)

    datos = client.get(f"{API}/docentes/mis-cursos", headers=auth_docente).json()
    assert datos["periodo"]["nombre"] == "2026-I"
    assert len(datos["secciones"]) == 1
    item = datos["secciones"][0]
    assert item["seccion"]["id"] == str(seccion.id)
    assert item["curso"]["codigo"] == "CS101" and item["es_titular"] is True
    assert item["total_matriculados"] == 1
    assert [h["dia_semana"] for h in item["horarios"]] == [2]
    assert str(otra.id) not in {s["seccion"]["id"] for s in datos["secciones"]}


def test_mis_cursos_estudiante(client, db, auth_admin, auth_estudiante, seccion, docente, estudiante, institucion):
    no_matriculada = _estructura(db, institucion.id, periodo_actual=False, sufijo="Y")
    _asignar(client, auth_admin, seccion.id, docente.id, titular=True)
    _asignar(client, auth_admin, no_matriculada.id, docente.id)
    _matricular(client, auth_admin, seccion.id, estudiante.id)
    _horario(client, auth_admin, seccion.id, dia_semana=4, latitud=-12.05, longitud=-77.08, radio_metros=50)

    datos = client.get(f"{API}/estudiantes/mis-cursos", headers=auth_estudiante).json()
    assert [s["seccion"]["id"] for s in datos["secciones"]] == [str(seccion.id)]
    item = datos["secciones"][0]
    assert item["docentes"] == [{"nombres": "Nombre", "apellidos": "Apellido", "es_titular": True}]
    assert item["horarios"][0]["dia_semana"] == 4
    assert "email" not in str(item["docentes"])  # no expone datos de contacto


def test_mis_cursos_excluye_matriculas_retiradas(client, auth_admin, auth_estudiante, seccion, estudiante):
    matricula = _matricular(client, auth_admin, seccion.id, estudiante.id)
    client.delete(f"{API}/matriculas/{matricula['id']}", headers=auth_admin)
    assert client.get(f"{API}/estudiantes/mis-cursos", headers=auth_estudiante).json()["secciones"] == []


def test_mis_cursos_por_periodo_y_sin_periodo_vigente(client, db, auth_docente, docente, institucion):
    # Sin periodo vigente: respuesta vacía
    assert client.get(f"{API}/docentes/mis-cursos", headers=auth_docente).json() == {"periodo": None, "secciones": []}
    pasado = _estructura(db, institucion.id, periodo_actual=False, sufijo="P")
    datos = client.get(
        f"{API}/docentes/mis-cursos", params={"periodo_id": str(pasado.periodo_id)}, headers=auth_docente
    ).json()
    assert datos["periodo"]["id"] == str(pasado.periodo_id) and datos["secciones"] == []


def test_mis_cursos_roles(client, auth_admin, auth_docente, auth_estudiante):
    assert client.get(f"{API}/docentes/mis-cursos", headers=auth_estudiante).status_code == 403
    assert client.get(f"{API}/estudiantes/mis-cursos", headers=auth_docente).status_code == 403
    assert client.get(f"{API}/docentes/mis-cursos", headers=auth_admin).status_code == 403


# --- Aislamiento multi-tenant ----------------------------------------------

def test_admin_b_no_accede_a_vinculos_de_a(client, db, auth_admin, seccion, docente, estudiante, institucion_b):
    matricula = _matricular(client, auth_admin, seccion.id, estudiante.id)
    horario = _horario(client, auth_admin, seccion.id)
    crear_usuario(db, "admin.b@prueba.com", RolUsuario.ADMIN_INSTITUCION, institucion_b.id)
    auth_b = bearer(token(client, "admin.b@prueba.com"))

    assert client.get(f"{API}/secciones/{seccion.id}/estudiantes", headers=auth_b).status_code == 404
    assert client.get(f"{API}/secciones/{seccion.id}/docentes", headers=auth_b).status_code == 404
    assert client.post(
        f"{API}/secciones/{seccion.id}/docentes", json={"docente_id": str(docente.id)}, headers=auth_b
    ).status_code == 404
    assert client.delete(f"{API}/matriculas/{matricula['id']}", headers=auth_b).status_code == 404
    assert client.delete(f"{API}/horarios/{horario['id']}", headers=auth_b).status_code == 404


def test_mis_cursos_periodo_de_otra_institucion(client, db, auth_docente, institucion_b):
    ajena = _estructura(db, institucion_b.id, sufijo="Z")
    resp = client.get(f"{API}/docentes/mis-cursos", params={"periodo_id": str(ajena.periodo_id)}, headers=auth_docente)
    assert resp.status_code == 404


def test_ids_inexistentes(client, auth_admin):
    assert client.get(f"{API}/secciones/{uuid.uuid4()}/estudiantes", headers=auth_admin).status_code == 404
    assert client.delete(f"{API}/matriculas/{uuid.uuid4()}", headers=auth_admin).status_code == 404
