"""
Fase 15 · Certificación de aislamiento multi-tenant.

Se crean dos instituciones completas (Alfa y Beta) con usuarios, estructura
académica, sesiones, asistencias y justificaciones. Con los tokens de cada rol
de una institución se intenta leer, modificar y borrar, endpoint por endpoint,
los recursos de la otra. Criterios:

1. Todo intento sobre un recurso ajeno responde 403 o 404.
2. Los datos de la institución atacada quedan idénticos (instantánea de todas
   las tablas con institucion_id, incluida la auditoría).
3. Ningún listado devuelve identificadores ni datos de la otra institución.
4. La matriz cubre TODAS las rutas con parámetros de la API: si se agrega un
   endpoint nuevo sin incluirlo aquí, la prueba de cobertura falla.

Se ejecuta en ambos sentidos (Beta ataca a Alfa y Alfa ataca a Beta).
"""
import json
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone

import pytest
from sqlalchemy import select, text

from app.core.config import settings
from app.db.base_class import Base
from app.main import app
from app.models import (
    Carrera,
    Curso,
    Horario,
    Institucion,
    Matricula,
    PeriodoAcademico,
    RegistroAsistencia,
    Seccion,
    SeccionDocente,
    SesionClase,
)
from app.models.enums import EstadoAsistencia, EstadoSesion, RolUsuario
from tests.helpers import bearer, crear_usuario, token

API = "/api/v1"
PDF = b"%PDF-1.4\n% comprobante\n"
PERMITIDOS = {403, 404}


@dataclass
class Tenant:
    nombre: str
    ids: dict[str, uuid.UUID] = field(default_factory=dict)
    tokens: dict[str, dict[str, str]] = field(default_factory=dict)
    emails: list[str] = field(default_factory=list)


@pytest.fixture(autouse=True)
def media_temporal(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "MEDIA_ROOT", str(tmp_path / "media"))


def _poblar(db, client, nombre: str) -> Tenant:
    """Institución completa: 3 roles, estructura, sesión cerrada con justificación y sesión abierta."""
    t = Tenant(nombre)
    clave = nombre.lower()
    inst = Institucion(nombre=f"Instituto {nombre}", slug=f"instituto-{clave}")
    db.add(inst)
    db.flush()
    usuarios = {
        rol: crear_usuario(db, f"{rol.value.lower()}@{clave}.edu", rol, inst.id)
        for rol in (RolUsuario.ADMIN_INSTITUCION, RolUsuario.DOCENTE, RolUsuario.ESTUDIANTE)
    }
    for u in usuarios.values():
        u.nombres, u.apellidos = f"Nombre{nombre}", f"Apellido{nombre}"
    carrera = Carrera(institucion_id=inst.id, codigo=f"CAR-{clave}", nombre=f"Carrera {nombre}")
    periodo = PeriodoAcademico(
        institucion_id=inst.id, nombre=f"Periodo {nombre}", es_actual=True,
        fecha_inicio=date(2026, 1, 1), fecha_fin=date(2026, 12, 31),
    )
    db.add_all([carrera, periodo])
    db.flush()
    curso = Curso(institucion_id=inst.id, carrera_id=carrera.id, codigo=f"CUR-{clave}", nombre=f"Curso {nombre}")
    db.add(curso)
    db.flush()
    seccion = Seccion(institucion_id=inst.id, curso_id=curso.id, periodo_id=periodo.id, codigo=f"SEC-{clave}", capacidad_maxima=30)
    db.add(seccion)
    db.flush()
    docente, estudiante = usuarios[RolUsuario.DOCENTE], usuarios[RolUsuario.ESTUDIANTE]
    db.add(SeccionDocente(institucion_id=inst.id, seccion_id=seccion.id, docente_id=docente.id, es_titular=True))
    matricula = Matricula(institucion_id=inst.id, seccion_id=seccion.id, estudiante_id=estudiante.id)
    horario = Horario(
        institucion_id=inst.id, seccion_id=seccion.id, dia_semana=date.today().isoweekday(),
        hora_inicio=datetime(2026, 1, 1, 8).time(), hora_fin=datetime(2026, 1, 1, 10).time(), aula=f"Aula {nombre}",
    )
    ahora = datetime.now(timezone.utc)
    cerrada = SesionClase(
        institucion_id=inst.id, seccion_id=seccion.id, abierta_por_id=docente.id, fecha=date.today(),
        estado=EstadoSesion.FINALIZADA, hora_apertura=ahora, hora_cierre=ahora,
    )
    db.add_all([matricula, horario, cerrada])
    db.flush()
    registro = RegistroAsistencia(
        institucion_id=inst.id, sesion_id=cerrada.id, estudiante_id=estudiante.id,
        estado=EstadoAsistencia.AUSENTE, fecha_hora_marcado=ahora,
    )
    db.add(registro)
    db.flush()

    t.tokens = {
        "admin": bearer(token(client, usuarios[RolUsuario.ADMIN_INSTITUCION].email)),
        "docente": bearer(token(client, docente.email)),
        "estudiante": bearer(token(client, estudiante.email)),
    }
    # Justificación con comprobante y sesión abierta, creadas por sus dueños vía API
    justificacion = client.post(
        f"{API}/asistencias/{registro.id}/justificar", data={"motivo": f"Motivo privado de {nombre}"},
        files={"archivo": ("c.pdf", PDF, "application/pdf")}, headers=t.tokens["estudiante"],
    )
    assert justificacion.status_code == 201, justificacion.text
    abierta = client.post(f"{API}/secciones/{seccion.id}/sesiones", headers=t.tokens["docente"])
    assert abierta.status_code == 201, abierta.text
    qr = client.get(f"{API}/sesiones/{abierta.json()['id']}/qr-token", headers=t.tokens["docente"])

    t.ids = {
        "institucion_id": inst.id,
        "admin_id": usuarios[RolUsuario.ADMIN_INSTITUCION].id,
        "usuario_id": estudiante.id,
        "estudiante_id": estudiante.id,
        "docente_id": docente.id,
        "carrera_id": carrera.id,
        "periodo_id": periodo.id,
        "curso_id": curso.id,
        "seccion_id": seccion.id,
        "matricula_id": matricula.id,
        "horario_id": horario.id,
        "sesion_id": uuid.UUID(abierta.json()["id"]),
        "sesion_cerrada_id": cerrada.id,
        "asistencia_id": registro.id,
        "justificacion_id": uuid.UUID(justificacion.json()["id"]),
    }
    t.ids["qr_token"] = qr.json()["token"]  # type: ignore[assignment]
    t.emails = [u.email for u in usuarios.values()]
    return t


@pytest.fixture
def tenants(db, client) -> dict[str, Tenant]:
    return {"alfa": _poblar(db, client, "Alfa"), "beta": _poblar(db, client, "Beta")}


def _instantanea(db, institucion_id: uuid.UUID) -> str:
    """Todas las filas de la institución en todas las tablas con institucion_id (+ su propia fila)."""
    partes = []
    for tabla in Base.metadata.sorted_tables:
        if "institucion_id" in tabla.c:
            filas = db.execute(select(tabla).where(tabla.c.institucion_id == institucion_id).order_by(*tabla.primary_key)).all()
            partes.append((tabla.name, [tuple(map(str, f)) for f in filas]))
    partes.append(("institucion", [tuple(map(str, db.execute(select(Institucion.__table__).where(Institucion.id == institucion_id)).one()))]))
    return json.dumps(partes)


# ---------------------------------------------------------------------------
# Matriz: cada ruta con parámetros × método, con un cuerpo VÁLIDO (un 422 por
# validación podría ocultar una fuga). `victima` aporta los ids de la ruta y
# `atacante` los ids propios que van en el cuerpo.
# ---------------------------------------------------------------------------

def _cuerpos(victima: Tenant, atacante: Tenant) -> dict[tuple[str, str], dict]:
    v, a = victima.ids, atacante.ids
    horario = {"dia_semana": 1, "hora_inicio": "08:00", "hora_fin": "10:00"}
    marca = {"estudiante_id": str(v["estudiante_id"]), "estado": "PRESENTE"}
    return {
        ("GET", "/instituciones/{institucion_id}"): {},
        ("PUT", "/instituciones/{institucion_id}"): {"json": {"nombre": "Tomada", "slug": "tomada"}},
        ("PATCH", "/instituciones/{institucion_id}/status"): {"json": {"esta_activa": False}},
        ("GET", "/instituciones/{institucion_id}/administradores"): {},
        ("POST", "/instituciones/{institucion_id}/administradores"): {
            "json": {"email": "intruso@x.edu", "nombres": "I", "apellidos": "X"}},
        ("PATCH", "/instituciones/{institucion_id}/administradores/{usuario_id}/status"): {
            "json": {"esta_activo": False}, "ids": {"usuario_id": v["admin_id"]}},
        ("POST", "/instituciones/{institucion_id}/administradores/{usuario_id}/invitacion"): {
            "ids": {"usuario_id": v["admin_id"]}},
        ("POST", "/instituciones/{institucion_id}/administradores/{usuario_id}/recuperacion"): {
            "ids": {"usuario_id": v["admin_id"]}},
        ("GET", "/usuarios/{usuario_id}"): {},
        ("PUT", "/usuarios/{usuario_id}"): {"json": {"email": "tomado@x.edu", "nombres": "T", "apellidos": "X"}},
        ("PATCH", "/usuarios/{usuario_id}/status"): {"json": {"esta_activo": False}},
        ("POST", "/usuarios/{usuario_id}/invitacion"): {},
        ("POST", "/usuarios/{usuario_id}/recuperacion"): {},
        ("GET", "/carreras/{carrera_id}"): {},
        ("PUT", "/carreras/{carrera_id}"): {"json": {"codigo": "HACK", "nombre": "Tomada", "esta_activa": False}},
        ("DELETE", "/carreras/{carrera_id}"): {},
        ("GET", "/periodos/{periodo_id}"): {},
        ("PUT", "/periodos/{periodo_id}"): {"json": {"nombre": "Tomado", "fecha_inicio": "2026-01-01", "fecha_fin": "2026-06-30"}},
        ("DELETE", "/periodos/{periodo_id}"): {},
        ("PATCH", "/periodos/{periodo_id}/actual"): {},
        ("GET", "/cursos/{curso_id}"): {},
        ("PUT", "/cursos/{curso_id}"): {"json": {"carrera_id": str(a["carrera_id"]), "codigo": "HACK1", "nombre": "Tomado"}},
        ("DELETE", "/cursos/{curso_id}"): {},
        ("GET", "/secciones/{seccion_id}"): {},
        ("PUT", "/secciones/{seccion_id}"): {"json": {
            "curso_id": str(a["curso_id"]), "periodo_id": str(a["periodo_id"]), "codigo": "HACK", "capacidad_maxima": 5}},
        ("DELETE", "/secciones/{seccion_id}"): {},
        ("GET", "/secciones/{seccion_id}/docentes"): {},
        ("POST", "/secciones/{seccion_id}/docentes"): {"json": {"docente_id": str(a["docente_id"])}},
        ("DELETE", "/secciones/{seccion_id}/docentes/{docente_id}"): {},
        ("GET", "/secciones/{seccion_id}/estudiantes"): {},
        ("POST", "/secciones/{seccion_id}/matriculas"): {"json": {"estudiante_id": str(a["estudiante_id"])}},
        ("DELETE", "/matriculas/{matricula_id}"): {},
        ("GET", "/secciones/{seccion_id}/horarios"): {},
        ("POST", "/secciones/{seccion_id}/horarios"): {"json": horario},
        ("PUT", "/horarios/{horario_id}"): {"json": horario},
        ("DELETE", "/horarios/{horario_id}"): {},
        ("GET", "/secciones/{seccion_id}/sesiones"): {},
        ("POST", "/secciones/{seccion_id}/sesiones"): {},
        ("GET", "/sesiones/{sesion_id}"): {},
        ("PATCH", "/sesiones/{sesion_id}/cerrar"): {},
        ("GET", "/sesiones/{sesion_id}/asistencias"): {},
        ("POST", "/sesiones/{sesion_id}/asistencias/manual"): {"json": marca},
        ("POST", "/sesiones/{sesion_id}/asistencias/masivo"): {"json": {"registros": [marca]}},
        ("GET", "/sesiones/{sesion_id}/qr-token"): {},
        ("POST", "/asistencias/{asistencia_id}/justificar"): {"data": {"motivo": "Intento desde otra institución"}},
        ("PATCH", "/justificaciones/{justificacion_id}/resolver"): {"json": {"decision": "APROBADA"}},
        ("GET", "/justificaciones/{justificacion_id}/documento"): {},
        ("GET", "/reportes/estudiante/{estudiante_id}/resumen"): {},
        ("GET", "/reportes/secciones/{seccion_id}/sabana"): {},
        ("GET", "/reportes/secciones/{seccion_id}/exportar-excel"): {},
    }


def _rutas_con_parametros() -> set[tuple[str, str]]:
    return {
        (metodo.upper(), ruta.removeprefix(API))
        for ruta, operaciones in app.openapi()["paths"].items()
        if "{" in ruta
        for metodo in operaciones
    }


def test_la_matriz_cubre_todas_las_rutas_con_parametros(tenants):
    matriz = set(_cuerpos(tenants["alfa"], tenants["beta"]))
    faltantes = _rutas_con_parametros() - matriz
    assert not faltantes, f"Rutas nuevas sin prueba de aislamiento: {sorted(faltantes)}"
    assert not matriz - _rutas_con_parametros(), "La matriz tiene rutas que ya no existen"


SENTIDOS = [("beta", "alfa"), ("alfa", "beta")]


@pytest.mark.parametrize("atacante_key,victima_key", SENTIDOS, ids=["beta-ataca-alfa", "alfa-ataca-beta"])
def test_ningun_rol_accede_a_recursos_de_otra_institucion(client, db, tenants, atacante_key, victima_key):
    atacante, victima = tenants[atacante_key], tenants[victima_key]
    antes = _instantanea(db, victima.ids["institucion_id"])

    fugas = []
    intentos = 0
    for (metodo, plantilla), cuerpo in _cuerpos(victima, atacante).items():
        ids = {**victima.ids, **cuerpo.get("ids", {})}
        ruta = API + plantilla.format(**{k: v for k, v in ids.items() if f"{{{k}}}" in plantilla})
        for rol, headers in atacante.tokens.items():
            resp = client.request(metodo, ruta, headers=headers, json=cuerpo.get("json"), data=cuerpo.get("data"))
            intentos += 1
            if resp.status_code not in PERMITIDOS:
                fugas.append(f"{rol:10} {metodo:6} {plantilla} -> {resp.status_code} {resp.text[:120]}")

    assert not fugas, "Accesos indebidos entre instituciones:\n" + "\n".join(fugas)
    assert intentos == len(_cuerpos(victima, atacante)) * 3
    assert _instantanea(db, victima.ids["institucion_id"]) == antes, "Los datos de la institución atacada cambiaron"


@pytest.mark.parametrize("atacante_key,victima_key", SENTIDOS, ids=["beta-ataca-alfa", "alfa-ataca-beta"])
def test_referencias_cruzadas_en_el_cuerpo_se_rechazan(client, db, tenants, atacante_key, victima_key):
    """Operaciones sobre recursos PROPIOS que intentan enlazar recursos de la otra institución."""
    atacante, victima = tenants[atacante_key], tenants[victima_key]
    a, v = atacante.ids, victima.ids
    admin, docente, estudiante = (atacante.tokens[r] for r in ("admin", "docente", "estudiante"))
    antes = _instantanea(db, v["institucion_id"])
    antes_propia = _instantanea(db, a["institucion_id"])

    intentos = [
        (admin, "POST", "/cursos", {"carrera_id": str(v["carrera_id"]), "codigo": "X1", "nombre": "Cruzado"}),
        (admin, "POST", "/secciones", {"curso_id": str(v["curso_id"]), "periodo_id": str(a["periodo_id"]), "codigo": "X1", "capacidad_maxima": 5}),
        (admin, "POST", "/secciones", {"curso_id": str(a["curso_id"]), "periodo_id": str(v["periodo_id"]), "codigo": "X2", "capacidad_maxima": 5}),
        (admin, "PUT", f"/cursos/{a['curso_id']}", {"carrera_id": str(v["carrera_id"]), "codigo": "X3", "nombre": "Cruzado"}),
        (admin, "POST", f"/secciones/{a['seccion_id']}/docentes", {"docente_id": str(v["docente_id"])}),
        (admin, "POST", f"/secciones/{a['seccion_id']}/matriculas", {"estudiante_id": str(v["estudiante_id"])}),
        (docente, "POST", f"/sesiones/{a['sesion_id']}/asistencias/manual", {"estudiante_id": str(v["estudiante_id"]), "estado": "PRESENTE"}),
        (admin, "POST", f"/sesiones/{a['sesion_id']}/asistencias/masivo", {"registros": [{"estudiante_id": str(v["estudiante_id"]), "estado": "PRESENTE"}]}),
        # QR de la otra institución escaneado por un estudiante propio
        (estudiante, "POST", "/asistencias/marcar-qr", {"token": v["qr_token"]}),
    ]
    rechazos = []
    for headers, metodo, ruta, cuerpo in intentos:
        resp = client.request(metodo, API + ruta, headers=headers, json=cuerpo)
        rechazos.append((ruta, resp.status_code))
        assert resp.status_code in {400, 403, 404, 409}, f"{metodo} {ruta} -> {resp.status_code} {resp.text}"

    # Abrir sesión con el horario de la otra institución (la sección propia ya tiene una abierta: se cierra antes)
    assert client.patch(f"{API}/sesiones/{a['sesion_id']}/cerrar", headers=docente).status_code == 200
    resp = client.post(f"{API}/secciones/{a['seccion_id']}/sesiones", json={"horario_id": str(v["horario_id"])}, headers=docente)
    assert resp.status_code in {400, 404}, resp.text

    assert _instantanea(db, v["institucion_id"]) == antes
    # En la propia solo cambió la sesión cerrada a mano (nada se enlazó con la otra institución)
    assert str(v["institucion_id"]) not in _instantanea(db, a["institucion_id"])
    assert antes_propia != _instantanea(db, a["institucion_id"])  # el cierre sí se aplicó


# ---------------------------------------------------------------------------
# Listados: nada de la otra institución aparece en ninguna respuesta
# ---------------------------------------------------------------------------

def _listados(victima: Tenant) -> list[tuple[str, dict]]:
    v = victima.ids
    rutas = [
        (ruta.removeprefix(API), {})
        for ruta, ops in app.openapi()["paths"].items()
        if "{" not in ruta and "get" in ops and ruta.startswith(API)
    ]
    # Filtros por query que apuntan a recursos de la otra institución
    rutas += [
        ("/secciones", {"periodo_id": v["periodo_id"]}),
        ("/secciones", {"curso_id": v["curso_id"]}),
        ("/cursos", {"carrera_id": v["carrera_id"]}),
        ("/docentes/mis-cursos", {"periodo_id": v["periodo_id"]}),
        ("/reportes/institucion/kpis", {"periodo_id": v["periodo_id"]}),
        ("/reportes/docente/secciones", {"periodo_id": v["periodo_id"]}),
        ("/auditoria", {"institucion_id": v["institucion_id"], "usuario_id": v["admin_id"]}),
        ("/usuarios", {"q": victima.nombre}),
        ("/justificaciones/pendientes", {"todas": True}),
    ]
    return rutas


def _huellas(victima: Tenant) -> list[str]:
    """Textos que delatarían datos de la víctima: sus ids, correos y nombres."""
    return [str(i) for k, i in victima.ids.items() if k != "qr_token"] + victima.emails + [victima.nombre]


@pytest.mark.parametrize("atacante_key,victima_key", SENTIDOS, ids=["beta-lista", "alfa-lista"])
def test_los_listados_no_revelan_datos_de_otra_institucion(client, tenants, atacante_key, victima_key):
    atacante, victima = tenants[atacante_key], tenants[victima_key]
    huellas = _huellas(victima)
    propias = 0
    fugas = []
    for ruta, params in _listados(victima):
        for rol, headers in atacante.tokens.items():
            resp = client.get(API + ruta, params={k: str(p) for k, p in params.items()}, headers=headers)
            if resp.status_code >= 400:
                continue  # sin permiso o recurso inexistente en su tenant: nada que filtrar
            cuerpo = resp.text
            if atacante.nombre in cuerpo:
                propias += 1
            for huella in huellas:
                if huella.lower() in cuerpo.lower():
                    fugas.append(f"{rol:10} GET {ruta} {params} contiene '{huella}'")
    assert not fugas, "Datos de otra institución en listados:\n" + "\n".join(fugas)
    assert propias > 5  # control: los listados sí devuelven los datos propios


def test_el_superadmin_si_ve_ambas_instituciones(client, db, tenants, superadmin):
    """Control positivo: el aislamiento es por tenant, no un fallo general de los listados."""
    headers = bearer(token(client, "super@prueba.com"))
    cuerpo = client.get(f"{API}/instituciones", params={"page_size": 100}, headers=headers).text
    assert "Instituto Alfa" in cuerpo and "Instituto Beta" in cuerpo
    for t in tenants.values():
        admins = client.get(f"{API}/instituciones/{t.ids['institucion_id']}/administradores", headers=headers)
        assert admins.status_code == 200 and t.emails[0] in admins.text
    # ...pero no puede operar dentro de un tenant (no tiene institución)
    assert client.get(f"{API}/secciones/{tenants['alfa'].ids['seccion_id']}", headers=headers).status_code == 403


def test_la_base_de_datos_rechaza_vinculos_entre_instituciones(db, tenants):
    """Defensa en profundidad: aunque un servicio fallara, las FK compuestas lo impiden."""
    a, v = tenants["alfa"].ids, tenants["beta"].ids
    casos = [
        f"INSERT INTO matricula (id, institucion_id, seccion_id, estudiante_id, estado) "
        f"VALUES (gen_random_uuid(), '{a['institucion_id']}', '{a['seccion_id']}', '{v['estudiante_id']}', 'MATRICULADO')",
        f"INSERT INTO seccion_docente (id, institucion_id, seccion_id, docente_id, es_titular) "
        f"VALUES (gen_random_uuid(), '{a['institucion_id']}', '{a['seccion_id']}', '{v['docente_id']}', false)",
        f"UPDATE registro_asistencia SET estudiante_id = '{v['estudiante_id']}' WHERE id = '{a['asistencia_id']}'",
        f"UPDATE curso SET carrera_id = '{v['carrera_id']}' WHERE id = '{a['curso_id']}'",
    ]
    for sql in casos:
        with pytest.raises(Exception, match="foreign key|llave foránea|violates|viola"):
            with db.begin_nested():
                db.execute(text(sql))
