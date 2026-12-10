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

from pathlib import Path, PurePosixPath

from pydantic import BaseModel

from backend.configuracion import Configuracion
from backend.expedientes.estructura import cargar_estructura
from backend.extraccion import medir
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
) -> ResultadoDeRegistro:
    """Registra la entrega y, si es nueva y llega por bandeja, la archiva.

    `PdfIlegible` y el `ValueError` de un error de atribución (la huella ya
    era de otro alumno, fase o versión) se propagan: quien llama decide cómo
    decírselo al docente.
    """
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
