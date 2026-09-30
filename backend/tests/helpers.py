"""Utilidades compartidas por las pruebas de API."""
import re
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.deps import get_db
from app.core.security import hash_password
from app.models import Usuario
from app.models.enums import RolUsuario

AUTH = "/api/v1/auth"
PASSWORD = "Clave-Segura-123"


def crear_usuario(db, email: str, rol: RolUsuario, institucion_id) -> Usuario:
    usuario = Usuario(
        institucion_id=institucion_id,
        email=email,
        hashed_password=hash_password(PASSWORD),
        nombres="Nombre",
        apellidos="Apellido",
        rol=rol,
        activado_at=datetime.now(timezone.utc),  # cuenta ya activada (Fase 16)
    )
    db.add(usuario)
    db.flush()
    return usuario


def cliente(aplicacion: FastAPI, db) -> TestClient:
    """TestClient cuyas peticiones usan la sesión transaccional de la prueba."""
    aplicacion.dependency_overrides[get_db] = lambda: db
    return TestClient(aplicacion)


def login(client: TestClient, email: str = "docente@prueba.com", password: str = PASSWORD):
    return client.post(f"{AUTH}/login", json={"email": email, "password": password})


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def token(client: TestClient, email: str) -> str:
    return login(client, email=email).json()["access_token"]


def token_del_correo(mensaje) -> str:
    """Extrae el token del enlace (…#token=XYZ) de un correo capturado."""
    coincidencia = re.search(r"#token=([A-Za-z0-9_-]+)", mensaje.texto)
    assert coincidencia, mensaje.texto
    return coincidencia.group(1)
