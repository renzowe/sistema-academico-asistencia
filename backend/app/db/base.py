# Este archivo importa todos los modelos ORM para que Alembic
# pueda detectarlos automáticamente al generar migraciones.
# Importar aquí cada modelo nuevo que se agregue al proyecto.

from app.db.base_class import Base  # noqa: F401
from app.models.institucion import Institucion  # noqa: F401
from app.models.usuario import Usuario  # noqa: F401
from app.models.refresh_token import RefreshToken  # noqa: F401
from app.models.carrera import Carrera  # noqa: F401
from app.models.periodo import PeriodoAcademico  # noqa: F401
from app.models.curso import Curso  # noqa: F401
from app.models.seccion import Seccion  # noqa: F401
from app.models.seccion_docente import SeccionDocente  # noqa: F401
from app.models.matricula import Matricula  # noqa: F401
from app.models.horario import Horario  # noqa: F401
from app.models.sesion import SesionClase  # noqa: F401
from app.models.asistencia import RegistroAsistencia  # noqa: F401
from app.models.justificacion import Justificacion  # noqa: F401
