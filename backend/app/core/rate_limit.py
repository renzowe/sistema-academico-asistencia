"""
Limitador de intentos fallidos en memoria, con ventana deslizante (Fase 14).

Se usa en el login (por cuenta y por IP) y está pensado para reutilizarse en
los flujos de la Fase 16 (olvidé mi contraseña, reenvío de activación).

Alcance: un solo proceso. Con varios workers o instancias cada uno lleva su
propia cuenta; para escalar horizontalmente se reemplazaría por Redis.
"""
import math
import threading
import time
from collections import deque
from collections.abc import Callable


class LimitadorIntentos:
    def __init__(self, reloj: Callable[[], float] = time.monotonic) -> None:
        self._reloj = reloj
        self._fallos: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _vigentes(self, clave: str, ventana: int) -> deque[float]:
        """Fallos de `clave` dentro de la ventana (descarta los vencidos)."""
        limite = self._reloj() - ventana
        fallos = self._fallos.get(clave)
        if fallos is None:
            return deque()
        while fallos and fallos[0] <= limite:
            fallos.popleft()
        if not fallos:
            del self._fallos[clave]
        return fallos

    def segundos_bloqueo(self, clave: str, maximo: int, ventana: int) -> int:
        """0 si `clave` puede intentar; si no, segundos hasta que venza el fallo más antiguo."""
        with self._lock:
            fallos = self._vigentes(clave, ventana)
            if len(fallos) < maximo:
                return 0
            return max(1, math.ceil(fallos[0] + ventana - self._reloj()))

    def registrar_fallo(self, clave: str, maximo: int, ventana: int) -> bool:
        """Anota un fallo; True si con él la clave acaba de alcanzar el máximo."""
        with self._lock:
            fallos = self._vigentes(clave, ventana)
            fallos.append(self._reloj())
            self._fallos[clave] = fallos
            return len(fallos) == maximo

    def reiniciar(self, clave: str) -> None:
        with self._lock:
            self._fallos.pop(clave, None)

    def limpiar(self) -> None:
        with self._lock:
            self._fallos.clear()


# Instancias compartidas: login (Fase 14) y enlaces de cuenta / reenvíos (Fase 16)
limitador_login = LimitadorIntentos()
limitador_cuentas = LimitadorIntentos()
