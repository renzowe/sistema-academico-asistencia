"""
Sesiones de clase y registro manual de asistencia (Fase 9).

Reglas de acceso (sobre el tenant del usuario en sesión):
- DOCENTE: solo en secciones donde está asignado; marca mientras la sesión está ABIERTA.
- ADMIN_INSTITUCION: cualquier sección de su institución; además puede regularizar
  una sesión FINALIZADA (el cambio queda con método REGULARIZACION_ADMIN).
"""
import secrets
import uuid
from collections.abc import Iterable
from datetime import date, datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import ConflictError, NotFoundError
from app.models import Horario, Matricula, RegistroAsistencia, Seccion, SesionClase, Usuario
from app.models.enums import (
    AccionAuditoria,
    EstadoAsistencia,
    EstadoMatricula,
    EstadoSesion,
    MetodoAsistencia,
    ModoGeo,
    RolUsuario,
)
from app.services.institucion_service import configuracion_de
from app.schemas.asistencia import (
    AsistenciaItem,
    ListaAsistencia,
    MarcaAsistencia,
    ResumenAsistencia,
    SesionCreate,
    SesionResponse,
)
from app.schemas.vinculos import UsuarioResumen
from app.services import audit_service, seccion_service
from app.services.tenant_crud import guardar
from app.services.vinculo_service import docente_asignado

SESION_NO_ENCONTRADA = "Sesión de clase no encontrada"


# ---------------------------------------------------------------------------
# Cálculo del resumen (función pura, probada de forma unitaria)
# ---------------------------------------------------------------------------

def resumir(registros: Iterable[tuple[EstadoAsistencia, bool]]) -> ResumenAsistencia:
    """
    Resume una sesión a partir de pares (estado, fue_marcado). Un registro
    precargado y no marcado cuenta como ausente y además como "sin marcar".
    """
    resumen = ResumenAsistencia()
    for estado, marcado in registros:
        resumen.total += 1
        if estado == EstadoAsistencia.PRESENTE:
            resumen.presentes += 1
        elif estado == EstadoAsistencia.TARDANZA:
            resumen.tardanzas += 1
        elif estado == EstadoAsistencia.JUSTIFICADO:
            resumen.justificados += 1
        else:
            resumen.ausentes += 1
            if not marcado:
                resumen.sin_marcar += 1
    return resumen


def _resumenes(db: Session, sesion_ids: list[uuid.UUID]) -> dict[uuid.UUID, ResumenAsistencia]:
    pares: dict[uuid.UUID, list[tuple[EstadoAsistencia, bool]]] = {}
    if sesion_ids:
        for sesion_id, estado, marcado in db.execute(
            select(
                RegistroAsistencia.sesion_id,
                RegistroAsistencia.estado,
                RegistroAsistencia.fecha_hora_marcado.is_not(None),
            ).where(RegistroAsistencia.sesion_id.in_(sesion_ids))
        ):
            pares.setdefault(sesion_id, []).append((estado, marcado))
    return {sid: resumir(pares.get(sid, [])) for sid in sesion_ids}


def _respuesta(db: Session, sesion: SesionClase) -> SesionResponse:
    respuesta = SesionResponse.model_validate(sesion)
    respuesta.resumen = _resumenes(db, [sesion.id])[sesion.id]
    return respuesta


# ---------------------------------------------------------------------------
# Acceso
# ---------------------------------------------------------------------------

def seccion_accesible(db: Session, usuario: Usuario, seccion_id: uuid.UUID) -> Seccion:
    """Sección del tenant del usuario; el docente debe estar asignado (si no, 404)."""
    seccion = seccion_service.obtener_entidad(db, usuario.institucion_id, seccion_id)
    if usuario.rol == RolUsuario.DOCENTE and not docente_asignado(db, seccion.id, usuario.id):
        raise NotFoundError(seccion_service.NO_ENCONTRADA)
    return seccion


def _sesion_accesible(
    db: Session, usuario: Usuario, sesion_id: uuid.UUID, bloquear: bool = False
) -> SesionClase:
    consulta = select(SesionClase).where(
        SesionClase.id == sesion_id, SesionClase.institucion_id == usuario.institucion_id
    )
    if bloquear:
        # Serializa marcado y cierre concurrentes sobre la misma sesión
        consulta = consulta.with_for_update()
    sesion = db.scalar(consulta)
    if sesion is None:
        raise NotFoundError(SESION_NO_ENCONTRADA)
    if usuario.rol == RolUsuario.DOCENTE and not docente_asignado(db, sesion.seccion_id, usuario.id):
        raise NotFoundError(SESION_NO_ENCONTRADA)
    return sesion


# ---------------------------------------------------------------------------
# Sesiones
# ---------------------------------------------------------------------------

def _horario_de_hoy(db: Session, seccion_id: uuid.UUID, ahora: datetime) -> Horario | None:
    """Bloque de la sección para hoy: el que contiene la hora actual o, si no, el primero del día."""
    bloques = list(
        db.scalars(
            select(Horario)
            .where(Horario.seccion_id == seccion_id, Horario.dia_semana == ahora.isoweekday())
            .order_by(Horario.hora_inicio)
        )
    )
    hora = ahora.time()
    return next((b for b in bloques if b.hora_inicio <= hora <= b.hora_fin), bloques[0] if bloques else None)


def _geocerca(
    db: Session, institucion_id: uuid.UUID, horario: Horario | None, datos: SesionCreate
) -> tuple[ModoGeo, float | None, float | None, int | None]:
    """
    Resuelve la geocerca de la sesión: lo indicado al abrir, y si no, el bloque
    horario (coordenadas/radio) y la configuración de la institución (modo/radio).
    """
    configuracion = configuracion_de(db, institucion_id)
    modo = datos.modo_geo or ModoGeo(configuracion.modo_geo_por_defecto)
    if modo == ModoGeo.DESACTIVADO:
        return modo, None, None, None

    latitud, longitud = datos.latitud_aula, datos.longitud_aula
    if latitud is None and horario is not None and horario.latitud is not None:
        latitud, longitud = horario.latitud, horario.longitud
    radio = (
        datos.radio_permitido_metros
        or (horario.radio_metros if horario else None)
        or configuracion.radio_geo_por_defecto_metros
    )
    if latitud is None or longitud is None:
        raise ConflictError(
            "Para usar geolocalización indique las coordenadas del aula o regístrelas en el horario de la sección"
        )
    return modo, latitud, longitud, radio


def abrir(
    db: Session, usuario: Usuario, seccion_id: uuid.UUID, datos: SesionCreate | None = None
) -> SesionResponse:
    """Abre la sesión y precarga como AUSENTE (sin marcar) a los estudiantes matriculados."""
    datos = datos or SesionCreate()
    horario_id = datos.horario_id
    seccion = seccion_accesible(db, usuario, seccion_id)
    if db.scalar(
        select(SesionClase.id).where(
            SesionClase.seccion_id == seccion.id, SesionClase.estado == EstadoSesion.ABIERTA
        )
    ):
        raise ConflictError("La sección ya tiene una sesión abierta; ciérrela antes de abrir otra")

    ahora = datetime.now()
    if horario_id is not None:
        horario = db.scalar(select(Horario).where(Horario.id == horario_id, Horario.seccion_id == seccion.id))
        if horario is None:
            raise NotFoundError("Horario no encontrado en esta sección")
    else:
        horario = _horario_de_hoy(db, seccion.id, ahora)
    modo_geo, latitud_aula, longitud_aula, radio = _geocerca(db, seccion.institucion_id, horario, datos)

    sesion = SesionClase(
        institucion_id=seccion.institucion_id,
        seccion_id=seccion.id,
        abierta_por_id=usuario.id,
        horario_id=horario.id if horario else None,
        fecha=date.today(),
        # Hora real (no now() de la transacción) para un orden fiable del historial
        hora_apertura=datetime.now(timezone.utc),
        clave_qr_rotativa=secrets.token_hex(32),
        modo_geo=modo_geo,
        latitud_aula=latitud_aula,
        longitud_aula=longitud_aula,
        radio_permitido_metros=radio,
    )
    db.add(sesion)
    guardar(db, "La sección ya tiene una sesión abierta")

    estudiantes = db.scalars(
        select(Matricula.estudiante_id).where(
            Matricula.seccion_id == seccion.id, Matricula.estado == EstadoMatricula.MATRICULADO
        )
    ).all()
    db.add_all(
        RegistroAsistencia(
            institucion_id=seccion.institucion_id,
            sesion_id=sesion.id,
            estudiante_id=estudiante_id,
            estado=EstadoAsistencia.AUSENTE,
        )
        for estudiante_id in estudiantes
    )
    guardar(db, "No se pudo precargar la lista de asistencia")
    db.refresh(sesion)
    return _respuesta(db, sesion)


def listar(
    db: Session, usuario: Usuario, seccion_id: uuid.UUID, estado: EstadoSesion | None = None
) -> list[SesionResponse]:
    seccion = seccion_accesible(db, usuario, seccion_id)
    consulta = select(SesionClase).where(SesionClase.seccion_id == seccion.id)
    if estado is not None:
        consulta = consulta.where(SesionClase.estado == estado)
    sesiones = list(db.scalars(consulta.order_by(SesionClase.hora_apertura.desc())))
    resumenes = _resumenes(db, [s.id for s in sesiones])
    respuestas = []
    for s in sesiones:
        r = SesionResponse.model_validate(s)
        r.resumen = resumenes[s.id]
        respuestas.append(r)
    return respuestas


def obtener(db: Session, usuario: Usuario, sesion_id: uuid.UUID) -> SesionResponse:
    return _respuesta(db, _sesion_accesible(db, usuario, sesion_id))


def cerrar(db: Session, usuario: Usuario, sesion_id: uuid.UUID) -> SesionResponse:
    """Finaliza la sesión: los estados quedan fijados (los no marcados, como AUSENTE)."""
    sesion = _sesion_accesible(db, usuario, sesion_id, bloquear=True)
    if sesion.estado != EstadoSesion.ABIERTA:
        raise ConflictError("La sesión ya no está abierta")
    sesion.estado = EstadoSesion.FINALIZADA
    sesion.hora_cierre = datetime.now(timezone.utc)
    sesion.clave_qr_rotativa = None  # invalida todos los códigos QR emitidos
    guardar(db, "No se pudo cerrar la sesión")
    db.refresh(sesion)
    return _respuesta(db, sesion)


# ---------------------------------------------------------------------------
# Asistencias
# ---------------------------------------------------------------------------

def lista(db: Session, usuario: Usuario, sesion_id: uuid.UUID) -> ListaAsistencia:
    """Estudiantes matriculados en la sección con su estado en la sesión."""
    sesion = _sesion_accesible(db, usuario, sesion_id)
    filas = db.execute(
        select(Usuario, RegistroAsistencia)
        .join(Matricula, Matricula.estudiante_id == Usuario.id)
        .outerjoin(
            RegistroAsistencia,
            (RegistroAsistencia.estudiante_id == Usuario.id) & (RegistroAsistencia.sesion_id == sesion.id),
        )
        .where(Matricula.seccion_id == sesion.seccion_id, Matricula.estado == EstadoMatricula.MATRICULADO)
        .order_by(Usuario.apellidos, Usuario.nombres)
    ).all()
    asistencias = [
        AsistenciaItem(
            estudiante=UsuarioResumen.model_validate(estudiante),
            registro_id=registro.id if registro else None,
            estado=registro.estado if registro else None,
            metodo=registro.metodo if registro else None,
            fecha_hora_marcado=registro.fecha_hora_marcado if registro else None,
            observaciones=registro.observaciones if registro else None,
            distancia_metros_calculada=registro.distancia_metros_calculada if registro else None,
            es_valido_geo=registro.es_valido_geo if registro else None,
        )
        for estudiante, registro in filas
    ]
    return ListaAsistencia(sesion=_respuesta(db, sesion), asistencias=asistencias)


def marcar(
    db: Session, usuario: Usuario, sesion_id: uuid.UUID, marcas: list[MarcaAsistencia]
) -> ListaAsistencia:
    """
    Registra o actualiza la asistencia de uno o varios estudiantes (todo o nada).
    Con la sesión FINALIZADA solo el administrador puede regularizar.
    """
    sesion = _sesion_accesible(db, usuario, sesion_id, bloquear=True)
    es_admin = usuario.rol == RolUsuario.ADMIN_INSTITUCION
    if sesion.estado == EstadoSesion.CANCELADA:
        raise ConflictError("La sesión fue cancelada")
    if sesion.estado == EstadoSesion.FINALIZADA and not es_admin:
        raise ConflictError("La sesión está cerrada; la asistencia ya no puede modificarse")

    ids = [m.estudiante_id for m in marcas]
    matriculados = set(
        db.scalars(
            select(Matricula.estudiante_id).where(
                Matricula.seccion_id == sesion.seccion_id,
                Matricula.estado == EstadoMatricula.MATRICULADO,
                Matricula.estudiante_id.in_(ids),
            )
        )
    )
    ajenos = [str(i) for i in ids if i not in matriculados]
    if ajenos:
        raise ConflictError(f"Estudiante(s) no matriculado(s) en esta sección: {', '.join(ajenos)}")

    justificados = set(
        db.scalars(
            select(RegistroAsistencia.estudiante_id).where(
                RegistroAsistencia.sesion_id == sesion.id,
                RegistroAsistencia.estudiante_id.in_(ids),
                RegistroAsistencia.estado == EstadoAsistencia.JUSTIFICADO,
            )
        )
    )
    if justificados:
        # Provienen de una justificación aprobada (Fase 12): cambiarlos rompería la consistencia
        raise ConflictError("Hay asistencias con justificación aprobada; no pueden modificarse")

    regulariza = sesion.estado == EstadoSesion.FINALIZADA
    anteriores = _instantaneas(db, sesion.id, ids) if regulariza else {}
    metodo = MetodoAsistencia.REGULARIZACION_ADMIN if es_admin else MetodoAsistencia.MANUAL_DOCENTE
    ahora = func.now()
    valores = [
        {
            "institucion_id": sesion.institucion_id,
            "sesion_id": sesion.id,
            "estudiante_id": m.estudiante_id,
            "estado": EstadoAsistencia(m.estado),
            "metodo": metodo,
            "fecha_hora_marcado": ahora,
            "marcado_por_id": usuario.id,
            "observaciones": m.observaciones,
            # El marcado manual reemplaza al escaneo previo: su ubicación deja de aplicar
            "latitud_marcado": None,
            "longitud_marcado": None,
            "precision_marcado_metros": None,
            "distancia_metros_calculada": None,
            "es_valido_geo": None,
        }
        for m in marcas
    ]
    # Upsert atómico: evita duplicados aunque dos marcados lleguen a la vez
    sentencia = insert(RegistroAsistencia).values(valores)
    db.execute(
        sentencia.on_conflict_do_update(
            constraint="uq_asistencia_sesion_estudiante",
            set_={
                "estado": sentencia.excluded.estado,
                "metodo": sentencia.excluded.metodo,
                "fecha_hora_marcado": sentencia.excluded.fecha_hora_marcado,
                "marcado_por_id": sentencia.excluded.marcado_por_id,
                "observaciones": sentencia.excluded.observaciones,
                "latitud_marcado": sentencia.excluded.latitud_marcado,
                "longitud_marcado": sentencia.excluded.longitud_marcado,
                "precision_marcado_metros": sentencia.excluded.precision_marcado_metros,
                "distancia_metros_calculada": sentencia.excluded.distancia_metros_calculada,
                "es_valido_geo": sentencia.excluded.es_valido_geo,
                "updated_at": func.now(),
            },
        )
    )
    guardar(db, "No se pudo registrar la asistencia")
    db.expire_all()
    if regulariza:
        _auditar_regularizacion(db, usuario, sesion, ids, anteriores)
    return lista(db, usuario, sesion.id)


def _instantaneas(db: Session, sesion_id: uuid.UUID, estudiante_ids: list[uuid.UUID]) -> dict[uuid.UUID, tuple]:
    """(id del registro, valores auditables) por estudiante, para una sesión."""
    filas = db.scalars(
        select(RegistroAsistencia).where(
            RegistroAsistencia.sesion_id == sesion_id, RegistroAsistencia.estudiante_id.in_(estudiante_ids)
        )
    )
    return {
        r.estudiante_id: (
            r.id,
            {"estado": r.estado, "metodo": r.metodo, "observaciones": r.observaciones, "marcado_por_id": r.marcado_por_id},
        )
        for r in filas
    }


def _auditar_regularizacion(
    db: Session, usuario: Usuario, sesion: SesionClase, ids: list[uuid.UUID], anteriores: dict[uuid.UUID, tuple]
) -> None:
    """Un evento por registro modificado en una sesión ya cerrada, con sus valores anteriores."""
    nombres = {
        id_: nombre
        for id_, nombre in db.execute(
            select(Usuario.id, Usuario.apellidos + ", " + Usuario.nombres).where(Usuario.id.in_(ids))
        ).all()
    }
    for estudiante_id, (registro_id, nuevos) in _instantaneas(db, sesion.id, ids).items():
        _, previos = anteriores.get(estudiante_id, (None, None))
        if previos == nuevos:
            continue
        contexto = {
            "sesion_id": sesion.id,
            "fecha": sesion.fecha,
            "estudiante_id": estudiante_id,
            "estudiante": nombres.get(estudiante_id),
        }
        audit_service.registrar(
            db, AccionAuditoria.ASISTENCIA_REGULARIZADA, entidad="registro_asistencia", entidad_id=registro_id,
            institucion_id=sesion.institucion_id, actor=usuario,
            antes={**contexto, **previos} if previos else None,
            despues={**contexto, **nuevos},
        )
