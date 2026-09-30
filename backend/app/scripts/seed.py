"""
Script de datos semilla. Crea (si no existen) la institución por defecto y el
usuario SUPERADMIN inicial, tomando los valores de las variables SEED_* del .env.

Uso (desde la carpeta backend/):
    python -m app.scripts.seed

Es idempotente: ejecutarlo varias veces no duplica registros ni cambia la
contraseña de un SUPERADMIN ya existente.

Excepción de arranque (Fase 16): el SUPERADMIN inicial se crea con contraseña y
ya activado, porque no existe otro administrador que pueda invitarlo. Después
puede usar "Olvidé mi contraseña".
"""
import sys
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Institucion, Usuario
from app.models.enums import RolUsuario
from app.models.institucion import CONFIGURACION_INSTITUCION_DEFAULT


def seed_institucion(db: Session) -> Institucion:
    institucion = db.scalar(
        select(Institucion).where(Institucion.slug == settings.SEED_INSTITUCION_SLUG)
    )
    if institucion:
        print(f"[=] Institución '{institucion.nombre}' ya existe.")
        return institucion

    institucion = Institucion(
        nombre=settings.SEED_INSTITUCION_NOMBRE,
        slug=settings.SEED_INSTITUCION_SLUG,
        configuracion=dict(CONFIGURACION_INSTITUCION_DEFAULT),
    )
    db.add(institucion)
    db.flush()
    print(f"[+] Institución '{institucion.nombre}' creada.")
    return institucion


def seed_superadmin(db: Session) -> Usuario:
    email = (settings.SEED_SUPERADMIN_EMAIL or "").strip().lower()
    password = settings.SEED_SUPERADMIN_PASSWORD
    if not email or not password:
        sys.exit("Definir SEED_SUPERADMIN_EMAIL y SEED_SUPERADMIN_PASSWORD en backend/.env")

    usuario = db.scalar(select(Usuario).where(Usuario.email == email))
    if usuario:
        print(f"[=] Usuario '{email}' ya existe (rol {usuario.rol.value}).")
        return usuario

    # El SUPERADMIN opera a nivel de plataforma: no pertenece a ninguna institución
    usuario = Usuario(
        institucion_id=None,
        email=email,
        hashed_password=hash_password(password),
        nombres="Super",
        apellidos="Administrador",
        rol=RolUsuario.SUPERADMIN,
        activado_at=datetime.now(timezone.utc),
    )
    db.add(usuario)
    db.flush()
    print(f"[+] SUPERADMIN '{email}' creado.")
    return usuario


def main() -> None:
    with SessionLocal() as db:
        seed_institucion(db)
        seed_superadmin(db)
        db.commit()
    print("Seed completado.")


if __name__ == "__main__":
    main()
