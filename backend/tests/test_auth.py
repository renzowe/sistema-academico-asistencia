"""Pruebas de la Fase 3: login, refresh (cookie HttpOnly), logout, /me y RBAC."""
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy import select

from app.api.deps import get_current_tenant, require_roles
from app.core.config import settings
from app.core.security import hash_refresh_token
from app.models import RefreshToken, Usuario
from app.models.enums import RolUsuario
from tests.helpers import AUTH, bearer as _bearer, cliente as _cliente, login as _login


def _usar_cookie(client, valor: str) -> None:
    """Reemplaza la cookie del cliente por un refresh token concreto."""
    client.cookies.clear()
    client.cookies.set("refresh_token", valor)



# --- Login ------------------------------------------------------------------

def test_login_exitoso_retorna_access_token_y_cookie_httponly(client, db, docente):
    resp = _login(client)

    assert resp.status_code == 200
    cuerpo = resp.json()
    assert cuerpo["token_type"] == "bearer"
    assert cuerpo["expires_in"] == settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    assert "refresh_token" not in cuerpo  # el refresh token nunca va en el cuerpo

    set_cookie = resp.headers["set-cookie"]
    assert set_cookie.startswith("refresh_token=")
    assert "HttpOnly" in set_cookie
    assert "Path=/api/v1/auth" in set_cookie
    assert "SameSite=lax" in set_cookie

    # En BD se guarda solo el hash del token
    refresh = resp.cookies["refresh_token"]
    registro = db.scalar(select(RefreshToken).where(RefreshToken.usuario_id == docente.id))
    assert registro.token_hash == hash_refresh_token(refresh) != refresh
    assert registro.is_revoked is False


def test_access_token_contiene_claims_esperados(client, docente, institucion):
    token = _login(client).json()["access_token"]
    claims = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    assert claims["sub"] == str(docente.id)
    assert claims["role"] == "DOCENTE"
    assert claims["institucion_id"] == str(institucion.id)
    assert claims["exp"] > claims["iat"]


def test_login_normaliza_email_a_minusculas(client, docente):
    assert _login(client, email="  DOCENTE@Prueba.com ").status_code == 200


def test_login_credenciales_invalidas_mismo_mensaje(client, docente):
    clave_mala = _login(client, password="incorrecta")
    email_inexistente = _login(client, email="nadie@prueba.com")
    assert clave_mala.status_code == email_inexistente.status_code == 401
    assert clave_mala.json() == email_inexistente.json()
    assert "set-cookie" not in clave_mala.headers


def test_login_usuario_inactivo(client, db, docente):
    docente.esta_activo = False
    db.flush()
    resp = _login(client)
    assert resp.status_code == 403
    assert resp.json()["detail"] == "Cuenta de usuario inactiva"


def test_login_institucion_suspendida(client, db, docente, institucion):
    institucion.esta_activa = False
    db.flush()
    resp = _login(client)
    assert resp.status_code == 403
    assert resp.json()["detail"] == "Institución inactiva o suspendida"


def test_login_superadmin_sin_institucion(client, superadmin):
    resp = _login(client, email="super@prueba.com")
    assert resp.status_code == 200
    claims = jwt.get_unverified_claims(resp.json()["access_token"])
    assert claims["role"] == "SUPERADMIN" and claims["institucion_id"] is None


# --- /me --------------------------------------------------------------------

def test_me_retorna_perfil(client, docente, institucion):
    token = _login(client).json()["access_token"]
    resp = client.get(f"{AUTH}/me", headers=_bearer(token))
    assert resp.status_code == 200
    perfil = resp.json()
    assert perfil["email"] == "docente@prueba.com"
    assert perfil["rol"] == "DOCENTE"
    assert perfil["institucion"]["slug"] == institucion.slug
    assert "hashed_password" not in perfil


@pytest.mark.parametrize("headers", [{}, _bearer("no-es-un-jwt")])
def test_me_sin_token_o_token_invalido(client, headers):
    resp = client.get(f"{AUTH}/me", headers=headers)
    assert resp.status_code == 401
    assert resp.headers["www-authenticate"] == "Bearer"


def test_me_token_expirado(client, docente):
    expirado = jwt.encode(
        {
            "sub": str(docente.id), "role": "DOCENTE", "type": "access",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        },
        settings.SECRET_KEY, algorithm=settings.ALGORITHM,
    )
    assert client.get(f"{AUTH}/me", headers=_bearer(expirado)).status_code == 401


def test_me_token_con_firma_alterada(client, docente):
    falsificado = jwt.encode(
        {"sub": str(docente.id), "role": "SUPERADMIN", "type": "access",
         "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
        "otra-clave-secreta-distinta-de-la-real-000", algorithm=settings.ALGORITHM,
    )
    assert client.get(f"{AUTH}/me", headers=_bearer(falsificado)).status_code == 401


def test_me_usuario_desactivado_despues_del_login(client, db, docente):
    token = _login(client).json()["access_token"]
    docente.esta_activo = False
    db.flush()
    assert client.get(f"{AUTH}/me", headers=_bearer(token)).status_code == 403


# --- Refresh ----------------------------------------------------------------

def test_refresh_entrega_nuevo_access_token_y_rota_cookie(client, db, docente):
    login = _login(client)
    refresh_original = login.cookies["refresh_token"]

    resp = client.post(f"{AUTH}/refresh")  # el cliente envía la cookie automáticamente
    assert resp.status_code == 200
    nuevo_access = resp.json()["access_token"]
    refresh_nuevo = resp.cookies["refresh_token"]
    assert refresh_nuevo != refresh_original

    # El nuevo access token es funcional
    assert client.get(f"{AUTH}/me", headers=_bearer(nuevo_access)).status_code == 200

    # El token original quedó revocado y el nuevo activo
    tokens = {t.token_hash: t.is_revoked for t in db.scalars(select(RefreshToken))}
    assert tokens[hash_refresh_token(refresh_original)] is True
    assert tokens[hash_refresh_token(refresh_nuevo)] is False


def test_refresh_sin_cookie(client):
    assert client.post(f"{AUTH}/refresh").status_code == 401


def test_refresh_token_desconocido(client):
    _usar_cookie(client, "token-inventado")
    resp = client.post(f"{AUTH}/refresh")
    assert resp.status_code == 401
    assert "Max-Age=0" in resp.headers["set-cookie"]


def test_refresh_token_expirado(client, db, docente):
    refresh = _login(client).cookies["refresh_token"]
    registro = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(refresh))
    )
    registro.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db.flush()
    assert client.post(f"{AUTH}/refresh").status_code == 401


def _registro(db, token: str) -> RefreshToken:
    return db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(token))
    )


def test_rotacion_conserva_la_familia_y_cada_login_crea_una_nueva(client, db, docente):
    refresh_1 = _login(client).cookies["refresh_token"]
    refresh_1_rotado = client.post(f"{AUTH}/refresh").cookies["refresh_token"]
    refresh_2 = _login(client).cookies["refresh_token"]

    assert _registro(db, refresh_1).familia_id == _registro(db, refresh_1_rotado).familia_id
    assert _registro(db, refresh_2).familia_id != _registro(db, refresh_1).familia_id


def test_reuso_de_token_revocado_revoca_solo_su_familia(client, db, docente):
    # Sesión A (p. ej. un navegador) y sesión B (otro dispositivo)
    refresh_a = _login(client).cookies["refresh_token"]
    refresh_a_rotado = client.post(f"{AUTH}/refresh").cookies["refresh_token"]
    refresh_b = _login(client).cookies["refresh_token"]

    _usar_cookie(client, refresh_a)  # se reutiliza el token ya rotado de A
    assert client.post(f"{AUTH}/refresh").status_code == 401

    # Toda la familia A queda revocada, incluido el token vigente de A
    assert _registro(db, refresh_a_rotado).is_revoked is True
    _usar_cookie(client, refresh_a_rotado)
    assert client.post(f"{AUTH}/refresh").status_code == 401

    # La sesión B no se ve afectada
    assert _registro(db, refresh_b).is_revoked is False
    _usar_cookie(client, refresh_b)
    assert client.post(f"{AUTH}/refresh").status_code == 200


def test_refresh_rechazado_si_institucion_suspendida(client, db, docente, institucion):
    _login(client)
    institucion.esta_activa = False
    db.flush()
    resp = client.post(f"{AUTH}/refresh")
    assert resp.status_code == 403
    assert resp.json()["detail"] == "Institución inactiva o suspendida"
    assert "Max-Age=0" in resp.headers["set-cookie"]


def test_refresh_rechazado_si_usuario_desactivado(client, db, docente):
    _login(client)
    docente.esta_activo = False
    db.flush()
    resp = client.post(f"{AUTH}/refresh")
    assert resp.status_code == 403
    assert resp.json()["detail"] == "Cuenta de usuario inactiva"


# --- Logout -----------------------------------------------------------------

def test_logout_revoca_token_y_elimina_cookie(client, db, docente):
    refresh = _login(client).cookies["refresh_token"]

    resp = client.post(f"{AUTH}/logout")
    assert resp.status_code == 204
    set_cookie = resp.headers["set-cookie"]
    assert set_cookie.startswith("refresh_token=") and "Max-Age=0" in set_cookie

    registro = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(refresh))
    )
    assert registro.is_revoked is True

    # Tras el logout el token ya no permite renovar
    _usar_cookie(client, refresh)
    assert client.post(f"{AUTH}/refresh").status_code == 401


def test_logout_sin_cookie_es_idempotente(client):
    assert client.post(f"{AUTH}/logout").status_code == 204


# --- RBAC y tenant ----------------------------------------------------------

@pytest.fixture
def client_rbac(db):
    """App de prueba con rutas protegidas por las dependencias de deps.py."""
    rbac_app = FastAPI()

    @rbac_app.get("/solo-admin")
    def solo_admin(usuario: Usuario = Depends(require_roles(RolUsuario.ADMIN_INSTITUCION))):
        return {"rol": usuario.rol.value}

    @rbac_app.get("/docente-o-admin")
    def docente_o_admin(
        usuario: Usuario = Depends(
            require_roles(RolUsuario.DOCENTE, RolUsuario.ADMIN_INSTITUCION)
        ),
    ):
        return {"rol": usuario.rol.value}

    @rbac_app.get("/tenant")
    def tenant(institucion_id: uuid.UUID = Depends(get_current_tenant)):
        return {"institucion_id": str(institucion_id)}

    with _cliente(rbac_app, db) as cliente:
        yield cliente


def _token(client, email):
    return _login(client, email=email).json()["access_token"]


def test_rbac_permite_rol_autorizado(client, client_rbac, admin, docente):
    token_admin = _token(client, "admin@prueba.com")
    token_docente = _token(client, "docente@prueba.com")
    assert client_rbac.get("/solo-admin", headers=_bearer(token_admin)).status_code == 200
    assert client_rbac.get("/docente-o-admin", headers=_bearer(token_docente)).status_code == 200


def test_rbac_rechaza_rol_no_autorizado(client, client_rbac, docente, superadmin):
    for email in ("docente@prueba.com", "super@prueba.com"):
        resp = client_rbac.get("/solo-admin", headers=_bearer(_token(client, email)))
        assert resp.status_code == 403


def test_rbac_sin_token(client_rbac):
    assert client_rbac.get("/solo-admin").status_code == 401


def test_tenant_se_obtiene_del_usuario_autenticado(client, client_rbac, docente, institucion):
    resp = client_rbac.get("/tenant", headers=_bearer(_token(client, "docente@prueba.com")))
    assert resp.status_code == 200
    assert resp.json() == {"institucion_id": str(institucion.id)}


def test_tenant_rechaza_superadmin(client, client_rbac, superadmin):
    resp = client_rbac.get("/tenant", headers=_bearer(_token(client, "super@prueba.com")))
    assert resp.status_code == 403
