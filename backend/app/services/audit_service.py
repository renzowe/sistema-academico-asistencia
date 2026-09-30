"""
Bitácora de auditoría (Fase 14).

`registrar` es la única vía de escritura: la llaman los servicios dentro de la
misma transacción que la operación auditada (si la operación se revierte, su
registro también). La IP y el User-Agent se toman del contexto de la petición
(app/core/seguridad_http.py), así los servicios no dependen de HTTP.

Consulta: el SUPERADMIN ve toda la plataforma; el ADMIN_INSTITUCION solo los
eventos de su institución.
"""
import math
import uuid
from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from fastapi.encoders import jsonable_encoder
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, aliased

from app.core.seguridad_http import contexto_actual
from app.models import Auditoria, Institucion, Usuario
from app.models.enums import AccionAuditoria, RolUsuario
from app.schemas.auditoria import ActorAuditoria, AuditoriaResponse, InstitucionAuditoria
from app.schemas.common import Pagina

# Campos de usuario que se guardan en la bitácora (nunca la contraseña ni su hash)
CAMPOS_USUARIO = ("email", "nombres", "apellidos", "tipo_documento", "numero_documento", "rol", "esta_activo")


def registrar(
    db: Session,
    accion: AccionAuditoria,
    *,
    entidad: str,
    institucion_id: uuid.UUID | None,
    actor: Usuario | None = None,
    entidad_id: uuid.UUID | None = None,
    antes: dict[str, Any] | None = None,
    despues: dict[str, Any] | None = None,
) -> Auditoria:
    contexto = contexto_actual()
    evento = Auditoria(
        institucion_id=institucion_id,
        usuario_id=actor.id if actor else None,
        accion=accion.value,
        entidad_afectada=entidad,
        entidad_id=entidad_id,
        valores_anteriores=jsonable_encoder(antes) if antes is not None else None,
        valores_nuevos=jsonable_encoder(despues) if despues is not None else None,
        ip_address=contexto.ip,
        user_agent=contexto.user_agent,
        # Hora real del evento (now() de SQL daría la del inicio de la transacción)
        created_at=datetime.now(timezone.utc),
    )
    db.add(evento)
    db.flush()
    return evento


def instantanea_usuario(usuario: Usuario) -> dict[str, Any]:
    return {campo: getattr(usuario, campo) for campo in CAMPOS_USUARIO}


def diferencias(antes: dict[str, Any], despues: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Solo los campos que cambiaron (para eventos de edición)."""
    claves = [c for c in despues if antes.get(c) != despues.get(c)]
    return {c: antes.get(c) for c in claves}, {c: despues[c] for c in claves}


# ---------------------------------------------------------------------------
# Consulta
# ---------------------------------------------------------------------------

SUPERADMIN_ANONIMO = ActorAuditoria(id=None, nombre="Superadministrador de la plataforma", email=None, rol=RolUsuario.SUPERADMIN)


def _inicio_del_dia(dia: date) -> datetime:
    # Zona horaria del servidor (la misma que usan las fechas de sesión)
    return datetime.combine(dia, time.min).astimezone()


def _actor(usuario: Usuario | None, solicitante: Usuario) -> ActorAuditoria | None:
    if usuario is None:
        return None
    if usuario.rol == RolUsuario.SUPERADMIN and solicitante.rol != RolUsuario.SUPERADMIN:
        return SUPERADMIN_ANONIMO
    return ActorAuditoria(
        id=usuario.id, nombre=f"{usuario.nombres} {usuario.apellidos}".strip(), email=usuario.email, rol=usuario.rol
    )


def listar(
    db: Session,
    solicitante: Usuario,
    page: int,
    page_size: int,
    *,
    desde: date | None = None,
    hasta: date | None = None,
    accion: AccionAuditoria | None = None,
    usuario_id: uuid.UUID | None = None,
    q: str | None = None,
    institucion_id: uuid.UUID | None = None,
    solo_plataforma: bool = False,
) -> Pagina[AuditoriaResponse]:
    actor = aliased(Usuario)
    filtros = []
    if solicitante.rol == RolUsuario.SUPERADMIN:
        if solo_plataforma:
            filtros.append(Auditoria.institucion_id.is_(None))
        elif institucion_id is not None:
            filtros.append(Auditoria.institucion_id == institucion_id)
    else:
        # El tenant sale del usuario en sesión; los filtros del cliente no lo amplían
        filtros.append(Auditoria.institucion_id == solicitante.institucion_id)

    if desde is not None:
        filtros.append(Auditoria.created_at >= _inicio_del_dia(desde))
    if hasta is not None:
        filtros.append(Auditoria.created_at < _inicio_del_dia(hasta + timedelta(days=1)))
    if accion is not None:
        filtros.append(Auditoria.accion == accion.value)
    if usuario_id is not None:
        filtros.append(Auditoria.usuario_id == usuario_id)
    if q:
        patron = f"%{q.strip()}%"
        filtros.append(or_(actor.email.ilike(patron), (actor.nombres + " " + actor.apellidos).ilike(patron)))
        if solicitante.rol != RolUsuario.SUPERADMIN:
            # Buscar por texto no debe permitir inferir datos del SUPERADMIN
            filtros.append(actor.rol != RolUsuario.SUPERADMIN)

    base = select(Auditoria).outerjoin(actor, actor.id == Auditoria.usuario_id).where(*filtros)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    filas = db.execute(
        select(Auditoria, actor, Institucion)
        .outerjoin(actor, actor.id == Auditoria.usuario_id)
        .outerjoin(Institucion, Institucion.id == Auditoria.institucion_id)
        .where(*filtros)
        .order_by(Auditoria.created_at.desc(), Auditoria.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = [
        AuditoriaResponse(
            id=evento.id,
            created_at=evento.created_at,
            accion=evento.accion,
            entidad_afectada=evento.entidad_afectada,
            entidad_id=evento.entidad_id,
            valores_anteriores=evento.valores_anteriores,
            valores_nuevos=evento.valores_nuevos,
            ip_address=evento.ip_address,
            user_agent=evento.user_agent,
            usuario=_actor(usuario, solicitante),
            institucion=InstitucionAuditoria(id=inst.id, nombre=inst.nombre) if inst else None,
        )
        for evento, usuario, inst in filas
    ]
    return Pagina[AuditoriaResponse](
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=math.ceil(total / page_size) if total else 0,
    )
