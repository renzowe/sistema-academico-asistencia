from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.core.config import settings
from app.core.exceptions import SolicitudInvalidaError
from app.core.rate_limit import limitador_cuentas, limitador_login
from app.core.seguridad_http import contexto_actual
from app.models import Usuario
from app.models.enums import AccionAuditoria, RolUsuario
from app.schemas.auth import (
    EnlaceInfo,
    LoginRequest,
    NuevaPasswordRequest,
    OlvidePasswordRequest,
    TokenRequest,
    TokenResponse,
)
from app.schemas.usuario import MensajeResponse, UsuarioMe
from app.services import audit_service, auth_service, token_cuenta_service
from app.services.email import despachar
from app.services.auth_service import AuthError

router = APIRouter()

REFRESH_COOKIE_NAME = "refresh_token"
# La cookie solo se envía a los endpoints de autenticación
REFRESH_COOKIE_PATH = "/api/v1/auth"


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=token,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
    )


def _delete_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
    )


def _token_response(usuario: Usuario) -> TokenResponse:
    return TokenResponse(
        access_token=auth_service.emitir_access_token(usuario),
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


def _claves_login(email: str) -> list[tuple[str, int, str]]:
    """(clave, fallos permitidos, alcance) que limitan un intento de login."""
    ip = contexto_actual().ip or "desconocida"
    return [
        (f"cuenta:{email}", settings.LOGIN_MAX_FALLOS_CUENTA, "cuenta"),
        (f"ip:{ip}", settings.LOGIN_MAX_FALLOS_IP, "ip"),
    ]


def _demasiados_intentos(segundos: int) -> HTTPException:
    minutos = max(1, round(segundos / 60))
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail=f"Demasiados intentos. Intente nuevamente en {minutos} minuto(s).",
        headers={"Retry-After": str(segundos)},
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Iniciar sesión",
    responses={429: {"description": "Demasiados intentos fallidos (por cuenta o por IP)"}},
)
def login(datos: LoginRequest, response: Response, db: Session = Depends(get_db)):
    """
    Valida email y contraseña. Retorna el access token en el cuerpo y establece
    el refresh token en una cookie HttpOnly.

    Rate limiting: tras LOGIN_MAX_FALLOS_CUENTA credenciales inválidas para una
    cuenta, o LOGIN_MAX_FALLOS_IP desde una IP, dentro de la ventana, se
    responde 429 (sin verificar la contraseña) hasta que venzan los fallos.
    """
    claves = _claves_login(datos.email)
    ventana = settings.LOGIN_VENTANA_SEGUNDOS
    espera = max(limitador_login.segundos_bloqueo(clave, maximo, ventana) for clave, maximo, _ in claves)
    if espera:
        raise _demasiados_intentos(espera)

    try:
        usuario = auth_service.autenticar(db, datos.email, datos.password)
    except AuthError as error:
        # Solo cuentan las credenciales inválidas (un 403 implica contraseña correcta)
        if error.status_code == status.HTTP_401_UNAUTHORIZED:
            alcanzados = [
                alcance for clave, maximo, alcance in claves
                if limitador_login.registrar_fallo(clave, maximo, ventana)
            ]
            if alcanzados:
                audit_service.registrar(
                    db, AccionAuditoria.LOGIN_BLOQUEADO, entidad="login", institucion_id=None,
                    despues={"email": datos.email, "limite_por": alcanzados, "ventana_segundos": ventana},
                )
                db.commit()
        raise HTTPException(status_code=error.status_code, detail=error.detail)

    # El bloqueo por IP no se reinicia: un login válido no debe "limpiar" un ataque
    limitador_login.reiniciar(claves[0][0])
    refresh_token = auth_service.emitir_refresh_token(db, usuario)
    if usuario.rol == RolUsuario.SUPERADMIN:
        audit_service.registrar(
            db, AccionAuditoria.LOGIN_SUPERADMIN, entidad="usuario", entidad_id=usuario.id,
            institucion_id=None, actor=usuario,
        )
    db.commit()

    _set_refresh_cookie(response, refresh_token)
    return _token_response(usuario)


@router.post("/refresh", response_model=TokenResponse, summary="Renovar access token")
def refresh(
    response: Response,
    db: Session = Depends(get_db),
    refresh_token: str | None = Cookie(default=None),
):
    """
    Lee el refresh token de la cookie HttpOnly, lo rota (revoca el anterior y
    emite uno nuevo en la cookie) y retorna un nuevo access token.
    """
    try:
        usuario, nuevo_refresh_token = auth_service.rotar_refresh_token(db, refresh_token)
    except AuthError as error:
        # Se construye la respuesta manualmente para poder limpiar la cookie
        # (los headers de `response` se descartan al lanzar HTTPException).
        headers = {"Set-Cookie": _cookie_expirada()}
        if error.status_code == status.HTTP_401_UNAUTHORIZED:
            headers["WWW-Authenticate"] = "Bearer"
        raise HTTPException(status_code=error.status_code, detail=error.detail, headers=headers)
    db.commit()

    _set_refresh_cookie(response, nuevo_refresh_token)
    return _token_response(usuario)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Cerrar sesión")
def logout(
    response: Response,
    db: Session = Depends(get_db),
    refresh_token: str | None = Cookie(default=None),
):
    """Revoca el refresh token de la cookie y la elimina del navegador."""
    auth_service.revocar_refresh_token(db, refresh_token)
    db.commit()
    _delete_refresh_cookie(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UsuarioMe, summary="Perfil del usuario en sesión")
def me(usuario: Usuario = Depends(get_current_user)):
    return usuario


def _cookie_expirada() -> str:
    """Valor de Set-Cookie que elimina la cookie del refresh token."""
    temp = Response()
    _delete_refresh_cookie(temp)
    return temp.headers["set-cookie"]


# ---------------------------------------------------------------------------
# Activación de cuentas y recuperación de contraseña (Fase 16). Públicos.
# ---------------------------------------------------------------------------

MSG_OLVIDE = (
    "Si el correo corresponde a una cuenta activa, recibirás un enlace para restablecer "
    "tu contraseña. Revisa también la carpeta de spam."
)


def _ip() -> str:
    return contexto_actual().ip or "desconocida"


def _con_limite_de_enlaces(operacion):
    """
    Aplica el límite de enlaces inválidos por IP (TOKEN_MAX_FALLOS_IP): tras
    demasiados intentos fallidos desde una IP se responde 429.
    """
    clave, maximo, ventana = f"token-ip:{_ip()}", settings.TOKEN_MAX_FALLOS_IP, settings.RECUPERACION_VENTANA_SEGUNDOS
    if espera := limitador_cuentas.segundos_bloqueo(clave, maximo, ventana):
        raise _demasiados_intentos(espera)
    try:
        return operacion()
    except SolicitudInvalidaError:
        limitador_cuentas.registrar_fallo(clave, maximo, ventana)
        raise


@router.post("/verificar-token", response_model=EnlaceInfo, summary="Validar un enlace de activación o recuperación")
def verificar_token(datos: TokenRequest, db: Session = Depends(get_db)):
    """No consume el enlace: solo indica si sirve y a quién pertenece (correo enmascarado)."""
    enlace = _con_limite_de_enlaces(lambda: token_cuenta_service.verificar(db, datos.token))
    usuario = enlace.usuario
    return EnlaceInfo(
        tipo=enlace.tipo.value,
        nombres=usuario.nombres,
        email=token_cuenta_service.enmascarar_email(usuario.email),
        institucion=usuario.institucion.nombre if usuario.institucion else None,
        expira_en=enlace.expira_en,
    )


@router.post("/activar", response_model=MensajeResponse, summary="Activar la cuenta con el enlace de invitación")
def activar_cuenta(datos: NuevaPasswordRequest, db: Session = Depends(get_db)):
    """Define la contraseña y activa la cuenta. El enlace queda consumido."""
    _con_limite_de_enlaces(lambda: token_cuenta_service.activar(db, datos.token, datos.password))
    db.commit()
    return MensajeResponse(detail="Tu cuenta está activa. Ya puedes iniciar sesión.")


@router.post(
    "/olvide-password",
    response_model=MensajeResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Solicitar un enlace para restablecer la contraseña",
)
def olvide_password(datos: OlvidePasswordRequest, tareas: BackgroundTasks, db: Session = Depends(get_db)):
    """
    Responde siempre lo mismo, exista o no el correo (no permite averiguar qué
    cuentas existen). Límite por correo y por IP; cada solicitud cuenta.
    """
    ventana = settings.RECUPERACION_VENTANA_SEGUNDOS
    claves = [
        (f"olvide-correo:{datos.email}", settings.RECUPERACION_MAX_POR_CORREO),
        (f"olvide-ip:{_ip()}", settings.RECUPERACION_MAX_POR_IP),
    ]
    if espera := max(limitador_cuentas.segundos_bloqueo(c, m, ventana) for c, m in claves):
        raise _demasiados_intentos(espera)
    for clave, maximo in claves:
        limitador_cuentas.registrar_fallo(clave, maximo, ventana)

    enlace = token_cuenta_service.solicitar_recuperacion(db, datos.email)
    db.commit()
    despachar(tareas, enlace)
    return MensajeResponse(detail=MSG_OLVIDE)


@router.post("/restablecer-password", response_model=MensajeResponse, summary="Definir una nueva contraseña con el enlace")
def restablecer_password(datos: NuevaPasswordRequest, db: Session = Depends(get_db)):
    """Cambia la contraseña y cierra todas las sesiones abiertas del usuario."""
    _con_limite_de_enlaces(lambda: token_cuenta_service.restablecer(db, datos.token, datos.password))
    db.commit()
    return MensajeResponse(detail="Tu contraseña se actualizó. Ya puedes iniciar sesión.")
