"""Plantillas de correo (español, HTML + texto plano). Los datos del usuario se escapan."""
from datetime import datetime
from html import escape

from app.services.email.base import Mensaje

NOMBRE_SISTEMA = "Sistema de Asistencia Académica"

ROL_LEGIBLE = {
    "ADMIN_INSTITUCION": "administrador(a) de la institución",
    "DOCENTE": "docente",
    "ESTUDIANTE": "estudiante",
    "SUPERADMIN": "superadministrador(a) de la plataforma",
}


def _fecha(momento: datetime) -> str:
    # Hora local del servidor (la misma zona que usa el resto del sistema)
    return momento.astimezone().strftime("%d/%m/%Y a las %H:%M")


def _html(titulo: str, parrafos: list[str], boton: str, enlace: str, pie: str) -> str:
    cuerpo = "".join(f'<p style="margin:0 0 14px;line-height:1.5">{p}</p>' for p in parrafos)
    return f"""<!doctype html>
<html lang="es"><body style="margin:0;padding:24px;background:#f1f5f9;font-family:Arial,Helvetica,sans-serif;color:#0f172a">
<table role="presentation" width="100%" style="max-width:560px;margin:0 auto;background:#ffffff;border-radius:12px;padding:28px">
<tr><td>
<h1 style="font-size:20px;margin:0 0 18px">{titulo}</h1>
{cuerpo}
<p style="margin:22px 0"><a href="{escape(enlace, quote=True)}"
  style="background:#2563eb;color:#ffffff;text-decoration:none;padding:12px 20px;border-radius:8px;display:inline-block;font-weight:bold">{boton}</a></p>
<p style="margin:0 0 14px;font-size:13px;color:#475569;line-height:1.5">Si el botón no funciona, copia este enlace en tu navegador:<br>
<span style="word-break:break-all">{escape(enlace)}</span></p>
<p style="margin:18px 0 0;font-size:12px;color:#64748b;line-height:1.5">{pie}</p>
</td></tr></table>
<p style="text-align:center;font-size:12px;color:#94a3b8;margin-top:14px">{NOMBRE_SISTEMA}</p>
</body></html>"""


def invitacion(
    *, para: str, nombres: str, rol: str, institucion: str | None, enlace: str, expira: datetime, horas: int
) -> Mensaje:
    lugar = institucion or NOMBRE_SISTEMA
    rol_texto = ROL_LEGIBLE.get(rol, rol.lower())
    vence = _fecha(expira)
    texto = (
        f"Hola, {nombres}:\n\n"
        f"{lugar} creó una cuenta para ti como {rol_texto} en el {NOMBRE_SISTEMA}.\n\n"
        f"Para activarla y definir tu contraseña, abre este enlace:\n{enlace}\n\n"
        f"El enlace vence el {vence} ({horas} horas) y solo puede usarse una vez. "
        "Si venció, pide a tu administrador que te reenvíe la invitación.\n\n"
        "Si no esperabas este correo, puedes ignorarlo."
    )
    html = _html(
        "Activa tu cuenta",
        [
            f"Hola, {escape(nombres)}:",
            f"<strong>{escape(lugar)}</strong> creó una cuenta para ti como {escape(rol_texto)} "
            f"en el {NOMBRE_SISTEMA}. Para activarla, define tu contraseña:",
        ],
        "Activar mi cuenta",
        enlace,
        f"El enlace vence el {vence} ({horas} horas) y solo puede usarse una vez. Si venció, pide a tu "
        "administrador que te reenvíe la invitación. Si no esperabas este correo, puedes ignorarlo.",
    )
    return Mensaje(para=para, asunto=f"Activa tu cuenta · {lugar}", texto=texto, html=html)


def recuperacion(*, para: str, nombres: str, enlace: str, expira: datetime, minutos: int) -> Mensaje:
    vence = _fecha(expira)
    texto = (
        f"Hola, {nombres}:\n\n"
        f"Recibimos una solicitud para restablecer la contraseña de tu cuenta en el {NOMBRE_SISTEMA}.\n\n"
        f"Para definir una nueva contraseña, abre este enlace:\n{enlace}\n\n"
        f"El enlace vence el {vence} ({minutos} minutos) y solo puede usarse una vez.\n\n"
        "Si no lo solicitaste, ignora este correo: tu contraseña actual sigue funcionando."
    )
    html = _html(
        "Restablece tu contraseña",
        [
            f"Hola, {escape(nombres)}:",
            f"Recibimos una solicitud para restablecer la contraseña de tu cuenta en el {NOMBRE_SISTEMA}.",
        ],
        "Definir nueva contraseña",
        enlace,
        f"El enlace vence el {vence} ({minutos} minutos) y solo puede usarse una vez. "
        "Si no lo solicitaste, ignora este correo: tu contraseña actual sigue funcionando.",
    )
    return Mensaje(para=para, asunto=f"Restablece tu contraseña · {NOMBRE_SISTEMA}", texto=texto, html=html)
