import uuid
from collections.abc import Callable, Generator

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.session import SessionLocal
from app.models import Usuario
from app.models.enums import RolUsuario
from app.services.auth_service import motivo_inhabilitacion


def get_db() -> Generator[Session, None, None]:
    """
    Dependencia de FastAPI que provee una sesión de base de datos síncrona.
    La sesión se cierra automáticamente al finalizar la petición.

    Uso en endpoints:
        @router.get("/ruta")
        def mi_endpoint(db: Session = Depends(get_db)):
            ...
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


_bearer = HTTPBearer(auto_error=False)


def _no_autenticado(detalle: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detalle,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credenciales: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> Usuario:
    """
    Valida la firma y vigencia del access token y verifica en BD que el usuario
    y su institución sigan activos. El frontend interpreta el 401 como señal
    para intentar la renovación silenciosa vía /auth/refresh.
    """
    if credenciales is None:
        raise _no_autenticado("No autenticado")

    claims = decode_access_token(credenciales.credentials)
    if claims is None:
        raise _no_autenticado("Token inválido o expirado")

    try:
        usuario_id = uuid.UUID(claims["sub"])
    except ValueError:
        raise _no_autenticado("Token inválido o expirado")

    usuario = db.get(Usuario, usuario_id)
    if usuario is None:
        raise _no_autenticado("Token inválido o expirado")
    if motivo := motivo_inhabilitacion(usuario):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=motivo)
    return usuario


def require_roles(*roles: RolUsuario) -> Callable[..., Usuario]:
    """
    Dependencia RBAC: permite el acceso solo a los roles indicados.

    Uso:
        @router.get("/ruta")
        def endpoint(usuario: Usuario = Depends(require_roles(RolUsuario.ADMIN_INSTITUCION))):
            ...
    """
    permitidos = frozenset(roles)

    def _verificar_rol(usuario: Usuario = Depends(get_current_user)) -> Usuario:
        if usuario.rol not in permitidos:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tiene permisos para realizar esta acción",
            )
        return usuario

    return _verificar_rol


def get_current_tenant(usuario: Usuario = Depends(get_current_user)) -> uuid.UUID:
    """
    Provee el institucion_id del usuario autenticado para filtrar consultas.
    El valor proviene de la BD (no de un parámetro del cliente); la institución
    ya fue validada como activa en get_current_user. El SUPERADMIN no tiene
    contexto institucional, por lo que no puede usar endpoints de tenant.
    """
    if usuario.institucion_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Este recurso requiere un usuario perteneciente a una institución",
        )
    return usuario.institucion_id


def require_tenant_roles(*roles: RolUsuario) -> Callable[..., uuid.UUID]:
    """
    Combina RBAC y tenant: exige uno de los `roles` y retorna el institucion_id
    del usuario en sesión (nunca uno enviado por el cliente).

    Uso:
        def endpoint(institucion_id: uuid.UUID = Depends(require_tenant_roles(RolUsuario.ADMIN_INSTITUCION))):
    """
    verificar_rol = require_roles(*roles)

    def _tenant(usuario: Usuario = Depends(verificar_rol)) -> uuid.UUID:
        return get_current_tenant(usuario)

    return _tenant
