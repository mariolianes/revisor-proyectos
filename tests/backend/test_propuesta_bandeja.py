"""La pantalla Entregas propone alumno y fase para lo que llega por bandeja."""

from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from backend.expedientes.estructura import cargar_estructura
from backend.servicios.propuesta_bandeja import archivar_en_expediente, proponer
from backend.vigilancia.carpeta import ArchivoVisto
from backend.vigilancia.nombres import deducir

RAIZ = Path(__file__).resolve().parents[2]

ALUMNOS = [
    SimpleNamespace(student_id="ALU-260001", ccaa_code="AND", ciclo_code="MYP", platform_id="10001"),
    SimpleNamespace(student_id="ALU-260002", ccaa_code="AND", ciclo_code="AYF", platform_id="10002"),
    SimpleNamespace(student_id="ALU-260003", ccaa_code="MAD", ciclo_code="CIN", platform_id="10003"),
]
NOMBRES = {
    "ALU-260001": "Ana Ejemplo Prueba",
    "ALU-260002": "Luis Modelo Ficticio",
    "ALU-260003": "Ana Ejemplo Prueba",
}


def _visto(tmp_path: Path, relativa: str) -> ArchivoVisto:
    ruta = tmp_path / relativa
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(b"no es un pdf de verdad")
    nombre = Path(relativa).name
    return ArchivoVisto(
        nombre=relativa, ruta=ruta, modificado_en=datetime.now(),
        propuesta=deducir(nombre),
    )


def test_propone_alumno_de_la_comunidad_y_fase_de_la_carpeta(tmp_path):
    cfg = cargar_estructura(RAIZ)
    visto = _visto(tmp_path, "AND_ANDALUCIA/E01/PENDIENTES/1_ENTREGA_ANA_EJEMPLO_PRUEBA_PLAN_PROYECTO.pdf")
    propuesta = proponer(visto, cfg=cfg, alumnos=ALUMNOS, nombres=NOMBRES, entregas=[]).propuesta
    assert propuesta.codigo_alumno == "ALU-260001"
    assert propuesta.ciclo == "MYP"
    assert propuesta.fase == "E1"
    assert propuesta.version == 1


def test_sin_coincidencia_no_propone_a_nadie_pero_si_la_fase(tmp_path):
    cfg = cargar_estructura(RAIZ)
    visto = _visto(tmp_path, "AND_ANDALUCIA/E02/PENDIENTES/trabajo_final.pdf")
    propuesta = proponer(visto, cfg=cfg, alumnos=ALUMNOS, nombres=NOMBRES, entregas=[]).propuesta
    assert propuesta.codigo_alumno is None
    assert propuesta.fase == "E2"
    assert "Alumnos" in propuesta.motivo


def test_la_version_sigue_a_las_ya_registradas(tmp_path):
    cfg = cargar_estructura(RAIZ)
    visto = _visto(tmp_path, "AND_ANDALUCIA/E01/PENDIENTES/Ejemplo_Ana_Prueba_v2.pdf")
    previas = [SimpleNamespace(codigo_alumno="ALU-260001", fase="E1", version=1)]
    propuesta = proponer(visto, cfg=cfg, alumnos=ALUMNOS, nombres=NOMBRES, entregas=previas).propuesta
    assert propuesta.version == 2


def test_fuera_de_una_bandeja_no_cambia_nada(tmp_path):
    cfg = cargar_estructura(RAIZ)
    visto = _visto(tmp_path, "suelto/Ana_Ejemplo_Prueba.pdf")
    assert proponer(visto, cfg=cfg, alumnos=ALUMNOS, nombres=NOMBRES, entregas=[]).propuesta.codigo_alumno is None


def test_archivar_copia_renombrada_sin_tocar_el_original(tmp_path):
    cfg = cargar_estructura(RAIZ)
    expedientes = tmp_path / "CESUR"
    expedientes.mkdir()
    origen = tmp_path / "entrada.pdf"
    origen.write_bytes(b"contenido")
    destino = archivar_en_expediente(
        origen=origen, raiz_repositorio=RAIZ, raiz_expedientes=expedientes,
        cfg=cfg, student_id="ALU-260001", fase="E1", version=1,
    )
    assert destino is not None and destino.endswith("ALU-260001_E1_v01.pdf")
    assert (expedientes / destino).read_bytes() == b"contenido"
    assert origen.exists()


def test_un_docx_se_identifica_por_su_portada(tmp_path):
    """El nombre del archivo solo trae «apellido nombre»: la portada confirma."""
    import zipfile

    cfg = cargar_estructura(RAIZ)
    relativa = "AND_ANDALUCIA/E01/PENDIENTES/Modelo Luis_ proyecto _Entrega1.docx"
    visto = _visto(tmp_path, relativa)
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body><w:p><w:r><w:t>Luis Modelo Ficticio</w:t></w:r></w:p></w:body></w:document>"
    )
    with zipfile.ZipFile(visto.ruta, "w") as z:
        z.writestr("word/document.xml", xml)

    propuesta = proponer(visto, cfg=cfg, alumnos=ALUMNOS, nombres=NOMBRES, entregas=[]).propuesta

    assert propuesta.codigo_alumno == "ALU-260002"
