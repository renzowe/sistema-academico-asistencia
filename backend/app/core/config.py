from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path
from typing import List, Literal


class Settings(BaseSettings):
    """
    Configuración central del backend. Lee variables desde el archivo .env
    mediante pydantic-settings.
    """
    # Base de datos
    DATABASE_URL: str

    # JWT / Autenticación
    SECRET_KEY: str = Field(min_length=32)
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Cookie de Refresh Token
    # False en desarrollo local (HTTP), True en producción (HTTPS)
    COOKIE_SECURE: bool = False
    # "none" exige COOKIE_SECURE=True (frontend y backend en dominios distintos)
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"

    # CORS: Lista de orígenes permitidos
    # En .env se define como string separada por comas
    CORS_ORIGINS: str = "http://localhost:5173"

    # Código QR dinámico (Fase 10): vigencia de cada token y gracia por latencia de red
    QR_TOKEN_TTL_SECONDS: int = Field(default=15, ge=5, le=60)
    QR_GRACIA_SEGUNDOS: int = Field(default=5, ge=0, le=30)

    # Geocerca (Fase 11): la precisión reportada por el navegador amplía el radio
    # como mucho este margen, para no aceptar ubicaciones arbitrariamente imprecisas
    GEO_MARGEN_INCERTIDUMBRE_MAX_METROS: int = Field(default=25, ge=0, le=200)

    # Comprobantes de justificación (Fase 12): almacenamiento local en desarrollo
    MEDIA_ROOT: str = str(Path(__file__).resolve().parents[2] / "media")
    JUSTIFICACION_MAX_MB: int = Field(default=5, ge=1, le=50)

    # Hardening (Fase 14)
    # Proxies inversos de confianza delante del backend (p. ej. 1 en Render):
    # la IP real del cliente se toma de X-Forwarded-For solo si es > 0
    PROXY_HOPS_CONFIABLES: int = Field(default=0, ge=0, le=5)
    # Rate limiting del login: fallos permitidos por cuenta y por IP en la ventana.
    # El límite por IP es holgado porque un campus suele salir por una sola IP pública.
    LOGIN_MAX_FALLOS_CUENTA: int = Field(default=5, ge=1)
    LOGIN_MAX_FALLOS_IP: int = Field(default=30, ge=1)
    LOGIN_VENTANA_SEGUNDOS: int = Field(default=900, ge=10)
    # Swagger/ReDoc: se recomienda desactivarlos en producción
    DOCS_HABILITADOS: bool = True
    # Strict-Transport-Security: activar solo cuando el backend se sirve por HTTPS
    HSTS_HABILITADO: bool = False

    # Activación de cuentas y recuperación de contraseña (Fase 16)
    # Los enlaces de los correos apuntan al frontend: <FRONTEND_URL>/activar-cuenta#token=...
    FRONTEND_URL: str = "http://localhost:5173"
    INVITACION_EXPIRE_HOURS: int = Field(default=72, ge=1, le=24 * 30)
    PASSWORD_RESET_EXPIRE_MINUTES: int = Field(default=30, ge=5, le=24 * 60)
    # "Olvidé mi contraseña": solicitudes permitidas por correo y por IP dentro de la ventana
    RECUPERACION_MAX_POR_CORREO: int = Field(default=5, ge=1)
    RECUPERACION_MAX_POR_IP: int = Field(default=20, ge=1)
    RECUPERACION_VENTANA_SEGUNDOS: int = Field(default=900, ge=10)
    # Enlaces inválidos permitidos por IP (verificar/activar/restablecer) y reenvíos por usuario
    TOKEN_MAX_FALLOS_IP: int = Field(default=20, ge=1)
    REENVIOS_MAX_POR_USUARIO: int = Field(default=5, ge=1)

    # Correo saliente. "console" imprime los correos en la terminal (desarrollo);
    # "smtp" los envía por cualquier servidor SMTP (Gmail, Brevo, SendGrid, Mailpit...);
    # "brevo" usa la API HTTPS de Brevo (para hostings que bloquean el SMTP, como Render gratuito)
    EMAIL_BACKEND: Literal["console", "smtp", "brevo"] = "console"
    BREVO_API_KEY: str | None = None
    EMAIL_FROM: str = "Sistema de Asistencia <no-reply@localhost>"
    SMTP_HOST: str | None = None
    SMTP_PORT: int = Field(default=587, ge=1, le=65535)
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    # starttls (puerto 587), ssl (puerto 465) o ninguna (servidores locales como Mailpit)
    SMTP_SEGURIDAD: Literal["starttls", "ssl", "ninguna"] = "starttls"
    SMTP_TIMEOUT_SEGUNDOS: int = Field(default=15, ge=1, le=120)

    # Datos semilla (script app/scripts/seed.py)
    SEED_INSTITUCION_NOMBRE: str = "SICAV1"
    SEED_INSTITUCION_SLUG: str = "sicav1"
    SEED_SUPERADMIN_EMAIL: str | None = None
    SEED_SUPERADMIN_PASSWORD: str | None = None

    @model_validator(mode="after")
    def _validar_correo(self) -> "Settings":
        if self.EMAIL_BACKEND == "smtp" and not self.SMTP_HOST:
            raise ValueError("EMAIL_BACKEND=smtp requiere SMTP_HOST")
        if self.EMAIL_BACKEND == "brevo" and not self.BREVO_API_KEY:
            raise ValueError("EMAIL_BACKEND=brevo requiere BREVO_API_KEY")
        return self

    @property
    def frontend_url(self) -> str:
        return self.FRONTEND_URL.rstrip("/")

    @property
    def cors_origins_list(self) -> List[str]:
        """Retorna la lista de orígenes CORS parseada desde la variable de entorno."""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )


# Instancia singleton de settings para importar en toda la app
settings = Settings()
