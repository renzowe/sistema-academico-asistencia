"""
Gestión de usuarios de una institución.

Todas las funciones reciben el `institucion_id` y el conjunto de `roles` que el
solicitante puede gestionar, y filtran por ambos: un usuario de otra institución
o con otro rol se trata como inexistente (404).

- ADMIN_INSTITUCION: su propia institución (get_current_tenant), DOCENTE/ESTUDIANTE.
- SUPERADMIN: cualquier institución (por URL), solo ADMIN_INSTITUCION.
"""
from collections.abc import Collection
import math
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, undefer

from app.core.exceptions import ConflictError, NotFoundError
from app.models import Usuario
from app.models.enums import AccionAuditoria, RolUsuario
from app.schemas.common import Pagina
from app.schemas.usuario import UsuarioDatosBase, UsuarioRead, UsuarioUpdate
from app.services import audit_service, token_cuenta_service
from app.services.audit_service import instantanea_usuario
from app.services.auth_service import revocar_tokens_usuario

# Roles que gestiona cada tipo de administrador (matriz de permisos)
ROLES_ADMIN_INSTITUCION = (RolUsuario.DOCENTE, RolUsuario.ESTUDIANTE)
ROLES_SUPERADMIN = (RolUsuario.ADMIN_INSTITUCION,)

Roles = Collection[RolUsuario]


def _alcance(institucion_id: uuid.UUID, roles: Roles):
    """Condiciones que delimitan los usuarios que el solicitante puede ver y gestionar."""
    return (Usuario.institucion_id == institucion_id, Usuario.rol.in_(roles))


def _obtener(
    db: Session, institucion_id: uuid.UUID, usuario_id: uuid.UUID, roles: Roles
) -> Usuario:
    usuario = db.scalar(
        select(Usuario).where(Usuario.id == usuario_id, *_alcance(institucion_id, roles))
    )
    if usuario is None:
        raise NotFoundError("Usuario no encontrado")
    return usuario


def _validar_email_disponible(
    db: Session, email: str, excluir_id: uuid.UUID | None = None
) -> None:
    """El email es único en TODA la plataforma, no solo en la institución."""
    consulta = select(Usuario.id).where(Usuario.email == email)
    if excluir_id is not None:
        consulta = consulta.where(Usuario.id != excluir_id)
    if db.scalar(consulta) is not None:
        raise ConflictError(f"El correo '{email}' ya está registrado en la plataforma")


def listar(
    db: Session,
    institucion_id: uuid.UUID,
    page: int,
    page_size: int,
    roles: Roles,
    rol: RolUsuario | None = None,
    q: str | None = None,
    esta_activo: bool | None = None,
) -> Pagina[UsuarioRead]:
    filtros = list(_alcance(institucion_id, roles))
    if rol is not None:
        filtros.append(Usuario.rol == rol)
    if esta_activo is not None:
        filtros.append(Usuario.esta_activo.is_(esta_activo))
    if q and q.strip():
        patron = f"%{q.strip()}%"
        nombre_completo = func.concat(Usuario.nombres, " ", Usuario.apellidos)
        filtros.append(
            or_(
                nombre_completo.ilike(patron),
                Usuario.email.ilike(patron),
                Usuario.numero_documento.ilike(patron),
            )
        )

    total = db.scalar(select(func.count(Usuario.id)).where(*filtros)) or 0
    usuarios = db.scalars(
        select(Usuario)
        .options(undefer(Usuario.invitacion_expira_en))
        .where(*filtros)
        .order_by(Usuario.apellidos, Usuario.nombres, Usuario.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return Pagina[UsuarioRead](
        items=[UsuarioRead.model_validate(u) for u in usuarios],
        total=total,
        page=page,
        page_size=page_size,
        pages=math.ceil(total / page_size) if total else 0,
    )


def obtener(
    db: Session, institucion_id: uuid.UUID, usuario_id: uuid.UUID, roles: Roles
) -> Usuario:
    return _obtener(db, institucion_id, usuario_id, roles)


def crear(
    db: Session,
    institucion_id: uuid.UUID,
    datos: UsuarioDatosBase,
    rol: RolUsuario,
    roles: Roles,
    *,
    actor: Usuario,
) -> Usuario:
    """
    Crea un usuario con `rol` en la institución indicada (el rol debe estar en
    `roles`). Queda pendiente de activación y sin contraseña: el llamador emite
    la invitación (token_cuenta_service.invitar) y envía el correo tras el commit.
    """
    if rol not in roles:
        raise ValueError(f"Rol {rol} fuera del alcance permitido")  # error de programación
    _validar_email_disponible(db, datos.email)
    usuario = Usuario(
        institucion_id=institucion_id,
        email=datos.email,
        nombres=datos.nombres,
        apellidos=datos.apellidos,
        tipo_documento=datos.tipo_documento,
        numero_documento=datos.numero_documento,
        rol=rol,
    )
    db.add(usuario)
    db.flush()
    db.refresh(usuario)
    audit_service.registrar(
        db, AccionAuditoria.USUARIO_CREADO, entidad="usuario", entidad_id=usuario.id,
        institucion_id=institucion_id, actor=actor, despues=instantanea_usuario(usuario),
    )
    return usuario


def actualizar(
    db: Session,
    institucion_id: uuid.UUID,
    usuario_id: uuid.UUID,
    datos: UsuarioUpdate,
    roles: Roles,
    *,
    actor: Usuario,
) -> Usuario:
    usuario = _obtener(db, institucion_id, usuario_id, roles)
    _validar_email_disponible(db, datos.email, excluir_id=usuario.id)
    anterior = instantanea_usuario(usuario)
    cambia_email = datos.email != usuario.email

    usuario.email = datos.email
    usuario.nombres = datos.nombres
    usuario.apellidos = datos.apellidos
    usuario.tipo_documento = datos.tipo_documento
    usuario.numero_documento = datos.numero_documento
    db.flush()
    db.refresh(usuario)
    if cambia_email:
        # Los enlaces ya enviados fueron a la dirección anterior: dejan de valer
        token_cuenta_service.invalidar_enlaces(db, usuario)
    antes, despues = audit_service.diferencias(anterior, instantanea_usuario(usuario))
    if despues:
        audit_service.registrar(
            db, AccionAuditoria.USUARIO_ACTUALIZADO, entidad="usuario", entidad_id=usuario.id,
            institucion_id=institucion_id, actor=actor, antes=antes, despues=despues,
        )
    return usuario


def cambiar_estado(
    db: Session,
    institucion_id: uuid.UUID,
    usuario_id: uuid.UUID,
    esta_activo: bool,
    roles: Roles,
    *,
    actor: Usuario,
) -> Usuario:
    """Al desactivar se cierran sus sesiones; el login y el refresh responden 403."""
    usuario = _obtener(db, institucion_id, usuario_id, roles)
    if usuario.esta_activo != esta_activo:
        usuario.esta_activo = esta_activo
        if not esta_activo:
            revocar_tokens_usuario(db, usuario.id)
        db.flush()
        db.refresh(usuario)
        audit_service.registrar(
            db,
            AccionAuditoria.USUARIO_REACTIVADO if esta_activo else AccionAuditoria.USUARIO_DESACTIVADO,
            entidad="usuario", entidad_id=usuario.id, institucion_id=institucion_id, actor=actor,
            antes={"email": usuario.email, "esta_activo": not esta_activo},
            despues={"email": usuario.email, "esta_activo": esta_activo},
        )
    return usuario

