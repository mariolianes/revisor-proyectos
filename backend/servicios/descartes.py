"""Las incidencias que el docente ha descartado, por huella.

Un archivo de la bandeja que no es una entrega -un `.doc` viejo, un archivo
duplicado con otro nombre que no quiere procesar- se quedaría para siempre
en Incidencias. Descartarlo lo apunta aquí, en su equipo, y deja de salir.
No se borra ni se mueve nada.
"""

from __future__ import annotations

import json
from pathlib import Path

NOMBRE_DEL_FICHERO = "descartados.json"


class Descartes:
    def __init__(self, carpeta: Path) -> None:
        self._fichero = carpeta / NOMBRE_DEL_FICHERO

    def _leer(self) -> list[str]:
        if not self._fichero.is_file():
            return []
        try:
            datos = json.loads(self._fichero.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return []
        return datos if isinstance(datos, list) else []

    def descartar(self, huella: str) -> None:
        huellas = self._leer()
        if huella not in huellas:
            huellas.append(huella)
            self._fichero.parent.mkdir(parents=True, exist_ok=True)
            self._fichero.write_text(json.dumps(huellas, indent=2), encoding="utf-8")

    def esta(self, huella: str) -> bool:
        return huella in self._leer()
