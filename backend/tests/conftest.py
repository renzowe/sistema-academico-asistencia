"""
Fixtures compartidas. Las pruebas usan una base de datos PostgreSQL separada
(<nombre_bd>_test) para no alterar los datos de desarrollo; se crea si no existe
y su esquema se construye con las migraciones de Alembic.
"""
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.rate_limit import limitador_cuentas, limitador_login
from app.main import app
from app.models import Institucion
from app.models.enums import RolUsuario
from app.services.email import CorreoMemoria, usar_proveedor
from tests.helpers import cliente, crear_usuario

BACKEND_DIR = Path(__file__).resolve().parent.parent
TEST_DATABASE_URL = make_url(settings.DATABASE_URL).set(
    database=f"{make_url(settings.DATABASE_URL).database}_test"
)


def _crear_bd_de_pruebas_si_no_existe() -> None:
    admin_engine = create_engine(
        TEST_DATABASE_URL.set(database="postgres"), isolation_level="AUTOCOMMIT"
    )
    with admin_engine.connect() as conn:
        existe = conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :nombre"),
            {"nombre": TEST_DATABASE_URL.database},
        )
        if not existe:
            conn.execute(text(f'CREATE DATABASE "{TEST_DATABASE_URL.database}"'))
    admin_engine.dispose()


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    _crear_bd_de_pruebas_si_no_existe()
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    # ConfigParser interpreta '%' como interpolación: se escapa
    url = TEST_DATABASE_URL.render_as_string(hide_password=False).replace("%", "%%")
    config.set_main_option("sqlalchemy.url", url)
    return config


@pytest.fixture(scope="session")
def engine(alembic_config: Config) -> Generator[Engine, None, None]:
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
    engine = create_engine(TEST_DATABASE_URL)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Generator[Session, None, None]:
    """Sesión dentro de una transacción que se revierte al terminar cada prueba."""
    with engine.connect() as connection:
        transaction = connection.begin()
        session = Session(bind=connection, join_transaction_mode="create_savepoint")
        try:
            yield session
        finally:
            session.close()
            transaction.rollback()


@pytest.fixture(autouse=True)
def _limitador_limpio():
    """El limitador de login vive en memoria del proceso: cada prueba empieza de cero."""
    limitador_login.limpiar()
    limitador_cuentas.limpiar()
    yield
    limitador_login.limpiar()
    limitador_cuentas.limpiar()


@pytest.fixture(autouse=True)
def correo() -> Generator[CorreoMemoria, None, None]:
    """Los correos de las pruebas se capturan en memoria (nunca salen ni se imprimen)."""
    buzon = CorreoMemoria()
    usar_proveedor(buzon)
    yield buzon
    usar_proveedor(None)


# --- Fixtures de API -------------------------------------------------------

@pytest.fixture
def institucion(db):
    inst = Institucion(nombre="Instituto Prueba", slug="instituto-prueba")
    db.add(inst)
    db.flush()
    return inst


@pytest.fixture
def docente(db, institucion):
    return crear_usuario(db, "docente@prueba.com", RolUsuario.DOCENTE, institucion.id)


@pytest.fixture
def admin(db, institucion):
    return crear_usuario(db, "admin@prueba.com", RolUsuario.ADMIN_INSTITUCION, institucion.id)


@pytest.fixture
def estudiante(db, institucion):
    return crear_usuario(db, "estudiante@prueba.com", RolUsuario.ESTUDIANTE, institucion.id)


@pytest.fixture
def superadmin(db):
    return crear_usuario(db, "super@prueba.com", RolUsuario.SUPERADMIN, None)


@pytest.fixture
def client(db):
    with cliente(app, db) as test_client:
        yield test_client
    app.dependency_overrides.clear()
