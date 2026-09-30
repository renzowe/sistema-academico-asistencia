"""Pruebas de la Fase 7: carreras, periodos académicos, cursos y secciones."""
import uuid
from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Carrera, Curso, Institucion, PeriodoAcademico
from app.models.enums import RolUsuario
from tests.helpers import bearer, crear_usuario, token

API = "/api/v1"


# --- Fixtures ---------------------------------------------------------------

@pytest.fixture
def auth_admin(client, admin) -> dict[str, str]:
    return bearer(token(client, "admin@prueba.com"))


@pytest.fixture
def institucion_b(db):
    inst = Institucion(nombre="Institución B", slug="institucion-b")
    db.add(inst)
    db.flush()
    return inst


@pytest.fixture
def auth_admin_b(client, db, institucion_b) -> dict[str, str]:
    crear_usuario(db, "admin.b@prueba.com", RolUsuario.ADMIN_INSTITUCION, institucion_b.id)
    return bearer(token(client, "admin.b@prueba.com"))


def _post(client, headers, recurso, datos, esperado=201):
    resp = client.post(f"{API}/{recurso}", json=datos, headers=headers)
    assert resp.status_code == esperado, resp.text
    return resp.json()


def _carrera(client, headers, codigo="ING-SIS", nombre="Ingeniería de Sistemas"):
    return _post(client, headers, "carreras", {"codigo": codigo, "nombre": nombre})


def _periodo(client, headers, nombre="2026-I", inicio="2026-03-01", fin="2026-07-31"):
    return _post(client, headers, "periodos", {"nombre": nombre, "fecha_inicio": inicio, "fecha_fin": fin})


def _curso(client, headers, carrera_id, codigo="CS101", nombre="Programación I", creditos=4):
    return _post(
        client, headers, "cursos",
        {"carrera_id": carrera_id, "codigo": codigo, "nombre": nombre, "creditos": creditos},
    )


def _seccion(client, headers, curso_id, periodo_id, codigo="SEC-01", capacidad=40):
    return _post(
        client, headers, "secciones",
        {"curso_id": curso_id, "periodo_id": periodo_id, "codigo": codigo, "capacidad_maxima": capacidad},
    )


@pytest.fixture
def jerarquia(client, auth_admin):
    """Carrera -> Curso -> Sección vinculada a un Periodo en la institución A."""
    carrera = _carrera(client, auth_admin)
    periodo = _periodo(client, auth_admin)
    curso = _curso(client, auth_admin, carrera["id"])
    seccion = _seccion(client, auth_admin, curso["id"], periodo["id"])
    return {"carrera": carrera, "periodo": periodo, "curso": curso, "seccion": seccion}


# --- Control de acceso ------------------------------------------------------

@pytest.mark.parametrize("email", ["super@prueba.com", "estudiante@prueba.com"])
def test_superadmin_y_estudiante_sin_acceso(client, superadmin, estudiante, email):
    headers = bearer(token(client, email))
    for recurso in ("carreras", "periodos", "cursos", "secciones"):
        assert client.get(f"{API}/{recurso}", headers=headers).status_code == 403, recurso


def test_docente_solo_lectura_de_carreras_cursos_y_periodos(client, docente, jerarquia):
    headers = bearer(token(client, "docente@prueba.com"))
    for recurso in ("carreras", "periodos", "cursos"):
        assert client.get(f"{API}/{recurso}", headers=headers).status_code == 200, recurso
    assert client.post(f"{API}/carreras", json={"codigo": "X", "nombre": "X"}, headers=headers).status_code == 403
    assert client.delete(f"{API}/cursos/{jerarquia['curso']['id']}", headers=headers).status_code == 403
    assert client.patch(f"{API}/periodos/{jerarquia['periodo']['id']}/actual", headers=headers).status_code == 403
    # Las secciones del docente se exponen en la Fase 8
    assert client.get(f"{API}/secciones", headers=headers).status_code == 403


def test_sin_autenticacion(client):
    assert client.get(f"{API}/carreras").status_code == 401


# --- Jerarquía completa -----------------------------------------------------

def test_jerarquia_completa(client, auth_admin, jerarquia):
    seccion = jerarquia["seccion"]
    assert seccion["curso"]["codigo"] == "CS101"
    assert seccion["curso"]["carrera_id"] == jerarquia["carrera"]["id"]
    assert seccion["periodo"]["nombre"] == "2026-I"

    carrera = client.get(f"{API}/carreras/{jerarquia['carrera']['id']}", headers=auth_admin).json()
    curso = client.get(f"{API}/cursos/{jerarquia['curso']['id']}", headers=auth_admin).json()
    periodo = client.get(f"{API}/periodos/{jerarquia['periodo']['id']}", headers=auth_admin).json()
    assert carrera["total_cursos"] == 1
    assert curso["total_secciones"] == 1 and curso["carrera"]["codigo"] == "ING-SIS"
    assert periodo["total_secciones"] == 1


# --- Carreras ---------------------------------------------------------------

def test_carrera_codigo_normalizado_y_unico_por_institucion(client, auth_admin, auth_admin_b):
    creada = _carrera(client, auth_admin, codigo=" ing-sis ")
    assert creada["codigo"] == "ING-SIS"
    assert creada["esta_activa"] is True

    dup = client.post(f"{API}/carreras", json={"codigo": "Ing-Sis", "nombre": "Otra"}, headers=auth_admin)
    assert dup.status_code == 409

    # El mismo código en otra institución es válido
    _carrera(client, auth_admin_b, codigo="ING-SIS")


@pytest.mark.parametrize("datos", [{"codigo": "", "nombre": "X"}, {"codigo": "CON ESPACIO", "nombre": "X"}, {"codigo": "A", "nombre": "  "}])
def test_carrera_validaciones(client, auth_admin, datos):
    assert client.post(f"{API}/carreras", json=datos, headers=auth_admin).status_code == 422


def test_carrera_editar_y_desactivar(client, auth_admin):
    carrera = _carrera(client, auth_admin)
    resp = client.put(
        f"{API}/carreras/{carrera['id']}",
        json={"codigo": "ING-SIS", "nombre": "Ing. de Sistemas", "descripcion": "  ", "esta_activa": False},
        headers=auth_admin,
    )
    assert resp.status_code == 200
    assert resp.json()["nombre"] == "Ing. de Sistemas"
    assert resp.json()["descripcion"] is None
    assert resp.json()["esta_activa"] is False

    inactivas = client.get(f"{API}/carreras", params={"esta_activa": False}, headers=auth_admin).json()
    assert [c["id"] for c in inactivas["items"]] == [carrera["id"]]


def test_carrera_con_cursos_no_se_elimina(client, auth_admin, jerarquia):
    resp = client.delete(f"{API}/carreras/{jerarquia['carrera']['id']}", headers=auth_admin)
    assert resp.status_code == 409
    assert "tiene cursos" in resp.json()["detail"]


def test_carrera_sin_cursos_se_elimina(client, auth_admin):
    carrera = _carrera(client, auth_admin)
    assert client.delete(f"{API}/carreras/{carrera['id']}", headers=auth_admin).status_code == 204
    assert client.get(f"{API}/carreras/{carrera['id']}", headers=auth_admin).status_code == 404


def test_listar_carreras_busqueda_y_paginacion(client, auth_admin):
    for i in range(5):
        _carrera(client, auth_admin, codigo=f"C{i}", nombre=f"Carrera {i}")
    _carrera(client, auth_admin, codigo="MED", nombre="Medicina Humana")
    pagina = client.get(f"{API}/carreras", params={"page_size": 4, "page": 2}, headers=auth_admin).json()
    assert pagina["total"] == 6 and pagina["pages"] == 2 and len(pagina["items"]) == 2
    busqueda = client.get(f"{API}/carreras", params={"q": "medicina"}, headers=auth_admin).json()
    assert [c["codigo"] for c in busqueda["items"]] == ["MED"]


# --- Periodos ---------------------------------------------------------------

def test_periodo_fechas_invalidas(client, auth_admin):
    resp = client.post(
        f"{API}/periodos",
        json={"nombre": "2026-I", "fecha_inicio": "2026-07-31", "fecha_fin": "2026-03-01"},
        headers=auth_admin,
    )
    assert resp.status_code == 422


def test_periodo_nombre_unico_sin_distinguir_mayusculas(client, auth_admin):
    _periodo(client, auth_admin, nombre="2026-I")
    assert client.post(
        f"{API}/periodos",
        json={"nombre": "2026-i", "fecha_inicio": "2026-08-01", "fecha_fin": "2026-12-15"},
        headers=auth_admin,
    ).status_code == 409


def test_marcar_periodo_vigente_es_unico(client, auth_admin, auth_admin_b):
    p1 = _periodo(client, auth_admin, nombre="2026-I")
    p2 = _periodo(client, auth_admin, nombre="2026-II", inicio="2026-08-01", fin="2026-12-15")
    pb = _periodo(client, auth_admin_b, nombre="2026-I")
    assert p1["es_actual"] is False

    assert client.patch(f"{API}/periodos/{p1['id']}/actual", headers=auth_admin).json()["es_actual"] is True
    assert client.patch(f"{API}/periodos/{pb['id']}/actual", headers=auth_admin_b).status_code == 200
    assert client.patch(f"{API}/periodos/{p2['id']}/actual", headers=auth_admin).json()["es_actual"] is True

    vigentes = [p["nombre"] for p in client.get(f"{API}/periodos", headers=auth_admin).json()["items"] if p["es_actual"]]
    assert vigentes == ["2026-II"]
    # El periodo vigente de la otra institución no se ve afectado
    assert client.get(f"{API}/periodos/{pb['id']}", headers=auth_admin_b).json()["es_actual"] is True


def test_bd_impide_dos_periodos_vigentes(db, institucion):
    for nombre in ("A", "B"):
        db.add(PeriodoAcademico(
            institucion_id=institucion.id, nombre=nombre, es_actual=True,
            fecha_inicio=date(2026, 1, 1), fecha_fin=date(2026, 6, 30),
        ))
    with pytest.raises(IntegrityError):
        db.flush()


def test_periodo_con_secciones_no_se_elimina(client, auth_admin, jerarquia):
    assert client.delete(f"{API}/periodos/{jerarquia['periodo']['id']}", headers=auth_admin).status_code == 409


def test_listar_periodos_mas_reciente_primero(client, auth_admin):
    _periodo(client, auth_admin, nombre="2025-II", inicio="2025-08-01", fin="2025-12-15")
    _periodo(client, auth_admin, nombre="2026-I")
    nombres = [p["nombre"] for p in client.get(f"{API}/periodos", headers=auth_admin).json()["items"]]
    assert nombres == ["2026-I", "2025-II"]


# --- Cursos -----------------------------------------------------------------

def test_curso_filtrado_por_carrera(client, auth_admin):
    sistemas = _carrera(client, auth_admin, codigo="SIS")
    civil = _carrera(client, auth_admin, codigo="CIV", nombre="Ingeniería Civil")
    _curso(client, auth_admin, sistemas["id"], codigo="CS101")
    _curso(client, auth_admin, civil["id"], codigo="CV101", nombre="Estática")
    resp = client.get(f"{API}/cursos", params={"carrera_id": civil["id"]}, headers=auth_admin).json()
    assert [c["codigo"] for c in resp["items"]] == ["CV101"]


def test_curso_codigo_unico_y_creditos_validos(client, auth_admin):
    carrera = _carrera(client, auth_admin)
    _curso(client, auth_admin, carrera["id"], codigo="CS101")
    dup = {"carrera_id": carrera["id"], "codigo": "cs101", "nombre": "Otro", "creditos": 3}
    assert client.post(f"{API}/cursos", json=dup, headers=auth_admin).status_code == 409
    negativo = {**dup, "codigo": "CS102", "creditos": -1}
    assert client.post(f"{API}/cursos", json=negativo, headers=auth_admin).status_code == 422


def test_curso_cambiar_de_carrera(client, auth_admin):
    sistemas = _carrera(client, auth_admin, codigo="SIS")
    civil = _carrera(client, auth_admin, codigo="CIV", nombre="Civil")
    curso = _curso(client, auth_admin, sistemas["id"])
    resp = client.put(
        f"{API}/cursos/{curso['id']}",
        json={"carrera_id": civil["id"], "codigo": "CS101", "nombre": "Programación I", "creditos": 3},
        headers=auth_admin,
    )
    assert resp.status_code == 200
    assert resp.json()["carrera"]["codigo"] == "CIV" and resp.json()["creditos"] == 3


def test_curso_con_secciones_no_se_elimina(client, auth_admin, jerarquia):
    assert client.delete(f"{API}/cursos/{jerarquia['curso']['id']}", headers=auth_admin).status_code == 409


# --- Secciones --------------------------------------------------------------

def test_seccion_codigo_unico_por_curso_y_periodo(client, auth_admin, jerarquia):
    curso_id, periodo_id = jerarquia["curso"]["id"], jerarquia["periodo"]["id"]
    datos = {"curso_id": curso_id, "periodo_id": periodo_id, "codigo": "sec-01", "capacidad_maxima": 30}
    assert client.post(f"{API}/secciones", json=datos, headers=auth_admin).status_code == 409

    # Mismo código en otro periodo: válido
    otro = _periodo(client, auth_admin, nombre="2026-II", inicio="2026-08-01", fin="2026-12-15")
    _seccion(client, auth_admin, curso_id, otro["id"], codigo="SEC-01")


@pytest.mark.parametrize("capacidad", [0, -5, 1001])
def test_seccion_capacidad_valida(client, auth_admin, jerarquia, capacidad):
    datos = {
        "curso_id": jerarquia["curso"]["id"], "periodo_id": jerarquia["periodo"]["id"],
        "codigo": "SEC-02", "capacidad_maxima": capacidad,
    }
    assert client.post(f"{API}/secciones", json=datos, headers=auth_admin).status_code == 422


def test_listar_secciones_con_filtros(client, auth_admin, jerarquia):
    otro_periodo = _periodo(client, auth_admin, nombre="2026-II", inicio="2026-08-01", fin="2026-12-15")
    otro_curso = _curso(client, auth_admin, jerarquia["carrera"]["id"], codigo="MA101", nombre="Cálculo I")
    _seccion(client, auth_admin, otro_curso["id"], otro_periodo["id"], codigo="G-A")

    por_periodo = client.get(
        f"{API}/secciones", params={"periodo_id": otro_periodo["id"]}, headers=auth_admin
    ).json()
    assert [s["codigo"] for s in por_periodo["items"]] == ["G-A"]

    por_curso = client.get(
        f"{API}/secciones", params={"curso_id": jerarquia["curso"]["id"]}, headers=auth_admin
    ).json()
    assert [s["codigo"] for s in por_curso["items"]] == ["SEC-01"]

    busqueda = client.get(f"{API}/secciones", params={"q": "cálculo"}, headers=auth_admin).json()
    assert [s["curso"]["codigo"] for s in busqueda["items"]] == ["MA101"]


def test_editar_y_eliminar_seccion(client, auth_admin, jerarquia):
    seccion = jerarquia["seccion"]
    resp = client.put(
        f"{API}/secciones/{seccion['id']}",
        json={
            "curso_id": seccion["curso_id"], "periodo_id": seccion["periodo_id"],
            "codigo": "SEC-01", "capacidad_maxima": 25,
        },
        headers=auth_admin,
    )
    assert resp.status_code == 200 and resp.json()["capacidad_maxima"] == 25
    assert client.delete(f"{API}/secciones/{seccion['id']}", headers=auth_admin).status_code == 204


# --- Aislamiento multi-tenant ----------------------------------------------

def test_admin_b_no_ve_ni_modifica_la_estructura_de_a(client, auth_admin_b, jerarquia):
    for recurso, clave in (("carreras", "carrera"), ("periodos", "periodo"), ("cursos", "curso"), ("secciones", "seccion")):
        entidad_id = jerarquia[clave]["id"]
        assert client.get(f"{API}/{recurso}", headers=auth_admin_b).json()["total"] == 0, recurso
        assert client.get(f"{API}/{recurso}/{entidad_id}", headers=auth_admin_b).status_code == 404, recurso
        assert client.delete(f"{API}/{recurso}/{entidad_id}", headers=auth_admin_b).status_code == 404, recurso
    assert client.patch(f"{API}/periodos/{jerarquia['periodo']['id']}/actual", headers=auth_admin_b).status_code == 404


def test_no_se_crea_curso_con_carrera_de_otra_institucion(client, auth_admin_b, jerarquia):
    resp = client.post(
        f"{API}/cursos",
        json={"carrera_id": jerarquia["carrera"]["id"], "codigo": "X1", "nombre": "Intruso", "creditos": 1},
        headers=auth_admin_b,
    )
    assert resp.status_code == 404


def test_no_se_crea_seccion_con_curso_o_periodo_de_otra_institucion(client, auth_admin_b, jerarquia):
    carrera_b = _carrera(client, auth_admin_b)
    curso_b = _curso(client, auth_admin_b, carrera_b["id"])
    periodo_b = _periodo(client, auth_admin_b)

    curso_ajeno = {"curso_id": jerarquia["curso"]["id"], "periodo_id": periodo_b["id"], "codigo": "S1", "capacidad_maxima": 10}
    periodo_ajeno = {"curso_id": curso_b["id"], "periodo_id": jerarquia["periodo"]["id"], "codigo": "S1", "capacidad_maxima": 10}
    assert client.post(f"{API}/secciones", json=curso_ajeno, headers=auth_admin_b).status_code == 404
    assert client.post(f"{API}/secciones", json=periodo_ajeno, headers=auth_admin_b).status_code == 404


def test_bd_rechaza_curso_con_carrera_de_otra_institucion(db, institucion, institucion_b):
    """Defensa en profundidad: la FK compuesta lo impide aunque el servicio fallara."""
    carrera_a = Carrera(institucion_id=institucion.id, codigo="A1", nombre="Carrera A")
    db.add(carrera_a)
    db.flush()
    db.add(Curso(institucion_id=institucion_b.id, carrera_id=carrera_a.id, codigo="X", nombre="X"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_ids_inexistentes(client, auth_admin):
    for recurso in ("carreras", "periodos", "cursos", "secciones"):
        assert client.get(f"{API}/{recurso}/{uuid.uuid4()}", headers=auth_admin).status_code == 404
