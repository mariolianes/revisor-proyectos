"""Guardar las dos salidas en la carpeta de su entrega, dentro del expediente.

Al analizar se guardan los borradores; al cerrar la revisión, las versiones
aprobadas (maestro §15.2, §16.9 y §16.11). Las carpetas y los sufijos salen
de `config/estructura_expedientes.yaml` (D-024). Nada se pisa
(decisiones#8): si ya hay un archivo con ese nombre, el nuevo lleva _2, _3...
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath

from backend.expedientes.estructura import ConfiguracionExpedientes
from backend.persistencia.modelos import EntregaRegistrada
from backend.salidas.borrador import Devolucion
from backend.salidas.documentos import pdf_de_la_devolucion, pdf_del_informe
from backend.salidas.informe import Informe
from backend.servicios.lectura_objetiva import PREFIJO_EXPEDIENTES


class SinCarpetaDeExpediente(Exception):
    """La entrega no está archivada en un expediente: no hay dónde guardar."""


def carpeta_de_la_entrega(entrega: EntregaRegistrada) -> PurePosixPath | None:
    """`02_EXPEDIENTES_ALUMNOS/ALU-…/02_ENTREGA_1`, relativa a la raíz de
    expedientes, o `None` si la entrega no apunta a su expediente."""
    if not entrega.nombre_archivo.startswith(PREFIJO_EXPEDIENTES):
        return None
    original = PurePosixPath(entrega.nombre_archivo)
    # …/02_ENTREGA_1/00_ORIGINAL/archivo.pdf
    return original.parent.parent if len(original.parts) >= 4 else None


def _sin_pisar(ruta: Path) -> Path:
    if not ruta.exists():
        return ruta
    n = 2
    while True:
        otra = ruta.with_name(f"{ruta.stem}_{n}{ruta.suffix}")
        if not otra.exists():
            return otra
        n += 1


def guardar_salidas(
    *,
    entrega: EntregaRegistrada,
    informe: Informe,
    devolucion: Devolucion | None,
    aprobadas: bool,
    raiz_expedientes: Path | None,
    cfg: ConfiguracionExpedientes,
) -> list[str]:
    """Escribe el informe y, si hay, la devolución. Devuelve sus rutas,
    relativas a la raíz de expedientes, en ese orden."""
    carpeta = carpeta_de_la_entrega(entrega)
    if raiz_expedientes is None or carpeta is None:
        raise SinCarpetaDeExpediente(
            "Esta entrega no está archivada en el expediente del alumno, así "
            "que no hay carpeta donde guardar el informe y la devolución. "
            "Quedan guardados en el programa."
        )
    salidas = cfg.expediente_alumno.salidas_de_entrega
    base = PurePosixPath(entrega.nombre_archivo).stem
    aprobado = f"_{salidas.sufijo_aprobado}" if aprobadas else ""

    documentos: list[tuple[str, str, bytes]] = [(
        salidas.carpeta_informe_interno,
        f"{base}_{salidas.sufijo_informe_interno}{aprobado}.pdf",
        pdf_del_informe(entrega, informe, aprobado=aprobadas),
    )]
    if devolucion is not None:
        sufijo = (
            f"{salidas.sufijo_feedback_aprobado}{aprobado}" if aprobadas
            else salidas.sufijo_feedback_borrador
        )
        documentos.append((
            salidas.carpeta_feedback, f"{base}_{sufijo}.pdf",
            pdf_de_la_devolucion(entrega, devolucion, aprobada=aprobadas),
        ))

    escritas: list[str] = []
    for subcarpeta, nombre, contenido in documentos:
        destino_dir = raiz_expedientes / carpeta / subcarpeta
        destino_dir.mkdir(parents=True, exist_ok=True)
        destino = _sin_pisar(destino_dir / nombre)
        # "xb": si otro proceso lo creó entre medias, falla en vez de pisar.
        with open(destino, "xb") as f:
            f.write(contenido)
        escritas.append(str(PurePosixPath(carpeta, subcarpeta, destino.name)))
    return escritas
