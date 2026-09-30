"""
Fase 15 · Flujo extremo a extremo con los 4 roles, solo a través de la API.

SUPERADMIN crea la institución y su administrador → cada usuario activa su cuenta
con el enlace de invitación (Fase 16) → ADMIN_INSTITUCION configura
políticas, estructura académica, usuarios, matrículas y horario → DOCENTE abre la
sesión y proyecta el QR → ESTUDIANTES marcan (QR) → DOCENTE registra una tardanza
y cierra → reportes → ESTUDIANTE justifica → ADMIN aprueba y regulariza →
reportes, paneles y auditoría reflejan todo → SUPERADMIN suspende la institución.
"""
import io
import uuid
from datetime import date

import pytest
from openpyxl import load_workbook
from sqlalchemy import select

from app.core.config import settings
from app.models import Auditoria
from tests.helpers import bearer, token, token_del_correo

API = "/api/v1"
CLAVE = "Clave-Segura-2026"


@pytest.fixture(autouse=True)
def media_temporal(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "MEDIA_ROOT", str(tmp_path / "media"))


def _ok(resp, esperado=200):
    assert resp.status_code == esperado, f"{resp.request.method} {resp.request.url} -> {resp.status_code}: {resp.text}"
    return resp.json() if resp.content and resp.headers.get("content-type", "").startswith("application/json") else resp


def _activar(client, correo, email):
    """El usuario abre el enlace de su invitación y define su contraseña."""
    [invitacion] = correo.para(email)
    _ok(client.post(f"{API}/auth/activar", json={"token": token_del_correo(invitacion), "password": CLAVE}))


def _login(client, email, password=CLAVE):
    resp = _ok(client.post(f"{API}/auth/login", json={"email": email, "password": password}))
    return bearer(resp["access_token"])


def test_ciclo_completo_de_asistencia_con_los_cuatro_roles(client, db, superadmin, correo):
    # --- SUPERADMIN: alta de la institución con su primer administrador ------
    su = bearer(token(client, "super@prueba.com"))
    inst = _ok(client.post(f"{API}/instituciones", json={
        "nombre": "Universidad E2E", "slug": "universidad-e2e",
        "admin_inicial": {"email": "admin@e2e.edu", "nombres": "Ada", "apellidos": "Admin"},
    }, headers=su), 201)
    assert inst["total_usuarios"] == 1

    # --- ADMIN: activa su cuenta; políticas, estructura, usuarios, vínculos ---
    _activar(client, correo, "admin@e2e.edu")
    adm = _login(client, "admin@e2e.edu")
    config = _ok(client.get(f"{API}/institucion/configuracion", headers=adm))
    _ok(client.put(f"{API}/institucion/configuracion", json=config | {"umbral_inasistencia": 25, "tolerancia_tardanza_minutos": 15}, headers=adm))

    carrera = _ok(client.post(f"{API}/carreras", json={"codigo": "SIS", "nombre": "Ingeniería de Sistemas"}, headers=adm), 201)
    periodo = _ok(client.post(f"{API}/periodos", json={"nombre": "2026-II", "fecha_inicio": "2026-08-01", "fecha_fin": "2026-12-20"}, headers=adm), 201)
    _ok(client.patch(f"{API}/periodos/{periodo['id']}/actual", headers=adm))
    curso = _ok(client.post(f"{API}/cursos", json={"carrera_id": carrera["id"], "codigo": "PRG1", "nombre": "Programación I", "creditos": 4}, headers=adm), 201)
    seccion = _ok(client.post(f"{API}/secciones", json={
        "curso_id": curso["id"], "periodo_id": periodo["id"], "codigo": "A", "capacidad_maxima": 30,
    }, headers=adm), 201)

    def nuevo_usuario(email, rol, nombres):
        return _ok(client.post(f"{API}/usuarios", json={
            "email": email, "nombres": nombres, "apellidos": "E2E", "rol": rol,
        }, headers=adm), 201)

    docente = nuevo_usuario("docente@e2e.edu", "DOCENTE", "Diego")
    alumnos = [nuevo_usuario(f"alumno{i}@e2e.edu", "ESTUDIANTE", n) for i, n in enumerate(["Ana", "Beto", "Carla"])]
    for usuario in (docente, *alumnos):
        _activar(client, correo, usuario["email"])
    _ok(client.post(f"{API}/secciones/{seccion['id']}/docentes", json={"docente_id": docente["id"], "es_titular": True}, headers=adm), 201)
    for alumno in alumnos:
        _ok(client.post(f"{API}/secciones/{seccion['id']}/matriculas", json={"estudiante_id": alumno["id"]}, headers=adm), 201)
    _ok(client.post(f"{API}/secciones/{seccion['id']}/horarios", json={
        # Otro día: la sesión de hoy no se vincula a él y la tolerancia corre desde la apertura
        "dia_semana": date.today().isoweekday() % 7 + 1, "hora_inicio": "08:00", "hora_fin": "10:00", "aula": "Lab 1",
    }, headers=adm), 201)

    resumen = _ok(client.get(f"{API}/institucion/resumen", headers=adm))
    assert (resumen["estudiantes_activos"], resumen["docentes_activos"], resumen["secciones"], resumen["matriculas"]) == (3, 1, 1, 3)

    # --- DOCENTE: ve su sección, abre la sesión y proyecta el QR -------------
    doc = _login(client, "docente@e2e.edu")
    mis_cursos = _ok(client.get(f"{API}/docentes/mis-cursos", headers=doc))
    assert [s["seccion"]["id"] for s in mis_cursos["secciones"]] == [seccion["id"]]
    sesion = _ok(client.post(f"{API}/secciones/{seccion['id']}/sesiones", headers=doc), 201)
    lista = _ok(client.get(f"{API}/sesiones/{sesion['id']}/asistencias", headers=doc))
    assert len(lista["asistencias"]) == 3  # precargados

    # --- ESTUDIANTES: Ana y Beto marcan con el QR; Carla no llega -------------
    tokens_alumnos = [_login(client, a["email"]) for a in alumnos]
    for headers in tokens_alumnos[:2]:
        qr = _ok(client.get(f"{API}/sesiones/{sesion['id']}/qr-token", headers=doc))
        marcado = _ok(client.post(f"{API}/asistencias/marcar-qr", json={"token": qr["token"]}, headers=headers))
        assert marcado["estado"] == "PRESENTE" and marcado["ya_registrado"] is False
    # Reintento de Ana: no duplica
    qr = _ok(client.get(f"{API}/sesiones/{sesion['id']}/qr-token", headers=doc))
    assert _ok(client.post(f"{API}/asistencias/marcar-qr", json={"token": qr["token"]}, headers=tokens_alumnos[0]))["ya_registrado"] is True

    # --- DOCENTE: corrige a Beto como tardanza y cierra -----------------------
    _ok(client.post(f"{API}/sesiones/{sesion['id']}/asistencias/manual", json={
        "estudiante_id": alumnos[1]["id"], "estado": "TARDANZA", "observaciones": "Llegó 20 min tarde",
    }, headers=doc))
    cerrada = _ok(client.patch(f"{API}/sesiones/{sesion['id']}/cerrar", headers=doc))
    assert cerrada["estado"] == "FINALIZADA"
    # Con la sesión cerrada, el QR ya no sirve y el docente no puede modificar
    assert client.post(f"{API}/asistencias/marcar-qr", json={"token": qr["token"]}, headers=tokens_alumnos[2]).status_code in (400, 409)
    assert client.post(f"{API}/sesiones/{sesion['id']}/asistencias/manual", json={
        "estudiante_id": alumnos[2]["id"], "estado": "PRESENTE"}, headers=doc).status_code == 409

    # --- Reportes tras la clase ------------------------------------------------
    sabana = _ok(client.get(f"{API}/reportes/secciones/{seccion['id']}/sabana", headers=doc))
    estados = {f["estudiante"]["nombres"]: f["estados"][0] for f in sabana["filas"]}
    assert estados == {"Ana": "PRESENTE", "Beto": "TARDANZA", "Carla": "AUSENTE"}
    riesgo = {f["estudiante"]["nombres"]: f["indicadores"]["en_riesgo"] for f in sabana["filas"]}
    assert riesgo == {"Ana": False, "Beto": False, "Carla": True}  # 100 % de inasistencia ≥ 25 %

    # --- ESTUDIANTE: Carla justifica con comprobante ---------------------------
    carla = tokens_alumnos[2]
    historial = _ok(client.get(f"{API}/estudiantes/mis-asistencias", headers=carla))
    registro = next(r for r in historial["items"] if r["sesion_id"] == sesion["id"])
    assert registro["estado"] == "AUSENTE" and registro["puede_justificar"] is True
    solicitud = _ok(client.post(
        f"{API}/asistencias/{registro['registro_id']}/justificar", data={"motivo": "Cita médica con constancia"},
        files={"archivo": ("constancia.pdf", b"%PDF-1.4\n%constancia\n", "application/pdf")}, headers=carla,
    ), 201)
    assert _ok(client.get(f"{API}/institucion/resumen", headers=adm))["justificaciones_pendientes"] == 1

    # --- ADMIN: revisa el comprobante, aprueba y regulariza a Beto -------------
    bandeja = _ok(client.get(f"{API}/justificaciones/pendientes", headers=adm))
    assert [j["id"] for j in bandeja["items"]] == [solicitud["id"]]
    documento = client.get(f"{API}/justificaciones/{solicitud['id']}/documento", headers=adm)
    assert documento.status_code == 200 and documento.content.startswith(b"%PDF")
    _ok(client.patch(f"{API}/justificaciones/{solicitud['id']}/resolver", json={"decision": "APROBADA"}, headers=adm))
    _ok(client.post(f"{API}/sesiones/{sesion['id']}/asistencias/manual", json={
        "estudiante_id": alumnos[1]["id"], "estado": "PRESENTE", "observaciones": "Constancia de transporte",
    }, headers=adm))

    # --- Reportes, paneles y Excel reflejan los cambios -----------------------
    sabana = _ok(client.get(f"{API}/reportes/secciones/{seccion['id']}/sabana", headers=adm))
    estados = {f["estudiante"]["nombres"]: f["estados"][0] for f in sabana["filas"]}
    assert estados == {"Ana": "PRESENTE", "Beto": "PRESENTE", "Carla": "JUSTIFICADO"}
    assert sabana["estudiantes_en_riesgo"] == 0

    kpis = _ok(client.get(f"{API}/reportes/institucion/kpis", headers=adm))
    assert kpis["sesiones_cerradas"] == 1 and kpis["matriculas_en_riesgo"] == 0
    assert kpis["indicadores"]["presentes"] == 2 and kpis["indicadores"]["justificados"] == 1

    mi_resumen = _ok(client.get(f"{API}/reportes/estudiante/{alumnos[2]['id']}/resumen", headers=carla))
    assert mi_resumen["cursos"][0]["indicadores"]["justificados"] == 1
    assert mi_resumen["cursos"][0]["indicadores"]["en_riesgo"] is False
    assert _ok(client.get(f"{API}/reportes/docente/secciones", headers=doc))["secciones"][0]["estudiantes_en_riesgo"] == 0

    excel = client.get(f"{API}/reportes/secciones/{seccion['id']}/exportar-excel", headers=doc)
    assert excel.status_code == 200
    hoja = load_workbook(io.BytesIO(excel.content)).active
    assert any("Carla" in str(c.value) for fila in hoja.iter_rows() for c in fila)

    # --- Auditoría: cada acción sensible quedó registrada ---------------------
    inst_id = uuid.UUID(inst["id"])
    acciones = set(db.scalars(select(Auditoria.accion).where(Auditoria.institucion_id == inst_id)))
    assert {
        "INSTITUCION_CREADA", "USUARIO_CREADO", "CONFIGURACION_ACTUALIZADA",
        "JUSTIFICACION_APROBADA", "ASISTENCIA_REGULARIZADA",
    } <= acciones
    visibles = _ok(client.get(f"{API}/auditoria", params={"accion": "ASISTENCIA_REGULARIZADA"}, headers=adm))
    assert visibles["items"][0]["valores_anteriores"]["estado"] == "TARDANZA"

    # --- SUPERADMIN: suspende la institución y nadie de ella puede operar ------
    _ok(client.patch(f"{API}/instituciones/{inst['id']}/status", json={"esta_activa": False}, headers=su))
    for headers in (adm, doc, carla):
        resp = client.get(f"{API}/auth/me", headers=headers)
        assert resp.status_code == 403 and resp.json()["detail"] == "Institución inactiva o suspendida"
    assert client.post(f"{API}/auth/login", json={"email": "docente@e2e.edu", "password": CLAVE}).status_code == 403
    assert "INSTITUCION_SUSPENDIDA" in set(db.scalars(select(Auditoria.accion).where(Auditoria.institucion_id == inst_id)))
