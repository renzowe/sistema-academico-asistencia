"""
Fase 15 · Concurrencia y carga simulada del marcado por QR.

A diferencia del resto de la suite (una transacción revertida por prueba), aquí
cada petición HTTP usa su propia conexión y confirma (commit), como en
producción. Los datos se crean en una institución exclusiva y se eliminan al
final. Se verifica que:

- N estudiantes escaneando a la vez quedan registrados una sola vez cada uno.
- Un mismo estudiante que envía varios escaneos simultáneos no duplica registros
  y solo uno de ellos figura como el registro original.
- Cerrar la sesión mientras llegan escaneos no produce errores 500 ni marcados
  posteriores al cierre.
"""
import threading
import time
import uuid
from collections import Counter
from collections.abc import Callable
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import get_db
from app.main import app
from app.models import (
    Carrera,
    Curso,
    Institucion,
    Matricula,
    PeriodoAcademico,
    RegistroAsistencia,
    Seccion,
    SeccionDocente,
    SesionClase,
    Usuario,
)
from app.models.enums import EstadoAsistencia, RolUsuario
from app.services.auth_service import emitir_access_token
from app.services.qr_service import emitir_token
from tests.helpers import bearer, crear_usuario
from tests.test_asistencia import _seccion

API = "/api/v1"
ESTUDIANTES = 40
# Holgado a propósito (máquinas lentas / CI); en local ronda 1-3 s. Detecta bloqueos, no micro-rendimiento.
LIMITE_SEGUNDOS = 20


@pytest.fixture
def aula(engine):
    """Institución con docente, 40 estudiantes matriculados y una sesión abierta (datos confirmados)."""
    SesionReal = sessionmaker(bind=engine)

    def get_db_real():
        db = SesionReal()
        try:
            yield db
        finally:
            db.close()

    anteriores = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = get_db_real
    sufijo = uuid.uuid4().hex[:8]
    with SesionReal() as db:
        inst = Institucion(nombre=f"Carga {sufijo}", slug=f"carga-{sufijo}")
        db.add(inst)
        db.flush()
        docente = crear_usuario(db, f"doc.{sufijo}@carga.edu", RolUsuario.DOCENTE, inst.id)
        alumnos = [crear_usuario(db, f"al{i}.{sufijo}@carga.edu", RolUsuario.ESTUDIANTE, inst.id) for i in range(ESTUDIANTES)]
        seccion = _seccion(db, inst.id, sufijo="C")
        db.add(SeccionDocente(institucion_id=inst.id, seccion_id=seccion.id, docente_id=docente.id, es_titular=True))
        db.add_all([Matricula(institucion_id=inst.id, seccion_id=seccion.id, estudiante_id=a.id) for a in alumnos])
        db.commit()
        datos = {
            "inst": inst.id,
            "seccion": seccion.id,
            # Tokens de acceso emitidos directamente: sin login no quedan refresh tokens que limpiar
            "docente": bearer(emitir_access_token(docente)),
            "alumnos": [(a.id, bearer(emitir_access_token(a))) for a in alumnos],
            "db": SesionReal,
        }
    with TestClient(app) as client:
        resp = client.post(f"{API}/secciones/{datos['seccion']}/sesiones", headers=datos["docente"])
        assert resp.status_code == 201, resp.text
        datos["sesion"] = uuid.UUID(resp.json()["id"])
    try:
        yield datos
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(anteriores)
        with SesionReal() as db:
            inst_id = datos["inst"]
            for modelo in (RegistroAsistencia, SesionClase, Matricula, SeccionDocente, Seccion, Curso, PeriodoAcademico, Carrera, Usuario):
                db.execute(delete(modelo).where(modelo.institucion_id == inst_id))
            db.execute(delete(Institucion).where(Institucion.id == inst_id))
            db.commit()


def _qr(aula) -> str:
    with aula["db"]() as db:
        sesion = db.get(SesionClase, aula["sesion"])
        return emitir_token(sesion.id, sesion.institucion_id, sesion.clave_qr_rotativa)[0]


def _en_paralelo(tareas: list[Callable[[TestClient], object]]) -> list[object]:
    """Ejecuta las tareas a la vez (barrera común), cada una con su propio cliente HTTP."""
    barrera = threading.Barrier(len(tareas))
    resultados: list[object] = [None] * len(tareas)

    def correr(i, tarea):
        with TestClient(app) as client:
            barrera.wait()
            try:
                resultados[i] = tarea(client)
            except Exception as e:  # pragma: no cover - se reporta en la aserción
                resultados[i] = e

    hilos = [threading.Thread(target=correr, args=(i, t)) for i, t in enumerate(tareas)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join(timeout=60)
    assert not any(h.is_alive() for h in hilos), "Algún hilo quedó bloqueado"
    return resultados


def _registros(aula) -> dict[uuid.UUID, RegistroAsistencia]:
    with aula["db"]() as db:
        filas = db.scalars(select(RegistroAsistencia).where(RegistroAsistencia.sesion_id == aula["sesion"])).all()
        return {r.estudiante_id: r for r in filas}


def test_toda_la_clase_escanea_a_la_vez(aula):
    qr = _qr(aula)

    def escanear(headers):
        return lambda client: client.post(f"{API}/asistencias/marcar-qr", json={"token": qr}, headers=headers)

    inicio = time.perf_counter()
    respuestas = _en_paralelo([escanear(headers) for _, headers in aula["alumnos"]])
    duracion = time.perf_counter() - inicio

    codigos = Counter(getattr(r, "status_code", repr(r)) for r in respuestas)
    assert codigos == {200: ESTUDIANTES}, codigos
    assert all(r.json()["estado"] == "PRESENTE" and not r.json()["ya_registrado"] for r in respuestas)

    registros = _registros(aula)
    assert set(registros) == {a for a, _ in aula["alumnos"]}  # uno por estudiante, ninguno perdido
    assert all(r.estado == EstadoAsistencia.PRESENTE and r.fecha_hora_marcado is not None for r in registros.values())
    with aula["db"]() as db:
        total = db.scalar(select(func.count(RegistroAsistencia.id)).where(RegistroAsistencia.sesion_id == aula["sesion"]))
    assert total == ESTUDIANTES
    print(f"\n{ESTUDIANTES} escaneos simultáneos en {duracion:.2f} s")
    assert duracion < LIMITE_SEGUNDOS


def test_escaneos_repetidos_simultaneos_del_mismo_estudiante(aula):
    qr = _qr(aula)
    estudiante_id, headers = aula["alumnos"][0]
    respuestas = _en_paralelo([
        lambda client: client.post(f"{API}/asistencias/marcar-qr", json={"token": qr}, headers=headers)
        for _ in range(8)
    ])
    assert [getattr(r, "status_code", r) for r in respuestas] == [200] * 8
    # Exactamente uno registra; los demás ven el registro ya hecho
    assert sorted(r.json()["ya_registrado"] for r in respuestas) == [False] + [True] * 7
    with aula["db"]() as db:
        n = db.scalar(select(func.count(RegistroAsistencia.id)).where(
            RegistroAsistencia.sesion_id == aula["sesion"], RegistroAsistencia.estudiante_id == estudiante_id))
    assert n == 1


def test_cerrar_la_sesion_mientras_llegan_escaneos(aula):
    qr = _qr(aula)
    escaneos = [
        (lambda h: lambda client: client.post(f"{API}/asistencias/marcar-qr", json={"token": qr}, headers=h))(headers)
        for _, headers in aula["alumnos"]
    ]
    cierre = lambda client: client.patch(f"{API}/sesiones/{aula['sesion']}/cerrar", headers=aula["docente"])  # noqa: E731
    # El cierre se intercala a mitad de los escaneos
    tareas = escaneos[:20] + [cierre] + escaneos[20:]
    respuestas = _en_paralelo(tareas)

    assert respuestas[20].status_code == 200 and respuestas[20].json()["estado"] == "FINALIZADA"
    codigos = Counter(r.status_code for i, r in enumerate(respuestas) if i != 20)
    assert set(codigos) <= {200, 409}, codigos  # nunca 500: o llegó antes del cierre o se rechaza
    aceptados = codigos.get(200, 0)

    with aula["db"]() as db:
        sesion = db.get(SesionClase, aula["sesion"])
        marcados = db.scalars(select(RegistroAsistencia).where(
            RegistroAsistencia.sesion_id == sesion.id, RegistroAsistencia.estado == EstadoAsistencia.PRESENTE)).all()
        # Cada 200 corresponde a un registro PRESENTE, y todos quedaron antes del cierre
        assert len(marcados) == aceptados
        assert all(r.fecha_hora_marcado <= sesion.hora_cierre for r in marcados)
        # Los que no alcanzaron quedaron como ausentes (fijados por el cierre)
        ausentes = db.scalar(select(func.count(RegistroAsistencia.id)).where(
            RegistroAsistencia.sesion_id == sesion.id, RegistroAsistencia.estado == EstadoAsistencia.AUSENTE))
        assert aceptados + ausentes == ESTUDIANTES
    print(f"\nCierre concurrente: {aceptados} escaneos antes del cierre, {ESTUDIANTES - aceptados} rechazados (409)")
