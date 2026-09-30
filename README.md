# Sistema Académico SaaS — Control de Asistencia Multiinstitución

Sistema SaaS de control de asistencia académica para múltiples instituciones educativas.

## Stack Tecnológico

| Capa | Tecnología |
|------|-----------|
| Backend | FastAPI + SQLAlchemy 2.0 (síncrono) + PostgreSQL 18 |
| Frontend | React 18 + TypeScript + Vite + Tailwind CSS |
| Auth | JWT firmado + Refresh Token (cookie HttpOnly) |
| ORM / Migraciones | SQLAlchemy 2.0 + Alembic |

## Inicio Rápido (Desarrollo Local)

### Requisitos Previos
- Python 3.11+ (probado con 3.14)
- Node.js 18+ / npm 10+
- PostgreSQL 15+ (instalado localmente en puerto 5432)

### Backend

```bash
# Instalar dependencias
pip install -r backend/requirements.txt

# Crear base de datos (solo la primera vez)
# psql -U postgres -c "CREATE DATABASE asistencia_db;"

# Copiar y configurar variables de entorno
cp backend/.env.example backend/.env
# Editar backend/.env con tu contraseña de PostgreSQL y los datos SEED_*

cd backend

# Aplicar migraciones (crea/actualiza las tablas)
python -m alembic upgrade head

# Crear institución por defecto y SUPERADMIN (idempotente)
python -m app.scripts.seed

# Ejecutar pruebas (usan la BD asistencia_db_test, se crea automáticamente)
python -m pytest -q

# Iniciar servidor de desarrollo
python -m uvicorn app.main:app --reload --port 8000
```

El backend queda disponible en:
- API: http://localhost:8000
- Docs (Swagger): http://localhost:8000/docs
- Health: http://localhost:8000/health

### Frontend

```bash
cd frontend
npm install
npm.cmd run dev

# Pruebas del frontend (Vitest + Testing Library)
npm test
```

El frontend queda disponible en: http://localhost:5173

## Estructura del Proyecto

```
sistema-academico-asistencia/
├── backend/           # FastAPI + SQLAlchemy + Alembic
│   ├── app/
│   │   ├── api/       # Endpoints y dependencias
│   │   ├── core/      # Config, seguridad, excepciones
│   │   ├── db/        # Motor, sesión y base declarativa
│   │   ├── models/    # Modelos ORM SQLAlchemy
│   │   ├── schemas/   # Esquemas Pydantic
│   │   ├── services/  # Lógica de negocio
│   │   └── main.py    # App FastAPI principal
│   ├── alembic/       # Migraciones de BD (alembic.ini en backend/)
│   ├── tests/         # Suite de pruebas
│   └── requirements.txt
├── frontend/          # React + TypeScript + Vite
│   └── src/
│       ├── services/  # Clientes Axios
│       ├── context/   # AuthContext (sesión en memoria)
│       ├── hooks/     # Hooks personalizados
│       ├── pages/     # Vistas por rol
│       └── components/
└── README.md
```


