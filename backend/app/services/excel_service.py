"""Exportación de la sábana de asistencia a Excel (.xlsx) en memoria con openpyxl (Fase 13)."""
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.models.enums import EstadoAsistencia
from app.schemas.reportes import SabanaSeccion

ABREVIATURA = {
    EstadoAsistencia.PRESENTE: "P",
    EstadoAsistencia.TARDANZA: "T",
    EstadoAsistencia.AUSENTE: "A",
    EstadoAsistencia.JUSTIFICADO: "J",
}
# Relleno suave por estado; la letra (P/T/A/J) ya identifica el estado sin depender del color
RELLENO = {
    EstadoAsistencia.PRESENTE: PatternFill("solid", fgColor="D9F2D9"),
    EstadoAsistencia.TARDANZA: PatternFill("solid", fgColor="FFF1CC"),
    EstadoAsistencia.AUSENTE: PatternFill("solid", fgColor="F8D7D7"),
    EstadoAsistencia.JUSTIFICADO: PatternFill("solid", fgColor="D6E8FA"),
}
CABECERA = PatternFill("solid", fgColor="1F3A5F")
RIESGO = PatternFill("solid", fgColor="F4C7C3")
BORDE = Border(*(Side(style="thin", color="C8C8C8"),) * 4)


def nombre_archivo(sabana: SabanaSeccion) -> str:
    return f"asistencia_{sabana.curso.codigo}_{sabana.seccion_codigo}_{sabana.periodo.nombre}.xlsx".replace(" ", "_")


def sabana_a_excel(sabana: SabanaSeccion) -> bytes:
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Asistencia"

    # Encabezado informativo
    politica = sabana.politica
    rango = (
        f"{sabana.desde:%d/%m/%Y} – {sabana.hasta:%d/%m/%Y}"
        if sabana.desde and sabana.hasta
        else "Todo el periodo"
    )
    info = [
        ("Curso", f"{sabana.curso.codigo} — {sabana.curso.nombre}"),
        ("Sección", sabana.seccion_codigo),
        ("Periodo", sabana.periodo.nombre),
        ("Rango", rango),
        ("Umbral de inasistencia", f"{politica.umbral_inasistencia} %"),
        (
            "Tardanzas por falta",
            str(politica.tardanzas_por_falta) if politica.tardanzas_por_falta else "No se acumulan",
        ),
        ("Leyenda", "P = Presente · T = Tardanza · A = Ausente · J = Justificado · — = sin registro"),
    ]
    for fila, (clave, valor) in enumerate(info, start=1):
        hoja.cell(row=fila, column=1, value=clave).font = Font(bold=True)
        hoja.cell(row=fila, column=2, value=valor)

    # Tabla
    inicio = len(info) + 2
    cabeceras = (
        ["Apellidos", "Nombres", "Documento"]
        + [f"{s.fecha:%d/%m}" for s in sabana.sesiones]
        + ["P", "T", "A", "J", "% asistencia", "% inasistencia", "Condición"]
    )
    for columna, texto in enumerate(cabeceras, start=1):
        celda = hoja.cell(row=inicio, column=columna, value=texto)
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = CABECERA
        celda.alignment = Alignment(horizontal="center", vertical="center")
        celda.border = BORDE

    n = len(sabana.sesiones)
    for i, fila in enumerate(sabana.filas, start=inicio + 1):
        e, ind = fila.estudiante, fila.indicadores
        valores = (
            [e.apellidos, e.nombres, e.numero_documento or ""]
            + [ABREVIATURA[est] if est else "—" for est in fila.estados]
            + [
                ind.presentes,
                ind.tardanzas,
                ind.ausentes,
                ind.justificados,
                ind.porcentaje_asistencia / 100,
                ind.porcentaje_inasistencia / 100,
                "En riesgo" if ind.en_riesgo else "Normal",
            ]
        )
        for columna, valor in enumerate(valores, start=1):
            celda = hoja.cell(row=i, column=columna, value=valor)
            celda.border = BORDE
            if 4 <= columna < 4 + n:
                celda.alignment = Alignment(horizontal="center")
                estado = fila.estados[columna - 4]
                if estado is not None:
                    celda.fill = RELLENO[estado]
        for columna in (4 + n + 4, 4 + n + 5):
            hoja.cell(row=i, column=columna).number_format = "0.0%"
        if ind.en_riesgo:
            hoja.cell(row=i, column=len(cabeceras)).fill = RIESGO

    # Formato: anchos y paneles fijos (nombres y cabecera visibles al desplazarse)
    for columna in range(1, len(cabeceras) + 1):
        letra = get_column_letter(columna)
        hoja.column_dimensions[letra].width = 18 if columna <= 3 else 7 if columna < 4 + n else 13
    hoja.column_dimensions["A"].width = 24
    hoja.freeze_panes = hoja.cell(row=inicio + 1, column=4)

    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()
