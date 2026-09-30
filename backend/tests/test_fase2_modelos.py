"""Pruebas de la Fase 2: migraciones, restricciones de modelos core y seed."""
import uuid

import pytest
from alembic import command
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password, verify_password
from app.models import Institucion, Usuario
from app.models.enums import RolUsuario
from app.scripts.seed import seed_institucion, seed_superadmin


def _institucion(db: Session, slug: str) -> Institucion:
    institucion = Institucion(nombre=slug.upper(), slug=slug)
    db.add(institucion)
    db.flush()
    return institucion


def _usuario(institucion_id, email: str, rol: RolUsuario = RolUsuario.DOCENTE) -> Usuario:
    return Usuario(
        institucion_id=institucion_id,
        email=email,
        hashed_password=hash_password("clave-de-prueba"),
        nombres="Nombre",
        apellidos="Apellido",
        rol=rol,
    )


# --- Migraciones ------------------------------------------------------------

def test_migracion_downgrade_y_upgrade(alembic_config, engine):
    command.downgrade(alembic_config, "base")
    with engine.connect() as conn:
        tablas = inspect(conn).get_table_names()
    assert "institucion" not in tablas and "usuario" not in tablas

    command.upgrade(alembic_config, "head")
    with engine.connect() as conn:
        insp = inspect(conn)
        assert {"institucion", "usuario"} <= set(insp.get_table_names())
        indices_usuario = {ix["name"] for ix in insp.get_indexes("usuario")}
        assert "ix_usuario_institucion_id" in indices_usuario
        assert "uq_usuario_email" in {uq["name"] for uq in insp.get_unique_constraints("usuario")}
        assert "ix_institucion_slug" in {ix["name"] for ix in insp.get_indexes("institucion")}


# --- Restricciones ------------------------------------------------------------

def test_email_unico_global_entre_instituciones(db):
    inst_a = _institucion(db, "inst-a")
    inst_b = _institucion(db, "inst-b")
    db.add(_usuario(inst_a.id, "repetido@correo.com"))
    db.flush()

    db.add(_usuario(inst_b.id, "repetido@correo.com"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_email_debe_estar_en_minusculas(db):
    inst = _institucion(db, "inst-c")
    db.add(_usuario(inst.id, "Mayusculas@Correo.com"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_institucion_inexistente_rechazada_por_fk(db):
    db.add(_usuario(uuid.uuid4(), "sin-institucion@correo.com"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_slug_de_institucion_unico(db):
    _institucion(db, "duplicado")
    db.add(Institucion(nombre="Otra", slug="duplicado"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_superadmin_no_pertenece_a_institucion(db):
    inst = _institucion(db, "inst-d")
    db.add(_usuario(inst.id, "super@correo.com", RolUsuario.SUPERADMIN))
    with pytest.raises(IntegrityError):
        db.flush()


def test_rol_institucional_requiere_institucion(db):
    db.add(_usuario(None, "docente@correo.com", RolUsuario.DOCENTE))
    with pytest.raises(IntegrityError):
        db.flush()


def test_valores_por_defecto(db):
    inst = _institucion(db, "inst-e")
    usuario = _usuario(inst.id, "defaults@correo.com")
    db.add(usuario)
    db.flush()
    db.refresh(inst)
    db.refresh(usuario)
    assert inst.esta_activa is True and inst.configuracion == {}
    assert usuario.esta_activo is True
    assert usuario.created_at is not None and usuario.updated_at is not None


def test_ids_son_uuid_v7_y_crecientes(db):
    """Las PK se generan como UUIDv7 (ordenadas por tiempo) en todas las tablas."""
    from app.db.base import Base

    primero = _institucion(db, "inst-v7-a")
    segundo = _institucion(db, "inst-v7-b")
    assert primero.id.version == 7 and segundo.id.version == 7
    assert primero.id < segundo.id
    for tabla in Base.metadata.sorted_tables:
        for columna in tabla.primary_key.columns:
            assert columna.default is not None, tabla.name
            assert columna.default.arg.__name__ == "uuid7", tabla.name


# --- Seed y hashing ---------------------------------------------------------

def test_seed_crea_institucion_y_superadmin_idempotente(db):
    institucion = seed_institucion(db)
    superadmin = seed_superadmin(db)
    # Segunda ejecución: no duplica
    seed_institucion(db)
    seed_superadmin(db)

    assert institucion.nombre == settings.SEED_INSTITUCION_NOMBRE
    assert institucion.configuracion["umbral_inasistencia"] == 30
    assert superadmin.rol == RolUsuario.SUPERADMIN
    assert superadmin.institucion_id is None
    assert superadmin.hashed_password.startswith("$argon2id$")
    assert superadmin.hashed_password != settings.SEED_SUPERADMIN_PASSWORD
    assert verify_password(settings.SEED_SUPERADMIN_PASSWORD, superadmin.hashed_password)
    assert db.scalar(select(Usuario).where(Usuario.email == superadmin.email)) is superadmin
    assert len(db.scalars(select(Institucion).where(Institucion.slug == institucion.slug)).all()) == 1


def test_verify_password_rechaza_clave_incorrecta():
    hashed = hash_password("correcta")
    assert verify_password("correcta", hashed)
    assert not verify_password("incorrecta", hashed)
    assert not verify_password("correcta", "hash-invalido")
