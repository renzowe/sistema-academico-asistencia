"""Pruebas de la Fase 14: bitácora de auditoría protegida."""
import uuid

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from app.main import app
from app.models import Auditoria, Institucion, Matricula, SeccionDocente
from app.models.enums import AccionAuditoria, EstadoAsistencia, EstadoSesion, RolUsuario
from app.services import audit_service
from tests.helpers import bearer, crear_usuario, token
from tests.test_justificaciones import _seccion, _sesion_con_registro

API = "/api/v1"
URL = f"{API}/auditoria"
NAVEGADOR = {"User-Agent": "Pruebas/1.0 (auditoria)"}


def _eventos(db, accion: AccionAuditoria) -> list[Auditoria]:
    return list(db.scalars(select(Auditoria).where(Auditoria.accion == accion.value).order_by(Auditoria.created_at)))


@pytest.fixture
def auth_admin(client, admin):
    return bearer(token(client, "admin@prueba.com"))


@pytest.fixture
def auth_super(client, superadmin):
    return bearer(token(client, "super@prueba.com"))


@pytest.fixture
def seccion(db, institucion, docente, estudiante):
    s = _seccion(db, institucion.id)
    db.add(SeccionDocente(institucion_id=institucion.id, seccion_id=s.id, docente_id=docente.id, es_titular=True))
    db.add(Matricula(institucion_id=institucion.id, seccion_id=s.id, estudiante_id=estudiante.id))
    db.flush()
    return s


# --- Asistencia modificada tras el cierre (criterio de aceptación) -----------

def test_regularizar_una_sesion_cerrada_queda_auditado(client, db, auth_admin, admin, seccion, docente, estudiante):
    registro = _sesion_con_registro(db, seccion, docente, estudiante, estado=EstadoAsistencia.AUSENTE)
    resp = client.post(
        f"{API}/sesiones/{registro.sesion_id}/asistencias/manual",
        json={"estudiante_id": str(estudiante.id), "estado": "PRESENTE", "observaciones": "Constancia de laboratorio"},
        headers=auth_admin | NAVEGADOR,
    )
    assert resp.status_code == 200, resp.text

    [evento] = _eventos(db, AccionAuditoria.ASISTENCIA_REGULARIZADA)
    assert evento.usuario_id == admin.id
    assert evento.institucion_id == seccion.institucion_id
    assert evento.entidad_afectada == "registro_asistencia" and evento.entidad_id == registro.id
    assert evento.valores_anteriores["estado"] == "AUSENTE"
    assert evento.valores_nuevos["estado"] == "PRESENTE"
    assert evento.valores_nuevos["metodo"] == "REGULARIZACION_ADMIN"
    assert evento.valores_nuevos["observaciones"] == "Constancia de laboratorio"
    assert evento.valores_nuevos["estudiante_id"] == str(estudiante.id)
    assert evento.valores_nuevos["estudiante"] == "Apellido, Nombre"
    assert evento.ip_address == "testclient"
    assert evento.user_agent == "Pruebas/1.0 (auditoria)"

    # El administrador lo ve en su bitácora, con el detalle del cambio
    datos = client.get(URL, params={"accion": "ASISTENCIA_REGULARIZADA"}, headers=auth_admin).json()
    assert datos["total"] == 1
    item = datos["items"][0]
    assert item["usuario"] == {
        "id": str(admin.id), "nombre": "Nombre Apellido", "email": "admin@prueba.com", "rol": "ADMIN_INSTITUCION",
    }
    assert item["institucion"]["nombre"] == "Instituto Prueba"
    assert item["valores_anteriores"]["estado"] == "AUSENTE"


def test_regularizar_sin_cambios_no_genera_evento(client, db, auth_admin, seccion, docente, estudiante):
    registro = _sesion_con_registro(db, seccion, docente, estudiante, estado=EstadoAsistencia.AUSENTE)
    url = f"{API}/sesiones/{registro.sesion_id}/asistencias/manual"
    marca = {"estudiante_id": str(estudiante.id), "estado": "PRESENTE"}
    client.post(url, json=marca, headers=auth_admin)
    client.post(url, json=marca, headers=auth_admin)  # repetir lo mismo no cambia nada
    assert len(_eventos(db, AccionAuditoria.ASISTENCIA_REGULARIZADA)) == 1


def test_marcado_con_la_sesion_abierta_no_se_audita(client, db, seccion, docente, estudiante):
    registro = _sesion_con_registro(db, seccion, docente, estudiante, estado_sesion=EstadoSesion.ABIERTA)
    headers = bearer(token(client, "docente@prueba.com"))
    resp = client.post(
        f"{API}/sesiones/{registro.sesion_id}/asistencias/manual",
        json={"estudiante_id": str(estudiante.id), "estado": "PRESENTE"}, headers=headers,
    )
    assert resp.status_code == 200
    assert _eventos(db, AccionAuditoria.ASISTENCIA_REGULARIZADA) == []


def test_dictamen_de_justificacion_queda_auditado(client, db, auth_admin, admin, seccion, docente, estudiante):
    registro = _sesion_con_registro(db, seccion, docente, estudiante)
    auth_est = bearer(token(client, "estudiante@prueba.com"))
    solicitud = client.post(
        f"{API}/asistencias/{registro.id}/justificar", data={"motivo": "Cita médica en el hospital"}, headers=auth_est
    ).json()
    resp = client.patch(
        f"{API}/justificaciones/{solicitud['id']}/resolver", json={"decision": "APROBADA"}, headers=auth_admin
    )
    assert resp.status_code == 200

    [evento] = _eventos(db, AccionAuditoria.JUSTIFICACION_APROBADA)
    assert evento.usuario_id == admin.id and evento.entidad_id == uuid.UUID(solicitud["id"])
    assert evento.valores_anteriores == {"estado": "PENDIENTE", "asistencia_id": str(registro.id), "estado_asistencia": "AUSENTE"}
    assert evento.valores_nuevos["estado"] == "APROBADA"
    assert evento.valores_nuevos["estado_asistencia"] == "JUSTIFICADO"
    assert evento.valores_nuevos["estudiante"] == "Apellido, Nombre"


# --- Instituciones y usuarios -------------------------------------------------

def test_alta_y_suspension_de_institucion(client, db, auth_super, superadmin):
    resp = client.post(f"{API}/instituciones", json={
        "nombre": "Universidad Auditada", "slug": "uni-auditada",
        "admin_inicial": {"email": "rosa@auditada.edu", "password": "Clave-Admin-1", "nombres": "Rosa", "apellidos": "Q"},
    }, headers=auth_super)
    assert resp.status_code == 201
    inst_id = uuid.UUID(resp.json()["id"])

    [creada] = _eventos(db, AccionAuditoria.INSTITUCION_CREADA)
    assert creada.institucion_id == inst_id and creada.usuario_id == superadmin.id
    assert creada.valores_nuevos["slug"] == "uni-auditada"
    [admin_inicial] = _eventos(db, AccionAuditoria.USUARIO_CREADO)
    assert admin_inicial.valores_nuevos["email"] == "rosa@auditada.edu"
    assert admin_inicial.valores_nuevos["rol"] == "ADMIN_INSTITUCION"
    assert "password" not in str(admin_inicial.valores_nuevos) and "hash" not in str(admin_inicial.valores_nuevos)

    client.patch(f"{API}/instituciones/{inst_id}/status", json={"esta_activa": False}, headers=auth_super)
    client.patch(f"{API}/instituciones/{inst_id}/status", json={"esta_activa": False}, headers=auth_super)  # sin cambio
    [suspendida] = _eventos(db, AccionAuditoria.INSTITUCION_SUSPENDIDA)
    assert suspendida.valores_anteriores["esta_activa"] is True and suspendida.valores_nuevos["esta_activa"] is False

    client.put(f"{API}/instituciones/{inst_id}", json={"nombre": "Universidad Renombrada", "slug": "uni-auditada"}, headers=auth_super)
    [editada] = _eventos(db, AccionAuditoria.INSTITUCION_ACTUALIZADA)
    assert editada.valores_anteriores == {"nombre": "Universidad Auditada"}
    assert editada.valores_nuevos == {"nombre": "Universidad Renombrada"}


def test_gestion_de_usuarios_del_admin(client, db, auth_admin, admin, institucion):
    creado = client.post(f"{API}/usuarios", json={
        "email": "nuevo@prueba.com", "nombres": "Nuevo", "apellidos": "Docente", "rol": "DOCENTE",
    }, headers=auth_admin).json()
    ruta = f"{API}/usuarios/{creado['id']}"
    client.post(f"{ruta}/invitacion", headers=auth_admin)
    client.patch(f"{ruta}/status", json={"esta_activo": False}, headers=auth_admin)
    client.put(ruta, json={"email": "nuevo@prueba.com", "nombres": "Nuevo", "apellidos": "Docente Editado"}, headers=auth_admin)

    acciones = [e.accion for e in db.scalars(select(Auditoria).where(Auditoria.entidad_id == uuid.UUID(creado["id"])).order_by(Auditoria.created_at))]
    assert acciones == [
        "USUARIO_CREADO", "INVITACION_ENVIADA", "INVITACION_REENVIADA", "USUARIO_DESACTIVADO", "USUARIO_ACTUALIZADO",
    ]
    [reenvio] = _eventos(db, AccionAuditoria.INVITACION_REENVIADA)
    assert reenvio.usuario_id == admin.id and reenvio.institucion_id == institucion.id
    assert reenvio.valores_nuevos["email"] == "nuevo@prueba.com"
    # En la bitácora nunca quedan tokens ni contraseñas
    assert "token" not in str(reenvio.valores_nuevos).lower()
    [editado] = _eventos(db, AccionAuditoria.USUARIO_ACTUALIZADO)
    assert editado.valores_anteriores == {"apellidos": "Docente"}
    assert editado.valores_nuevos == {"apellidos": "Docente Editado"}


def test_cambio_de_configuracion_institucional(client, db, auth_admin):
    config = client.get(f"{API}/institucion/configuracion", headers=auth_admin).json()
    client.put(f"{API}/institucion/configuracion", json=config | {"umbral_inasistencia": 20}, headers=auth_admin)
    [evento] = _eventos(db, AccionAuditoria.CONFIGURACION_ACTUALIZADA)
    assert evento.valores_anteriores == {"umbral_inasistencia": 30}
    assert evento.valores_nuevos == {"umbral_inasistencia": 20}


def test_acceso_del_superadmin_queda_registrado(client, db, superadmin):
    token(client, "super@prueba.com")
    [evento] = _eventos(db, AccionAuditoria.LOGIN_SUPERADMIN)
    assert evento.usuario_id == superadmin.id and evento.institucion_id is None


def test_login_de_otros_roles_no_se_registra(client, db, admin):
    token(client, "admin@prueba.com")
    assert db.scalar(select(func.count(Auditoria.id))) == 0


# --- Consulta restringida por rol y tenant ------------------------------------

@pytest.mark.parametrize("email", ["docente@prueba.com", "estudiante@prueba.com"])
def test_docentes_y_estudiantes_no_consultan(client, docente, estudiante, email):
    assert client.get(URL, headers=bearer(token(client, email))).status_code == 403


def test_sin_autenticacion(client):
    assert client.get(URL).status_code == 401


def test_admin_solo_ve_su_institucion(client, db, auth_admin, auth_super, admin, institucion, superadmin):
    otra = Institucion(nombre="Otra", slug="otra")
    db.add(otra)
    db.flush()
    admin_otra = crear_usuario(db, "admin@otra.com", RolUsuario.ADMIN_INSTITUCION, otra.id)
    audit_service.registrar(db, AccionAuditoria.USUARIO_CREADO, entidad="usuario", institucion_id=otra.id, actor=admin_otra)
    audit_service.registrar(db, AccionAuditoria.USUARIO_CREADO, entidad="usuario", institucion_id=institucion.id, actor=admin)
    # Acción del SUPERADMIN sobre la institución del admin
    audit_service.registrar(db, AccionAuditoria.INSTITUCION_REACTIVADA, entidad="institucion", institucion_id=institucion.id, actor=superadmin)

    propios = client.get(URL, headers=auth_admin).json()
    assert propios["total"] == 2
    assert {i["institucion"]["id"] for i in propios["items"]} == {str(institucion.id)}
    # El SUPERADMIN aparece anonimizado para el administrador institucional
    actor_super = next(i["usuario"] for i in propios["items"] if i["accion"] == "INSTITUCION_REACTIVADA")
    assert actor_super == {"id": None, "nombre": "Superadministrador de la plataforma", "email": None, "rol": "SUPERADMIN"}
    # Pedir otra institución por parámetro no amplía su alcance
    assert client.get(URL, params={"institucion_id": str(otra.id)}, headers=auth_admin).json()["total"] == 2
    # Buscar por el correo del SUPERADMIN no revela sus eventos
    assert client.get(URL, params={"q": "super@"}, headers=auth_admin).json()["total"] == 0

    # El SUPERADMIN ve todo (incluido su propio login) y puede filtrar
    todo = client.get(URL, headers=auth_super).json()
    assert todo["total"] == 4
    assert client.get(URL, params={"institucion_id": str(otra.id)}, headers=auth_super).json()["total"] == 1
    plataforma = client.get(URL, params={"solo_plataforma": True}, headers=auth_super).json()
    assert [i["accion"] for i in plataforma["items"]] == ["LOGIN_SUPERADMIN"]
    visto_por_super = next(i["usuario"] for i in todo["items"] if i["accion"] == "INSTITUCION_REACTIVADA")
    assert visto_por_super["email"] == "super@prueba.com"


def test_filtros_y_paginacion(client, db, auth_admin, admin, docente, institucion):
    for _ in range(3):
        audit_service.registrar(db, AccionAuditoria.USUARIO_CREADO, entidad="usuario", institucion_id=institucion.id, actor=admin)
    audit_service.registrar(db, AccionAuditoria.ASISTENCIA_REGULARIZADA, entidad="registro_asistencia", institucion_id=institucion.id, actor=docente)

    pagina = client.get(URL, params={"page_size": 2}, headers=auth_admin).json()
    assert pagina["total"] == 4 and pagina["pages"] == 2 and len(pagina["items"]) == 2
    # Orden: más reciente primero
    assert pagina["items"][0]["accion"] == "ASISTENCIA_REGULARIZADA"
    assert client.get(URL, params={"accion": "USUARIO_CREADO"}, headers=auth_admin).json()["total"] == 3
    assert client.get(URL, params={"usuario_id": str(docente.id)}, headers=auth_admin).json()["total"] == 1
    assert client.get(URL, params={"q": "docente@"}, headers=auth_admin).json()["total"] == 1

    hoy = client.get(URL, headers=auth_admin).json()["items"][0]["created_at"][:10]
    assert client.get(URL, params={"desde": hoy, "hasta": hoy}, headers=auth_admin).json()["total"] == 4
    assert client.get(URL, params={"desde": "2020-01-01", "hasta": "2020-01-31"}, headers=auth_admin).json()["total"] == 0
    resp = client.get(URL, params={"desde": "2026-02-01", "hasta": "2026-01-01"}, headers=auth_admin)
    assert resp.status_code == 400
    assert client.get(URL, params={"accion": "BORRAR_TODO"}, headers=auth_admin).status_code == 422


# --- Protección contra modificación (criterio de aceptación) ----------------

def test_la_api_no_expone_edicion_ni_borrado_de_auditoria():
    rutas = {ruta: set(ops) for ruta, ops in app.openapi()["paths"].items() if "auditoria" in ruta}
    assert rutas == {"/api/v1/auditoria": {"get"}}


def test_metodos_de_escritura_rechazados(client, db, auth_super, institucion, admin):
    evento = audit_service.registrar(db, AccionAuditoria.USUARIO_CREADO, entidad="usuario", institucion_id=institucion.id, actor=admin)
    for metodo in ("post", "put", "patch", "delete"):
        assert getattr(client, metodo)(URL, headers=auth_super).status_code == 405
        assert client.request(metodo.upper(), f"{URL}/{evento.id}", headers=auth_super).status_code in (404, 405)


@pytest.mark.parametrize("sentencia", [
    "UPDATE auditoria SET accion = 'OTRA'",
    "DELETE FROM auditoria",
    "TRUNCATE auditoria",
])
def test_la_base_de_datos_rechaza_modificaciones(db, institucion, admin, sentencia):
    audit_service.registrar(db, AccionAuditoria.USUARIO_CREADO, entidad="usuario", institucion_id=institucion.id, actor=admin)
    with pytest.raises(DBAPIError, match="solo inserción"):
        with db.begin_nested():
            db.execute(text(sentencia))
    assert db.scalar(select(func.count(Auditoria.id))) == 1
