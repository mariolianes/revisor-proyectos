"""Convertir un DOCX a PDF con el Word del propio equipo.

El docente admite DOCX además de PDF (decisiones#5-extensiones), pero la
lectura del programa trabaja sobre un PDF: de él saca las páginas, los
márgenes y la tipografía que comprueban los criterios de formato. Convertir
con Word conserva la maqueta que el alumno ve al abrir su documento; una
conversión propia la inventaría, y las comprobaciones de formato dirían
cosas falsas.

Se usa Word por automatización (COM) a través de PowerShell, sin dependencias
nuevas. Sin Word -o fuera de Windows- la conversión no es posible y se dice
así: el trabajo queda como incidencia y no se registra a medias.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ESPERA_SEGUNDOS = 180

# Rutas por variables de entorno, no dentro del texto del script: un nombre
# de archivo con comillas o apóstrofos no puede romper la orden.
_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
  $doc = $word.Documents.Open($env:REVISOR_DOCX_ORIGEN, $false, $true)
  $doc.SaveAs([ref]$env:REVISOR_DOCX_DESTINO, [ref]17)
  $doc.Close([ref]$false)
} finally {
  $word.Quit()
}
"""


class ConversionImposible(Exception):
    """El DOCX no se ha podido pasar a PDF en este equipo."""


def convertir_docx_a_pdf(origen: Path, destino: Path) -> None:
    if sys.platform != "win32":
        raise ConversionImposible("solo se pueden convertir DOCX en Windows, con Word instalado")
    entorno = {
        **os.environ,
        "REVISOR_DOCX_ORIGEN": str(origen.resolve()),
        "REVISOR_DOCX_DESTINO": str(destino.resolve()),
    }
    try:
        resultado = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", _SCRIPT],
            env=entorno, capture_output=True, text=True, timeout=ESPERA_SEGUNDOS,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired) as fallo:
        raise ConversionImposible(f"Word no ha respondido: {fallo}") from fallo
    if resultado.returncode != 0 or not destino.is_file():
        detalle = (resultado.stderr or resultado.stdout).strip().splitlines()
        motivo = detalle[0] if detalle else "sin detalle"
        if "80040154" in (resultado.stderr or "") or "ComObject" in (resultado.stderr or ""):
            motivo = "no hay Word instalado en este equipo"
        raise ConversionImposible(motivo)
