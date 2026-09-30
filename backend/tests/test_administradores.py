"""Gestión de ADMIN_INSTITUCION por el SUPERADMIN (/instituciones/{id}/administradores)."""
import uuid

import pytest

from app.main import app
from app.models import Institucion
from app.models.enums import RolUsuario
from tests.helpers import AUTH, PASSWORD, bearer, cliente, crear_usuario, login, token, token_del_correo


def _url(institucion_id, *partes) -> str:
    return "/".join([f"/api/v1/instituciones/{institucion_id}/administradores", *map(str, partes)])


@pytest.fixture
def auth_super(client, superadmin) -> dict[str, str]:
    return bearer(token(client, "super@prueba.com"))


@pytest.fixture
def institucion_b(db):
    inst = Institucion(nombre="Institución B", slug="institucion-b")
    db.add(inst)
    db.flush()
    return inst


def _nuevo(**cambios):
    datos = {
        "email": "nuevo.admin@prueba.com",
        "nombres": "Rosa",
        "apellidos": "Quispe",
    }
    datos.update(cambios)
    return datos


# --- Control de acceso ------------------------------------------------------

@pytest.mark.parametrize("email", ["admin@prueba.com", "docente@prueba.com", "estudiante@prueba.com"])
def test_solo_superadmin(client, admin, docente, estudiante, institucion, email):
    headers = bearer(token(client, email))
    assert client.get(_url(institucion.id), headers=headers).status_code == 403
    assert client.post(_url(institucion.id), json=_nuevo(), headers=headers).status_code == 403
    ruta = _url(institucion.id, admin.id)
    assert client.patch(f"{ruta}/status", json={"esta_activo": False}, headers=headers).status_code == 403
    assert client.post(f"{ruta}/invitacion", headers=headers).status_code == 403
    assert client.post(f"{ruta}/recuperacion", headers=headers).status_code == 403


def test_institucion_inexistente(client, auth_super):
    assert client.get(_url(uuid.uuid4()), headers=auth_super).status_code == 404
    assert client.post(_url(uuid.uuid4()), json=_nuevo(), headers=auth_super).status_code == 404


# --- Listar y crear ---------------------------------------------------------

def test_lista_solo_administradores_de_esa_institucion(
    client, db, auth_super, institucion, institucion_b, admin, docente, estudiante
):
    crear_usuario(db, "admin.b@prueba.com", RolUsuario.ADMIN_INSTITUCION, institucion_b.id)
    resp = client.get(_url(institucion.id), headers=auth_super)
    assert resp.status_code == 200
    assert [u["email"] for u in resp.json()["items"]] == ["admin@prueba.com"]


def test_crear_administrador_en_institucion_existente(client, auth_super, institucion, correo):
    resp = client.post(_url(institucion.id), json=_nuevo(email=" Rosa@Prueba.com "), headers=auth_super)
    assert resp.status_code == 201
    creado = resp.json()
    assert creado["rol"] == "ADMIN_INSTITUCION"
    assert creado["institucion_id"] == str(institucion.id)
    assert creado["email"] == "rosa@prueba.com"
    assert creado["estado_cuenta"] == "PENDIENTE_ACTIVACION"

    # Activa su cuenta con la invitación; luego inicia sesión y gestiona su institución
    [invitacion] = correo.para("rosa@prueba.com")
    assert "Instituto Prueba" in invitacion.texto
    client.post(f"{AUTH}/activar", json={"token": token_del_correo(invitacion), "password": "Clave-Admin-1"})
    resp_login = login(client, "rosa@prueba.com", "Clave-Admin-1")
    assert resp_login.status_code == 200
    headers = bearer(resp_login.json()["access_token"])
    assert client.get("/api/v1/usuarios", headers=headers).status_code == 200


def test_el_rol_no_se_puede_elegir(client, auth_super, institucion):
    resp = client.post(_url(institucion.id), json=_nuevo(rol="SUPERADMIN"), headers=auth_super)
    assert resp.status_code == 201
    assert resp.json()["rol"] == "ADMIN_INSTITUCION"


def test_email_unico_global(client, auth_super, institucion, docente):
    resp = client.post(_url(institucion.id), json=_nuevo(email="DOCENTE@prueba.com"), headers=auth_super)
    assert resp.status_code == 409


@pytest.mark.parametrize("cambios", [{"email": "no-es-correo"}, {"nombres": ""}])
def test_validaciones(client, auth_super, institucion, cambios):
    assert client.post(_url(institucion.id), json=_nuevo(**cambios), headers=auth_super).status_code == 422


# --- Aislamiento: solo administradores de la institución de la URL ---------

def test_no_gestiona_docentes_ni_estudiantes(client, auth_super, institucion, docente, estudiante):
    for usuario in (docente, estudiante):
        ruta = _url(institucion.id, usuario.id)
        assert client.patch(f"{ruta}/status", json={"esta_activo": False}, headers=auth_super).status_code == 404
        assert client.post(f"{ruta}/invitacion", headers=auth_super).status_code == 404
        assert client.post(f"{ruta}/recuperacion", headers=auth_super).status_code == 404


def test_no_gestiona_admin_de_otra_institucion_por_url_cruzada(
    client, db, auth_super, institucion, institucion_b
):
    admin_b = crear_usuario(db, "admin.b@prueba.com", RolUsuario.ADMIN_INSTITUCION, institucion_b.id)
    ruta = _url(institucion.id, admin_b.id)  # institución A en la URL, admin de B
    assert client.patch(f"{ruta}/status", json={"esta_activo": False}, headers=auth_super).status_code == 404


def test_superadmin_no_aparece_ni_se_gestiona(client, auth_super, institucion, superadmin):
    ruta = _url(institucion.id, superadmin.id)
    assert client.patch(f"{ruta}/status", json={"esta_activo": False}, headers=auth_super).status_code == 404


# --- Estado y contraseña ----------------------------------------------------

def test_desactivar_y_reactivar_administrador(client, auth_super, institucion, admin):
    ruta = _url(institucion.id, admin.id, "status")
    resp = client.patch(ruta, json={"esta_activo": False}, headers=auth_super)
    assert resp.status_code == 200 and resp.json()["esta_activo"] is False

    bloqueado = login(client, "admin@prueba.com")
    assert bloqueado.status_code == 403
    assert bloqueado.json()["detail"] == "Cuenta de usuario inactiva"

    client.patch(ruta, json={"esta_activo": True}, headers=auth_super)
    assert login(client, "admin@prueba.com").status_code == 200


def test_enlace_de_restablecimiento_para_administrador(client, db, superadmin, institucion, admin, correo):
    # El admin tiene una sesión abierta en otro cliente
    with cliente(app, db) as cliente_admin:
        login(cliente_admin, "admin@prueba.com")

        auth_super = bearer(token(client, "super@prueba.com"))
        resp = client.post(_url(institucion.id, admin.id, "recuperacion"), headers=auth_super)
        assert resp.status_code == 202
        [mensaje] = correo.para("admin@prueba.com")
        nueva = client.post(f"{AUTH}/restablecer-password", json={"token": token_del_correo(mensaje), "password": "Nueva-Clave-9"})
        assert nueva.status_code == 200
        assert cliente_admin.post(f"{AUTH}/refresh").status_code == 401  # sesión cerrada

    assert login(client, "admin@prueba.com", PASSWORD).status_code == 401
    assert login(client, "admin@prueba.com", "Nueva-Clave-9").status_code == 200


# --- Las reglas del ADMIN_INSTITUCION no cambian ----------------------------

def test_admin_institucion_sigue_sin_gestionar_administradores(client, db, institucion, admin):
    otro = crear_usuario(db, "admin2@prueba.com", RolUsuario.ADMIN_INSTITUCION, institucion.id)
    headers = bearer(token(client, "admin@prueba.com"))
    assert client.get(f"/api/v1/usuarios/{otro.id}", headers=headers).status_code == 404
    nuevo_admin = {**_nuevo(), "rol": "ADMIN_INSTITUCION"}
    assert client.post("/api/v1/usuarios", json=nuevo_admin, headers=headers).status_code == 422
