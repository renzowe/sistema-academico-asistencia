from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

# Motor síncrono usando psycopg2-binary (según decisión técnica del plan)
# Pool de conexiones estándar de SQLAlchemy
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,       # Verifica conexiones antes de usarlas
    pool_size=10,             # Conexiones activas en el pool
    max_overflow=20,          # Conexiones extra permitidas sobre pool_size
    echo=False,               # Cambiar a True para ver SQL en consola (debug)
)

# Fábrica de sesiones sincrónica
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)
