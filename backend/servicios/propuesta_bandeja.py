"""La propuesta de la pantalla Entregas para lo que llega por las bandejas.

La pantalla Entregas proponía de quién era un archivo leyendo solo la
convención antigua del nombre (CODIGO_CICLO_FASE_FECHA_VERSION). Con las
bandejas por comunidad y fase, el alumno entrega con su nombre -por ejemplo
`Apellido_Nombre_Proyecto_Entrega1.pdf`- y esa convención no encajaba nunca:
todos los archivos llegaban sin propuesta y con un aviso en rojo.

Aquí se usa lo que ya sabía hacer el sistema y no estaba enganchado a esa
pantalla:

- **la fase sale de la carpeta** (`E01` es `E1`): la eligió el docente al
  dejar el trabajo ahí, no es una deducción;
- **el alumno sale de la escalera determinista** (`identificacion/
  determinista.py`), comparando el nombre del archivo y la portada con los
  alumnos de esa comunidad. Sin parecidos: o coincide o no se propone nadie.

Sigue siendo una propuesta. El docente la ve y confirma; nada se registra
solo. Y nada de lo que devuelve lleva el nombre de un alumno: solo su código.

Al confirmar, `archivar_en_expediente` deja una copia renombrada
(`ALU-…_E1_v01.pdf`) en el expediente del alumno, creándolo si no existía.
El original no se toca: es el que se analiza.
"""

from __future__ import annotations

import shutil
from pathlib import PurePosixPath, Path

from backend.expedientes.creacion import crear_expediente
from backend.expedientes.estructura import ConfiguracionExpedientes, ruta_expediente
from backend.identificacion.determinista import CandidatoLocal, identificar
from backend.identificacion.portada import (
    nombre_confirmado_por_la_portada,
    texto_de_la_portada,
)
from backend.servicios.admision import (
    _carpeta_de_la_fase,
    _nombre_de_persona_del_archivo,
    nombre_normalizado,
)
from backend.vigilancia.carpeta import ArchivoVisto
from backend.vigilancia.nombres import PropuestaDeIdentificacion


def _comunidad_y_fase(cfg: ConfiguracionExpedientes, relativa: str):
    """`(comunidad, fase)` si el archivo está en una bandeja PENDIENTES."""
    partes = PurePosixPath(relativa).parts
    if len(partes) != 4 or partes[2] != cfg.entrada_trabajos.subcarpeta_vigilada:
        return None
    comunidad = next((c for c in cfg.comunidades if c.carpeta == partes[0]), None)
    fase = next((f for f in cfg.fases if f.carpeta == partes[1]), None)
    if comunidad is None or fase is None:
        return None
    return comunidad, fase


def proponer(
    visto: ArchivoVisto,
    *,
    cfg: ConfiguracionExpedientes,
    alumnos: list,
    nombres: dict[str, str],
    entregas: list,
) -> ArchivoVisto:
    """Completa la propuesta de un archivo de bandeja. Lo demás, intacto."""
    if visto.propuesta.codigo_alumno:
        return visto
    situado = _comunidad_y_fase(cfg, visto.nombre)
    if situado is None:
        return visto
    comunidad, fase = situado

    de_la_comunidad = [a for a in alumnos if a.ccaa_code == comunidad.codigo]
    candidatos = [
        CandidatoLocal(
            student_id=a.student_id,
            nombre=nombres.get(a.student_id, ""),
            platform_id=a.platform_id,
        )
        for a in de_la_comunidad
    ]

    nombre_de_portada = None
    if visto.ruta.suffix.lower() in (".pdf", ".docx"):
        try:
            nombre_de_portada = nombre_confirmado_por_la_portada(
                texto_de_la_portada(visto.ruta), candidatos
            )
        except Exception:
            nombre_de_portada = None

    resultado = identificar(
        candidatos=candidatos,
        nombre_del_archivo=_nombre_de_persona_del_archivo(visto.ruta),
        nombre_de_portada=nombre_de_portada,
    )

    if resultado.student_id is None:
        visto.propuesta = PropuestaDeIdentificacion(
            fase=fase.codigo,
            version=1,
            motivo=(
                f"No se ha podido saber de quién es: {resultado.motivo}. "
                f"Busca su código en la pestaña Alumnos ({comunidad.codigo}) "
                "y escríbelo aquí."
            ),
        )
        return visto

    alumno = next(a for a in de_la_comunidad if a.student_id == resultado.student_id)
    version = 1 + max(
        (
            e.version for e in entregas
            if e.codigo_alumno == alumno.student_id and e.fase == fase.codigo
        ),
        default=0,
    )
    visto.propuesta = PropuestaDeIdentificacion(
        codigo_alumno=alumno.student_id,
        ciclo=alumno.ciclo_code,
        fase=fase.codigo,
        version=version,
        motivo=(
            f"Propuesta: {alumno.student_id} ({resultado.motivo}). "
            "Comprueba que es el alumno correcto y pulsa Confirmar."
        ),
    )
    return visto


def archivar_en_expediente(
    *,
    origen: Path,
    raiz_repositorio: Path,
    raiz_expedientes: Path,
    cfg: ConfiguracionExpedientes,
    student_id: str,
    fase: str,
    version: int,
) -> str | None:
    """Copia el trabajo al expediente del alumno. Devuelve la ruta relativa
    donde ha quedado, o `None` si esa fase no tiene carpeta en el expediente.
    Nunca sobrescribe: si ya hay un archivo con ese nombre, lo deja."""
    carpeta = _carpeta_de_la_fase(cfg, fase)
    if carpeta is None:
        return None
    crear_expediente(raiz_repositorio, raiz_expedientes, cfg, student_id)
    dentro = ruta_expediente(cfg, student_id) / carpeta.carpeta
    if carpeta.tiene_entregas:
        dentro = dentro / cfg.expediente_alumno.subcarpetas_de_entrega[0]
    destino = dentro / nombre_normalizado(student_id, fase, version, origen.suffix)
    completa = raiz_expedientes / destino
    if not completa.exists():
        completa.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origen, completa)
    return destino.as_posix()
