"""El servicio único que registra una entrega y la archiva en el expediente."""

from pathlib import Path

import pytest

from backend.configuracion import Configuracion
from backend.persistencia.memoria import AlmacenEnMemoria
from backend.servicios.lectura_objetiva import leer
from backend.servicios.registro_entregas import registrar_entrega
from tests.conftest import escribir_pdf

RAIZ = Path(__file__).resolve().parents[2]
RELATIVA = "AND_ANDALUCIA/E01/PENDIENTES/Ana_Ejemplo_Prueba_Proyecto.pdf"


@pytest.fixture
def entorno(tmp_path: Path):
    expedientes = tmp_path / "CESUR"
    entregas = expedientes / "01_ENTRADA_TRABAJOS"
    origen = entregas / RELATIVA
    origen.parent.mkdir(parents=True)
    escribir_pdf(origen, [["1. Introduccion", "Texto del trabajo de prueba."]])
    configuracion = Configuracion(
        carpeta_entregas=entregas, raiz_expedientes=expedientes,
        version_criterios="v2026-2027",
    )
    return configuracion, origen, AlmacenEnMemoria()


def _registrar(configuracion, origen, almacen, **cambios):
    datos = dict(
        origen=origen, relativa=RELATIVA, codigo_alumno="ALU-260023", ciclo="AYF",
        fase="E1", version=1, modalidad=None, configuracion=configuracion,
        raiz=RAIZ, almacen=almacen,
    )
    datos.update(cambios)
    return registrar_entrega(**datos)


def test_la_entrega_guarda_la_ruta_del_expediente_sin_el_nombre(entorno):
    configuracion, origen, almacen = entorno

    r = _registrar(configuracion, origen, almacen)

    assert r.entrega.nombre_archivo == (
        "02_EXPEDIENTES_ALUMNOS/ALU-260023/02_ENTREGA_1/00_ORIGINAL/ALU-260023_E1_v01.pdf"
    )
    assert "Ejemplo" not in r.entrega.nombre_archivo
    assert (configuracion.raiz_expedientes / r.entrega.nombre_archivo).is_file()
    assert r.ya_estaba is False


def test_el_mismo_contenido_no_se_registra_dos_veces(entorno):
    configuracion, origen, almacen = entorno
    _registrar(configuracion, origen, almacen)

    segundo = _registrar(configuracion, origen, almacen)

    assert segundo.ya_estaba is True
    assert len(almacen.listar()) == 1


def test_la_ficha_se_lee_desde_la_copia_del_expediente(entorno):
    configuracion, origen, almacen = entorno
    r = _registrar(configuracion, origen, almacen)
    origen.unlink()

    ficha = leer(
        RAIZ, configuracion.carpeta_entregas, "v2026-2027", almacen, r.entrega,
        raiz_expedientes=configuracion.raiz_expedientes,
    )

    assert ficha.entrega.estado != "BLOQUEADO"
    assert ficha.medidas is not None


def test_sin_raiz_de_expedientes_guarda_la_ruta_de_la_bandeja(entorno):
    configuracion, origen, almacen = entorno
    configuracion = configuracion.model_copy(update={"raiz_expedientes": None})

    r = _registrar(configuracion, origen, almacen)

    assert r.entrega.nombre_archivo == RELATIVA


RELATIVA_DOCX = "AND_ANDALUCIA/E01/PENDIENTES/Ana_Ejemplo_Prueba_Proyecto.docx"


def _convertidor_de_prueba(origen: Path, destino: Path) -> None:
    escribir_pdf(destino, [["1. Introduccion", "Texto convertido desde Word."]])


def _convertidor_sin_word(origen: Path, destino: Path) -> None:
    from backend.extraccion.conversion import ConversionImposible
    raise ConversionImposible("no hay Word en este equipo")


@pytest.fixture
def entorno_docx(entorno):
    configuracion, _, almacen = entorno
    origen = configuracion.carpeta_entregas / RELATIVA_DOCX
    origen.write_bytes(b"PK\x03\x04 docx de prueba")
    return configuracion, origen, almacen


def test_un_docx_se_analiza_por_su_pdf_y_conserva_el_original(entorno_docx):
    from backend.extraccion import _huella
    configuracion, origen, almacen = entorno_docx

    r = _registrar(configuracion, origen, almacen, relativa=RELATIVA_DOCX,
                   convertir=_convertidor_de_prueba)

    assert r.entrega.nombre_archivo.endswith("ALU-260023_E1_v01.pdf")
    assert r.entrega.huella == _huella(origen)
    carpeta = (configuracion.raiz_expedientes / r.entrega.nombre_archivo).parent
    assert (carpeta / "ALU-260023_E1_v01.docx").is_file()
    assert (carpeta / "ALU-260023_E1_v01.pdf").is_file()


def test_un_docx_sin_word_no_se_registra_y_dice_por_que(entorno_docx):
    from backend.extraccion.lectura import PdfIlegible
    configuracion, origen, almacen = entorno_docx

    with pytest.raises(PdfIlegible, match="Word"):
        _registrar(configuracion, origen, almacen, relativa=RELATIVA_DOCX,
                   convertir=_convertidor_sin_word)

    assert almacen.listar() == []
