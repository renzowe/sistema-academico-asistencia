"""Pruebas de la Fase 5: gestión de instituciones (exclusiva del SUPERADMIN)."""
import uuid

import pytest
from sqlalchemy import select

from app.core.security import verify_password
from app.main import app
from app.models import Institucion, RefreshToken, Usuario
from app.models.enums import RolUsuario
from tests.helpers import AUTH, bearer, cliente, crear_usuario, login, token, token_del_correo

URL = "/api/v1/instituciones"


@pytest.fixture
def auth_super(client, superadmin) -> dict[str, str]:
    return bearer(token(client, "super@prueba.com"))


def _payload(**cambios):
    datos = {
        "nombre": "Universidad Nacional",
        "slug": "uni-nacional",
        "dominio": "uninacional.edu.pe",
        "logo_url": "https://uninacional.edu.pe/logo.png",
    }
    datos.update(cambios)
    return datos


# --- Control de acceso ------------------------------------------------------

@pytest.mark.parametrize("email", ["admin@prueba.com", "docente@prueba.com", "estudiante@prueba.com"])
def test_roles_no_superadmin_rechazados(client, admin, docente, estudiante, institucion, email):
    headers = bearer(token(client, email))
    ruta = f"{URL}/{institucion.id}"
    assert client.get(URL, headers=headers).status_code == 403
    assert client.get(f"{URL}/estadisticas", headers=headers).status_code == 403
    assert client.post(URL, json=_payload(), headers=headers).status_code == 403
    assert client.get(ruta, headers=headers).status_code == 403
    assert client.put(ruta, json=_payload(), headers=headers).status_code == 403
    assert client.patch(f"{ruta}/status", json={"esta_activa": False}, headers=headers).status_code == 403


def test_sin_autenticacion(client):
    assert client.get(URL).status_code == 401


# --- Crear ------------------------------------------------------------------

def test_crear_institucion_con_configuracion_por_defecto(client, auth_super):
    resp = client.post(URL, json=_payload(), headers=auth_super)
    assert resp.status_code == 201
    datos = resp.json()
    assert datos["slug"] == "uni-nacional"
    assert datos["esta_activa"] is True
    assert datos["total_usuarios"] == 0
    assert datos["configuracion"] == {
        "tolerancia_tardanza_minutos": 10,
        "umbral_inasistencia": 30,
        "modo_geo_por_defecto": "DESACTIVADO",
        "radio_geo_por_defecto_metros": 50,
        "plazo_justificacion_dias": 7,
        "docente_resuelve_justificaciones": True,
        "tardanzas_por_falta": 0,
    }


def test_crear_institucion_con_admin_inicial(client, db, auth_super, correo):
    payload = _payload(
        configuracion={"tolerancia_tardanza_minutos": 15, "umbral_inasistencia": 25},
        admin_inicial={
            "email": " Admin@UniNacional.edu.pe ",
            "nombres": "Rosa",
            "apellidos": "Quispe",
        },
    )
    resp = client.post(URL, json=payload, headers=auth_super)
    assert resp.status_code == 201
    assert resp.json()["total_usuarios"] == 1
    assert resp.json()["configuracion"]["tolerancia_tardanza_minutos"] == 15

    admin = db.scalar(select(Usuario).where(Usuario.email == "admin@uninacional.edu.pe"))
    assert admin.rol == RolUsuario.ADMIN_INSTITUCION
    assert str(admin.institucion_id) == resp.json()["id"]
    # Nadie definió su contraseña: queda pendiente hasta que use la invitación
    assert admin.hashed_password is None and admin.activado_at is None
    assert login(client, "admin@uninacional.edu.pe", "Cualquiera-1").status_code == 403

    [invitacion] = correo.para("admin@uninacional.edu.pe")
    assert "Universidad Nacional" in invitacion.texto
    activar = client.post(f"{AUTH}/activar", json={"token": token_del_correo(invitacion), "password": "Clave-Admin-1"})
    assert activar.status_code == 200
    db.refresh(admin)
    assert verify_password("Clave-Admin-1", admin.hashed_password)
    assert login(client, "admin@uninacional.edu.pe", "Clave-Admin-1").status_code == 200


def test_slug_duplicado_rechazado(client, auth_super, institucion):
    resp = client.post(URL, json=_payload(slug=institucion.slug), headers=auth_super)
    assert resp.status_code == 409
    assert "slug" in resp.json()["detail"]


def test_email_de_admin_duplicado_no_crea_la_institucion(client, db, auth_super, docente):
    payload = _payload(
        admin_inicial={
            "email": "docente@prueba.com",  # ya existe en otra institución
            "nombres": "X",
            "apellidos": "Y",
        }
    )
    resp = client.post(URL, json=payload, headers=auth_super)
    assert resp.status_code == 409
    assert db.scalar(select(Institucion).where(Institucion.slug == "uni-nacional")) is None


@pytest.mark.parametrize(
    "cambios",
    [
        {"slug": "Con Espacios"},
        {"slug": "guion-final-"},
        {"nombre": ""},
        {"logo_url": "ftp://logo.png"},
        {"configuracion": {"umbral_inasistencia": 0}},
        {"configuracion": {"modo_geo_por_defecto": "SIEMPRE"}},
        {"configuracion": {"clave_desconocida": 1}},
        {"admin_inicial": {"email": "no-es-correo", "nombres": "A", "apellidos": "B"}},
        {"admin_inicial": {"email": "a@b.com", "nombres": "", "apellidos": "B"}},
    ],
)
def test_validaciones_de_creacion(client, auth_super, cambios):
    assert client.post(URL, json=_payload(**cambios), headers=auth_super).status_code == 422


# --- Listar / obtener -------------------------------------------------------

def test_listar_paginado_con_busqueda_y_filtro(client, db, auth_super):
    for i in range(12):
        db.add(Institucion(nombre=f"Colegio {i:02d}", slug=f"colegio-{i:02d}", esta_activa=i % 3 != 0))
    db.add(Institucion(nombre="Instituto Andino", slug="instituto-andino"))
    db.flush()

    pagina = client.get(URL, params={"page": 2, "page_size": 5}, headers=auth_super).json()
    assert pagina["total"] == 13 and pagina["pages"] == 3
    assert pagina["page"] == 2 and len(pagina["items"]) == 5

    busqueda = client.get(URL, params={"q": "andino"}, headers=auth_super).json()
    assert [i["slug"] for i in busqueda["items"]] == ["instituto-andino"]

    suspendidas = client.get(URL, params={"esta_activa": False}, headers=auth_super).json()
    assert suspendidas["total"] == 4
    assert all(not i["esta_activa"] for i in suspendidas["items"])


def test_listar_incluye_total_de_usuarios(client, auth_super, institucion, docente, admin):
    items = client.get(URL, headers=auth_super).json()["items"]
    assert next(i for i in items if i["id"] == str(institucion.id))["total_usuarios"] == 2


def test_obtener_institucion(client, auth_super, institucion):
    resp = client.get(f"{URL}/{institucion.id}", headers=auth_super)
    assert resp.status_code == 200 and resp.json()["slug"] == institucion.slug
    assert client.get(f"{URL}/{uuid.uuid4()}", headers=auth_super).status_code == 404


# --- Editar -----------------------------------------------------------------

def test_editar_institucion_y_configuracion(client, auth_super, institucion):
    payload = _payload(
        nombre="Instituto Renombrado",
        slug="instituto-renombrado",
        logo_url="",
        configuracion={
            "tolerancia_tardanza_minutos": 5,
            "umbral_inasistencia": 20,
            "modo_geo_por_defecto": "OBLIGATORIO",
            "radio_geo_por_defecto_metros": 80,
        },
    )
    resp = client.put(f"{URL}/{institucion.id}", json=payload, headers=auth_super)
    assert resp.status_code == 200
    datos = resp.json()
    assert datos["nombre"] == "Instituto Renombrado"
    assert datos["logo_url"] is None
    assert datos["configuracion"]["modo_geo_por_defecto"] == "OBLIGATORIO"
    assert datos["configuracion"]["umbral_inasistencia"] == 20


def test_editar_conservando_su_propio_slug(client, auth_super, institucion):
    resp = client.put(f"{URL}/{institucion.id}", json=_payload(slug=institucion.slug), headers=auth_super)
    assert resp.status_code == 200


def test_editar_con_slug_de_otra_institucion(client, db, auth_super, institucion):
    db.add(Institucion(nombre="Otra", slug="otra-institucion"))
    db.flush()
    resp = client.put(
        f"{URL}/{institucion.id}", json=_payload(slug="otra-institucion"), headers=auth_super
    )
    assert resp.status_code == 409


def test_editar_inexistente(client, auth_super):
    assert client.put(f"{URL}/{uuid.uuid4()}", json=_payload(), headers=auth_super).status_code == 404


# --- Activar / suspender ----------------------------------------------------

def test_suspender_bloquea_login_refresh_y_peticiones(client, db, superadmin, institucion, docente):
    # El docente tiene una sesión abierta en otro cliente
    with cliente(app, db) as cliente_docente:
        access_docente = login(cliente_docente).json()["access_token"]

        auth_super = bearer(token(client, "super@prueba.com"))
        resp = client.patch(
            f"{URL}/{institucion.id}/status", json={"esta_activa": False}, headers=auth_super
        )
        assert resp.status_code == 200 and resp.json()["esta_activa"] is False

        # Sesiones del docente revocadas en BD
        activos = db.scalars(
            select(RefreshToken).where(
                RefreshToken.usuario_id == docente.id, RefreshToken.is_revoked.is_(False)
            )
        ).all()
        assert activos == []

        # Refresh -> 403 con el motivo
        refresh = cliente_docente.post(f"{AUTH}/refresh")
        assert refresh.status_code == 403
        assert refresh.json()["detail"] == "Institución inactiva o suspendida"

        # Access token aún vigente -> 403
        me = cliente_docente.get(f"{AUTH}/me", headers=bearer(access_docente))
        assert me.status_code == 403

    # Nuevo login -> 403
    resp = login(client)
    assert resp.status_code == 403
    assert resp.json()["detail"] == "Institución inactiva o suspendida"


def test_reactivar_permite_login(client, db, auth_super, institucion, docente):
    institucion.esta_activa = False
    db.flush()
    resp = client.patch(f"{URL}/{institucion.id}/status", json={"esta_activa": True}, headers=auth_super)
    assert resp.status_code == 200 and resp.json()["esta_activa"] is True
    assert login(client).status_code == 200


def test_suspender_no_afecta_a_otras_instituciones(client, db, auth_super, institucion, docente):
    otra = Institucion(nombre="Otra", slug="otra")
    db.add(otra)
    db.flush()
    crear_usuario(db, "otro@prueba.com", RolUsuario.DOCENTE, otra.id)
    client.patch(f"{URL}/{institucion.id}/status", json={"esta_activa": False}, headers=auth_super)
    assert login(client, "otro@prueba.com").status_code == 200


# --- Estadísticas -----------------------------------------------------------

def test_estadisticas(client, db, auth_super, institucion, docente, admin):
    db.add(Institucion(nombre="Suspendida", slug="suspendida", esta_activa=False))
    db.flush()
    resp = client.get(f"{URL}/estadisticas", headers=auth_super)
    assert resp.status_code == 200
    assert resp.json() == {
        "total": 2, "activas": 1, "suspendidas": 1, "total_usuarios": 2,
        "administradores": 1, "docentes": 1, "estudiantes": 0,
        "activas_sin_administrador": 0, "sesiones_ultimos_7_dias": 0, "instituciones_con_actividad": 0,
    }
