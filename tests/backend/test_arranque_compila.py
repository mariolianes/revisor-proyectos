"""El punto de entrada del exe se compila.

Ninguna prueba importa `backend/__main__.py` -arrancaría el servidor-, así que
un error de sintaxis ahí solo salía al empaquetar. Pasó el 2026-12-10.
"""

import py_compile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def test_el_punto_de_entrada_compila():
    py_compile.compile(str(RAIZ / "backend" / "__main__.py"), doraise=True)
