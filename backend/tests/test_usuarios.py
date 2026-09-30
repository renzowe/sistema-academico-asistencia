"""Pruebas de la Fase 6: usuarios institucionales gestionados por el ADMIN_INSTITUCION."""
import uuid

import pytest
from sqlalchemy import select

from app.models import Institucion, RefreshToken
from app.models.enums import RolUsuario
from tests.helpers import AUTH, PASSWORD, bearer, crear_usuario, login, token, token_del_correo

URL = "/api/v1/usuarios"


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
def docente_b(db, institucion_b):
    return crear_usuario(db, "docente.b@prueba.com", RolUsuario.DOCENTE, institucion_b.id)


def _nuevo(**cambios):
    datos = {
        "email": "nuevo.docente@prueba.com",
        "nombres": "Luis",
        "apellidos": "Ramos",
        "tipo_documento": "DNI",
        "numero_documento": "44556677",
        "rol": "DOCENTE",
    }
    datos.update(cambios)
    return datos


def _datos_personales(usuario_json, **cambios):
    datos = {k: usuario_json[k] for k in ("email", "nombres", "apellidos", "tipo_documento", "numero_documento")}
    datos.update(cambios)
    return datos


# --- Control de acceso ------------------------------------------------------

@pytest.mark.parametrize("email", ["super@prueba.com", "docente@prueba.com", "estudiante@prueba.com"])
def test_solo_admin_institucion(client, superadmin, docente, estudiante, email):
    headers = bearer(token(client, email))
    assert client.get(URL, headers=headers).status_code == 403
    assert client.post(URL, json=_nuevo(), headers=headers).status_code == 403
    assert client.get(f"{URL}/{docente.id}", headers=headers).status_code == 403


def test_sin_autenticacion(client):
    assert client.get(URL).status_code == 401


# --- Aislamiento multi-tenant ----------------------------------------------

def test_admin_a_no_ve_usuarios_de_institucion_b(client, auth_admin, docente, docente_b):
    items = client.get(URL, headers=auth_admin).json()["items"]
    emails = {u["email"] for u in items}
    assert "docente@prueba.com" in emails
    assert "docente.b@prueba.com" not in emails


def test_admin_a_no_accede_a_usuario_de_b_por_id(client, auth_admin, docente_b):
    ruta = f"{URL}/{docente_b.id}"
    assert client.get(ruta, headers=auth_admin).status_code == 404
    datos = _datos_personales(
        {"email": "x@y.com", "nombres": "X", "apellidos": "Y", "tipo_documento": None, "numero_documento": None}
    )
    assert client.put(ruta, json=datos, headers=auth_admin).status_code == 404
    assert client.patch(f"{ruta}/status", json={"esta_activo": False}, headers=auth_admin).status_code == 404
    assert client.post(f"{ruta}/invitacion", headers=auth_admin).status_code == 404
    assert client.post(f"{ruta}/recuperacion", headers=auth_admin).status_code == 404


def test_usuario_creado_queda_en_la_institucion_del_admin(client, db, auth_admin, institucion, institucion_b):
    # Aunque el cliente intente indicar otra institución, se ignora
    resp = client.post(URL, json=_nuevo(institucion_id=str(institucion_b.id)), headers=auth_admin)
    assert resp.status_code == 201
    assert resp.json()["institucion_id"] == str(institucion.id)


def test_admin_no_gestiona_otros_administradores(client, db, auth_admin, admin, institucion):
    otro_admin = crear_usuario(db, "admin2@prueba.com", RolUsuario.ADMIN_INSTITUCION, institucion.id)
    items = client.get(URL, headers=auth_admin).json()["items"]
    assert all(u["rol"] in ("DOCENTE", "ESTUDIANTE") for u in items)
    assert client.get(f"{URL}/{otro_admin.id}", headers=auth_admin).status_code == 404
    assert client.get(f"{URL}/{admin.id}", headers=auth_admin).status_code == 404  # ni a sí mismo


# --- Roles ------------------------------------------------------------------

@pytest.mark.parametrize("rol", ["SUPERADMIN", "ADMIN_INSTITUCION", "OTRO"])
def test_no_permite_crear_roles_no_gestionables(client, auth_admin, rol):
    assert client.post(URL, json=_nuevo(rol=rol), headers=auth_admin).status_code == 422


def test_put_no_cambia_el_rol(client, auth_admin, docente):
    datos = _datos_personales(
        {"email": docente.email, "nombres": "N", "apellidos": "A", "tipo_documento": None, "numero_documento": None},
        rol="SUPERADMIN",
    )
    resp = client.put(f"{URL}/{docente.id}", json=datos, headers=auth_admin)
    assert resp.status_code == 200
    assert resp.json()["rol"] == "DOCENTE"


# --- Email único global -----------------------------------------------------

def test_email_existente_en_otra_institucion_rechazado(client, auth_admin, docente_b):
    resp = client.post(URL, json=_nuevo(email="Docente.B@Prueba.com"), headers=auth_admin)
    assert resp.status_code == 409
    assert "ya está registrado" in resp.json()["detail"]


def test_editar_email_a_uno_existente_rechazado(client, auth_admin, docente, estudiante):
    datos = _datos_personales(
        {"email": estudiante.email, "nombres": "N", "apellidos": "A", "tipo_documento": None, "numero_documento": None}
    )
    assert client.put(f"{URL}/{docente.id}", json=datos, headers=auth_admin).status_code == 409


@pytest.mark.parametrize(
    "cambios",
    [{"email": "no-es-correo"}, {"nombres": "  "}, {"apellidos": ""}],
)
def test_validaciones_de_creacion(client, auth_admin, cambios):
    assert client.post(URL, json=_nuevo(**cambios), headers=auth_admin).status_code == 422


# --- Listado ----------------------------------------------------------------

def test_listar_filtra_por_rol_busqueda_y_estado(client, db, auth_admin, institucion):
    for i in range(3):
        crear_usuario(db, f"doc{i}@prueba.com", RolUsuario.DOCENTE, institucion.id)
    for i in range(4):
        crear_usuario(db, f"est{i}@prueba.com", RolUsuario.ESTUDIANTE, institucion.id)
    especial = crear_usuario(db, "maria@prueba.com", RolUsuario.ESTUDIANTE, institucion.id)
    especial.nombres, especial.apellidos, especial.numero_documento = "María", "Huamán", "70809010"
    especial.esta_activo = False
    db.flush()

    docentes = client.get(URL, params={"rol": "DOCENTE"}, headers=auth_admin).json()
    assert docentes["total"] == 3

    estudiantes = client.get(URL, params={"rol": "ESTUDIANTE", "page_size": 2}, headers=auth_admin).json()
    assert estudiantes["total"] == 5 and estudiantes["pages"] == 3 and len(estudiantes["items"]) == 2

    for q in ("maría huam", "70809010", "MARIA@"):
        encontrados = client.get(URL, params={"q": q}, headers=auth_admin).json()["items"]
        assert [u["email"] for u in encontrados] == ["maria@prueba.com"], q

    inactivos = client.get(URL, params={"esta_activo": False}, headers=auth_admin).json()
    assert [u["email"] for u in inactivos["items"]] == ["maria@prueba.com"]


def test_listar_rol_no_gestionable_rechazado(client, auth_admin):
    assert client.get(URL, params={"rol": "SUPERADMIN"}, headers=auth_admin).status_code == 422


# --- Ciclo de vida ----------------------------------------------------------

def test_ciclo_de_vida_completo(client, db, auth_admin, correo):
    # 1. Crear: sin contraseña, queda pendiente y recibe la invitación
    resp = client.post(URL, json=_nuevo(email="  Luis.Ramos@Prueba.com ", password="IgnoradaPorElServidor1"), headers=auth_admin)
    assert resp.status_code == 201
    creado = resp.json()
    assert creado["email"] == "luis.ramos@prueba.com"
    assert creado["rol"] == "DOCENTE" and creado["esta_activo"] is True
    assert creado["estado_cuenta"] == "PENDIENTE_ACTIVACION" and creado["invitacion_expira_en"] is not None
    assert "password" not in creado and "hashed_password" not in creado
    # Una contraseña enviada por el administrador se ignora: nadie la define por el usuario
    assert login(client, "luis.ramos@prueba.com", "IgnoradaPorElServidor1").status_code == 403

    # 2. Activa su cuenta con el enlace y ya puede autenticarse
    [invitacion] = correo.para("luis.ramos@prueba.com")
    activar = client.post(f"{AUTH}/activar", json={"token": token_del_correo(invitacion), "password": "Clave-Docente-1"})
    assert activar.status_code == 200
    assert login(client, "luis.ramos@prueba.com", "Clave-Docente-1").status_code == 200

    # 3. Editar datos personales
    datos = _datos_personales(creado, nombres="Luis Alberto", numero_documento="")
    editado = client.put(f"{URL}/{creado['id']}", json=datos, headers=auth_admin).json()
    assert editado["nombres"] == "Luis Alberto" and editado["numero_documento"] is None

    # 4. Desactivar: se cierran sus sesiones y ya no puede iniciar sesión
    resp = client.patch(f"{URL}/{creado['id']}/status", json={"esta_activo": False}, headers=auth_admin)
    assert resp.status_code == 200 and resp.json()["esta_activo"] is False
    activos = db.scalars(
        select(RefreshToken).where(
            RefreshToken.usuario_id == uuid.UUID(creado["id"]), RefreshToken.is_revoked.is_(False)
        )
    ).all()
    assert activos == []
    bloqueado = login(client, "luis.ramos@prueba.com", "Clave-Docente-1")
    assert bloqueado.status_code == 403
    assert bloqueado.json()["detail"] == "Cuenta de usuario inactiva"

    # 5. Reactivar
    client.patch(f"{URL}/{creado['id']}/status", json={"esta_activo": True}, headers=auth_admin)
    assert login(client, "luis.ramos@prueba.com", "Clave-Docente-1").status_code == 200


def test_enviar_enlace_de_restablecimiento(client, db, auth_admin, docente, correo):
    """El administrador ya no escribe la contraseña: envía un enlace y la define el usuario."""
    login(client)  # el docente tiene una sesión abierta
    resp = client.post(f"{URL}/{docente.id}/recuperacion", headers=auth_admin)
    assert resp.status_code == 202 and "docente@prueba.com" in resp.json()["detail"]
    [mensaje] = correo.para("docente@prueba.com")

    nueva = client.post(f"{AUTH}/restablecer-password", json={"token": token_del_correo(mensaje), "password": "Nueva-Clave-9"})
    assert nueva.status_code == 200
    # Sesiones previas cerradas, la clave anterior ya no sirve y la nueva sí
    assert client.post(f"{AUTH}/refresh").status_code == 401
    assert login(client, password=PASSWORD).status_code == 401
    assert login(client, password="Nueva-Clave-9").status_code == 200


def test_el_restablecimiento_manual_ya_no_existe(client, auth_admin, docente):
    resp = client.patch(f"{URL}/{docente.id}/password", json={"password": "Otra-Clave-1"}, headers=auth_admin)
    assert resp.status_code in (404, 405)


def test_obtener_usuario_inexistente(client, auth_admin):
    assert client.get(f"{URL}/{uuid.uuid4()}", headers=auth_admin).status_code == 404


def test_admin_con_institucion_suspendida_no_gestiona(client, db, auth_admin, institucion):
    institucion.esta_activa = False
    db.flush()
    resp = client.get(URL, headers=auth_admin)
    assert resp.status_code == 403
    assert resp.json()["detail"] == "Institución inactiva o suspendida"


def test_usuario_json_no_expone_password(client, auth_admin, docente):
    datos = client.get(f"{URL}/{docente.id}", headers=auth_admin).json()
    assert set(datos) == {
        "id", "institucion_id", "email", "nombres", "apellidos", "tipo_documento",
        "numero_documento", "rol", "esta_activo", "estado_cuenta", "activado_at",
        "invitacion_expira_en", "created_at", "updated_at",
    }
