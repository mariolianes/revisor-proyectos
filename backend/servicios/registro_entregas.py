"""Registrar una entrega: el único camino, lo pida el docente o el vigilante.

Hasta ahora el registro vivía dentro del endpoint de confirmar. Con el
vigilante de bandejas hay dos sitios que registran, y tener dos copias de
esta lógica sería tener dos reglas que acaban divergiendo.

**La entrega apunta a la copia del expediente, no al archivo de la bandeja.**
El alumno nombra el archivo con su nombre (`Apellido_Nombre_Proyecto…`), y
`nombre_archivo` se guarda en Supabase: guardarlo tal cual sacaba el nombre
del alumno del equipo del docente. La copia del expediente se llama
`ALU-…_E1_v01.pdf` y no lleva nada personal. El original sigue en la bandeja,
sin tocar.

Sin raíz de expedientes configurada -el modo antiguo, y las pruebas que no
la usan- se guarda la ruta de la bandeja, como antes.
"""

from __future__ import annotations

import tempfile
from pathlib import Path, PurePosixPath
from typing import Callable

from pydantic import BaseModel

from backend.configuracion import Configuracion
from backend.expedientes.estructura import cargar_estructura
from backend.extraccion import _huella, medir
from backend.extraccion.conversion import ConversionImposible, convertir_docx_a_pdf
from backend.extraccion.lectura import PdfIlegible
from backend.persistencia.modelos import EntregaNueva, EntregaRegistrada
from backend.servicios.propuesta_bandeja import archivar_en_expediente


class ResultadoDeRegistro(BaseModel):
    entrega: EntregaRegistrada
    # Lo que se declaró, ya normalizado: quien llama lo compara con lo
    # guardado para avisar de un ciclo o una modalidad distintos.
    declarada: EntregaNueva
    ya_estaba: bool
    avisos: list[str]


def _viene_de_una_bandeja(relativa: str) -> bool:
    """`<comunidad>/<fase>/PENDIENTES/<archivo>`: cuatro partes."""
    return len(PurePosixPath(relativa).parts) == 4


def registrar_entrega(
    *,
    origen: Path,
    relativa: str,
    codigo_alumno: str,
    ciclo: str,
    fase: str,
    version: int,
    modalidad: str | None,
    configuracion: Configuracion,
    raiz: Path,
    almacen,
    marca_admision: str | None = None,
    convertir: Callable[[Path, Path], None] = convertir_docx_a_pdf,
) -> ResultadoDeRegistro:
    """Registra la entrega y, si es nueva y llega por bandeja, la archiva.

    `PdfIlegible` y el `ValueError` de un error de atribución (la huella ya
    era de otro alumno, fase o versión) se propagan: quien llama decide cómo
    decírselo al docente.
    """
    if origen.suffix.lower() == ".docx":
        with tempfile.TemporaryDirectory(prefix="revisor-docx-") as temporal:
            return _registrar_docx(
                origen=origen, relativa=relativa, codigo_alumno=codigo_alumno,
                ciclo=ciclo, fase=fase, version=version, modalidad=modalidad,
                configuracion=configuracion, raiz=raiz, almacen=almacen,
                marca_admision=marca_admision, convertir=convertir,
                temporal=Path(temporal),
            )

    huella = medir(origen).huella
    ya = almacen.por_huella(huella)
    codigo = codigo_alumno.strip().upper()
    fase_normalizada = fase.strip().upper()

    avisos: list[str] = []
    nombre_archivo = relativa
    if ya is not None:
        nombre_archivo = ya.nombre_archivo
    elif configuracion.raiz_expedientes is not None and _viene_de_una_bandeja(relativa):
        try:
            archivado = archivar_en_expediente(
                origen=origen, raiz_repositorio=raiz,
                raiz_expedientes=configuracion.raiz_expedientes,
                cfg=cargar_estructura(raiz), student_id=codigo,
                fase=fase_normalizada, version=version,
            )
            if archivado:
                nombre_archivo = archivado
                avisos.append(f"Archivado en el expediente del alumno: {archivado}.")
        except Exception as fallo:
            avisos.append(
                "No se ha podido copiar al expediente del alumno; la entrega "
                f"se registra con el archivo de la bandeja: {fallo}"
            )

    return _guardar(
        almacen=almacen, ya=ya, codigo=codigo, ciclo=ciclo, fase=fase_normalizada,
        version=version, nombre_archivo=nombre_archivo, huella=huella,
        configuracion=configuracion, modalidad=modalidad,
        marca_admision=marca_admision, avisos=avisos,
    )


def _registrar_docx(
    *, origen, relativa, codigo_alumno, ciclo, fase, version, modalidad,
    configuracion, raiz, almacen, marca_admision, convertir, temporal: Path,
) -> ResultadoDeRegistro:
    """Un DOCX se registra por su PDF convertido con Word.

    La huella es la del DOCX que dejó el docente -es lo que el vigilante
    compara para no registrar dos veces el mismo archivo-; el análisis lee
    el PDF. Los dos quedan en el expediente: el original, intacto, y el PDF
    con el mismo nombre normalizado.
    """
    huella = _huella(origen)
    ya = almacen.por_huella(huella)
    codigo = codigo_alumno.strip().upper()
    fase_normalizada = fase.strip().upper()
    if ya is not None:
        return _guardar(
            almacen=almacen, ya=ya, codigo=codigo, ciclo=ciclo, fase=fase_normalizada,
            version=version, nombre_archivo=ya.nombre_archivo, huella=huella,
            configuracion=configuracion, modalidad=modalidad,
            marca_admision=marca_admision, avisos=[],
        )
    if configuracion.raiz_expedientes is None or not _viene_de_una_bandeja(relativa):
        raise PdfIlegible(
            f"«{origen.name}» es un DOCX: los DOCX solo se admiten por las "
            "bandejas de cada comunidad, que es donde se convierten a PDF."
        )
    pdf = temporal / f"{origen.stem}.pdf"
    try:
        convertir(origen, pdf)
    except ConversionImposible as fallo:
        raise PdfIlegible(
            f"«{origen.name}» es un DOCX y no se ha podido convertir a PDF con "
            f"Word ({fallo}). Ábrelo en Word, guárdalo como PDF y deja el PDF "
            "en la misma bandeja."
        ) from fallo
    medir(pdf)  # Un PDF ilegible para aquí, antes de archivar nada.

    cfg = cargar_estructura(raiz)
    comunes = dict(
        raiz_repositorio=raiz, raiz_expedientes=configuracion.raiz_expedientes,
        cfg=cfg, student_id=codigo, fase=fase_normalizada, version=version,
    )
    archivar_en_expediente(origen=origen, **comunes)
    archivado = archivar_en_expediente(origen=pdf, **comunes)
    if not archivado:
        raise PdfIlegible(f"La fase {fase_normalizada} no tiene carpeta en el expediente.")
    return _guardar(
        almacen=almacen, ya=None, codigo=codigo, ciclo=ciclo, fase=fase_normalizada,
        version=version, nombre_archivo=archivado, huella=huella,
        configuracion=configuracion, modalidad=modalidad,
        marca_admision=marca_admision,
        avisos=[f"Convertido a PDF con Word y archivado en el expediente del alumno: {archivado}."],
    )


def _guardar(
    *, almacen, ya, codigo, ciclo, fase, version, nombre_archivo, huella,
    configuracion, modalidad, marca_admision, avisos,
) -> ResultadoDeRegistro:
    fase_normalizada = fase
    declarada = EntregaNueva(
        codigo_alumno=codigo,
        ciclo=ciclo.strip().upper(),
        fase=fase_normalizada,
        version=version,
        nombre_archivo=nombre_archivo,
        huella=huella,
        version_criterios=configuracion.version_criterios,
        modalidad=modalidad.strip().upper() if modalidad else None,
        marca_admision=marca_admision,
    )
    entrega = almacen.registrar(declarada)
    return ResultadoDeRegistro(
        entrega=entrega, declarada=declarada,
        ya_estaba=ya is not None and ya.id == entrega.id, avisos=avisos,
    )
