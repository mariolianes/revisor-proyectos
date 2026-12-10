"""La herramienta que saca de la base de datos el nombre de archivo del alumno."""

import json
from pathlib import Path

import pytest

from backend.configuracion import Configuracion
from backend.extraccion import _huella
from backend.persistencia.memoria import AlmacenEnMemoria
from backend.persistencia.modelos import EntregaNueva
from backend.persistencia.supabase import AlmacenSupabase
from tests.conftest import PostgrestSimulado, escribir_pdf
from tests.persistencia.test_paridad import CLAVE, URL, _informe
from tools.migrar_nombres_de_archivo import migrar

RAIZ = Path(__file__).resolve().parents[2]
RELATIVA = "AND_ANDALUCIA/E01/PENDIENTES/Ana_Ejemplo_Prueba_Proyecto.pdf"
ESPERADA = "02_EXPEDIENTES_ALUMNOS/ALU-260023/02_ENTREGA_1/00_ORIGINAL/ALU-260023_E1_v01.pdf"


class Montaje:
    def __init__(self, tmp_path: Path, almacen):
        self.expedientes = tmp_path / "CESUR"
        self.entregas = self.expedientes / "01_ENTRADA_TRABAJOS"
        self.locales = tmp_path / "datos-locales"
        self.locales.mkdir()
        self.configuracion = Configuracion(
            carpeta_entregas=self.entregas, raiz_expedientes=self.expedientes,
            datos_locales=self.locales, version_criterios="v2026-2027",
        )
        self.almacen = almacen

    def entrega_antigua(self, relativa: str = RELATIVA, codigo: str = "ALU-260023") -> str:
        ruta = self.entregas / relativa
        ruta.parent.mkdir(parents=True, exist_ok=True)
        escribir_pdf(ruta, [[f"Trabajo {relativa}"]])
        e = self.almacen.registrar(EntregaNueva(
            codigo_alumno=codigo, ciclo="AYF", fase="E1", version=1,
            nombre_archivo=relativa, huella=_huella(ruta),
            version_criterios="v2026-2027",
        ))
        informe = _informe()
        informe.identificacion["archivo"] = relativa
        self.almacen.guardar_correccion(e.id, informe, None, "simulado")
        return e.id

    def migrar(self, confirmo: bool):
        return migrar(self.almacen, self.configuracion, RAIZ, confirmo=confirmo)


@pytest.fixture(params=["memoria", "supabase"])
def m(request, tmp_path):
    almacen = (
        AlmacenEnMemoria() if request.param == "memoria"
        else AlmacenSupabase(URL, CLAVE, cliente=PostgrestSimulado().cliente())
    )
    return Montaje(tmp_path, almacen)


def test_sin_confirmar_no_cambia_nada(m):
    identificador = m.entrega_antigua()

    resultado = m.migrar(confirmo=False)

    assert resultado.pendientes == 1 and resultado.cambiadas == 0
    assert m.almacen.por_id(identificador).nombre_archivo == RELATIVA
    assert list(m.locales.glob("copia-antes-de-migrar-*.json")) == []


def test_reescribe_ruta_informe_y_auditoria(m):
    identificador = m.entrega_antigua()

    resultado = m.migrar(confirmo=True)

    assert resultado.cambiadas == 1
    assert m.almacen.por_id(identificador).nombre_archivo == ESPERADA
    informe = m.almacen.correccion_de(identificador).informe
    assert informe.identificacion["archivo"] == ESPERADA
    assert (m.expedientes / ESPERADA).is_file()
    registro = json.dumps([a.detalle for a in m.almacen.listar_registro()])
    assert "Ana_Ejemplo" not in registro


def test_hace_copia_antes(m):
    m.entrega_antigua()

    m.migrar(confirmo=True)

    (copia,) = m.locales.glob("copia-antes-de-migrar-*.json")
    datos = json.loads(copia.read_text(encoding="utf-8"))
    assert datos["entregas"][0]["nombre_archivo"] == RELATIVA
    assert len(datos["correcciones"]) == 1


def test_dos_pasadas_dan_lo_mismo(m):
    identificador = m.entrega_antigua()
    m.migrar(confirmo=True)

    segunda = m.migrar(confirmo=True)

    assert segunda.pendientes == 0 and segunda.cambiadas == 0
    assert m.almacen.por_id(identificador).nombre_archivo == ESPERADA
    assert len(list(m.locales.glob("copia-antes-de-migrar-*.json"))) == 1


def test_un_original_desaparecido_se_lista_y_no_rompe(m):
    perdida = m.entrega_antigua("AND_ANDALUCIA/E01/PENDIENTES/Otro_Nombre.pdf", "ALU-260024")
    buena = m.entrega_antigua()
    (m.entregas / "AND_ANDALUCIA/E01/PENDIENTES/Otro_Nombre.pdf").unlink()

    resultado = m.migrar(confirmo=True)

    assert resultado.cambiadas == 1
    assert resultado.sin_original == [perdida]
    assert m.almacen.por_id(buena).nombre_archivo == ESPERADA
