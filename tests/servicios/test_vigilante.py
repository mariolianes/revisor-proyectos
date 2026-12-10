"""El vigilante de bandejas: identifica, archiva y encola lo seguro."""

import os
import time
from pathlib import Path

import pytest

from backend.configuracion import Configuracion
from backend.persistencia.alumnos import AlumnoNuevo
from backend.persistencia.memoria import AlmacenEnMemoria
from backend.persistencia.modelos import CONFLICTO_DE_VERSION
from backend.privacidad.listado_local import ListadoLocal
from backend.servicios.descartes import Descartes
from backend.servicios.vigilante import Vigilante
from tests.conftest import escribir_pdf

RAIZ = Path(__file__).resolve().parents[2]
BANDEJA = "AND_ANDALUCIA/E01/PENDIENTES"
HACE_UN_MINUTO = time.time() - 60


class Entorno:
    def __init__(self, tmp_path: Path, automatico: bool = True):
        self.expedientes = tmp_path / "CESUR"
        self.entregas = self.expedientes / "01_ENTRADA_TRABAJOS"
        (self.entregas / BANDEJA).mkdir(parents=True)
        locales = tmp_path / "datos-locales"
        locales.mkdir()
        self.configuracion = Configuracion(
            carpeta_entregas=self.entregas, raiz_expedientes=self.expedientes,
            datos_locales=locales, version_criterios="v2026-2027",
            identificacion_automatica=automatico,
        )
        self.almacen = AlmacenEnMemoria()
        self.listado = ListadoLocal(locales)
        self.encoladas: list[str] = []
        self.ahora = time.time()
        self.vigilante = Vigilante(
            configuracion=self.configuracion, raiz=RAIZ, almacen=self.almacen,
            listado=self.listado, descartes=Descartes(locales),
            encolar=self.encoladas.extend, reloj=lambda: self.ahora,
        )

    def alumno(self, nombre: str, ciclo: str = "AYF") -> str:
        alta = self.almacen.dar_de_alta_alumno(AlumnoNuevo(
            curso="2026-2027", ccaa_code="AND", centro_code="AND-MAL-01",
            ciclo_code=ciclo, estado_matricula="ACTIVO",
        ))
        self.listado.importar_pares({alta.student_id: nombre})
        return alta.student_id

    def soltar(self, nombre: str, texto: str = "Trabajo de prueba.", antiguedad=HACE_UN_MINUTO) -> Path:
        ruta = self.entregas / BANDEJA / nombre
        if ruta.suffix == ".pdf":
            escribir_pdf(ruta, [["1. Introduccion", texto]])
        else:
            ruta.write_bytes(b"contenido")
        os.utime(ruta, (antiguedad, antiguedad))
        return ruta


@pytest.fixture
def e(tmp_path):
    return Entorno(tmp_path)


def test_un_trabajo_identificado_se_registra_y_se_encola(e):
    codigo = e.alumno("Ana Ejemplo Prueba")
    e.soltar("Ana_Ejemplo_Prueba_Proyecto.pdf")

    resumen = e.vigilante.pasada()

    (entrega,) = e.almacen.listar()
    assert entrega.codigo_alumno == codigo and entrega.fase == "E1"
    assert entrega.nombre_archivo.startswith("02_EXPEDIENTES_ALUMNOS/")
    assert e.encoladas == [entrega.id] == resumen.registradas
    assert e.vigilante.incidencias() == []


def test_un_archivo_recien_copiado_espera_a_la_siguiente_pasada(e):
    e.alumno("Ana Ejemplo Prueba")
    ruta = e.soltar("Ana_Ejemplo_Prueba_Proyecto.pdf", antiguedad=time.time())

    resumen = e.vigilante.pasada()

    assert resumen.esperando == [ruta.relative_to(e.entregas).as_posix()]
    assert e.almacen.listar() == []
    e.ahora += 30
    e.vigilante.pasada()
    assert len(e.almacen.listar()) == 1


def test_el_mismo_contenido_renombrado_no_crea_otra_entrega(e):
    e.alumno("Ana Ejemplo Prueba")
    ruta = e.soltar("Ana_Ejemplo_Prueba_Proyecto.pdf")
    e.vigilante.pasada()

    ruta.rename(ruta.with_name("Ana_Ejemplo_Prueba_copia.pdf"))
    e.vigilante.pasada()

    assert len(e.almacen.listar()) == 1
    assert len(e.encoladas) == 1


def test_dos_alumnos_con_el_mismo_nombre_van_a_incidencias(e):
    e.alumno("Ana Ejemplo Prueba")
    e.alumno("Ana Ejemplo Prueba", ciclo="MYP")
    e.soltar("Ana_Ejemplo_Prueba_Proyecto.pdf")

    e.vigilante.pasada()

    assert e.almacen.listar() == []
    (incidencia,) = e.vigilante.incidencias()
    assert incidencia.tipo == "sin_identificar"
    assert incidencia.fase == "E1" and incidencia.comunidad == "AND"


def test_con_el_interruptor_apagado_nada_se_registra_solo(tmp_path):
    e = Entorno(tmp_path, automatico=False)
    codigo = e.alumno("Ana Ejemplo Prueba")
    e.soltar("Ana_Ejemplo_Prueba_Proyecto.pdf")

    e.vigilante.pasada()

    assert e.almacen.listar() == []
    (incidencia,) = e.vigilante.incidencias()
    assert incidencia.codigo_propuesto == codigo


def test_una_version_distinta_queda_como_conflicto_y_no_se_analiza(e):
    e.alumno("Ana Ejemplo Prueba")
    e.soltar("Ana_Ejemplo_Prueba_v1.pdf", texto="Primera versión.")
    e.vigilante.pasada()
    e.soltar("Ana_Ejemplo_Prueba_v2.pdf", texto="Segunda versión distinta.")

    e.vigilante.pasada()

    segunda = next(x for x in e.almacen.listar() if x.version == 2)
    assert segunda.marca_admision == CONFLICTO_DE_VERSION
    assert segunda.id not in e.encoladas
    assert [i.tipo for i in e.vigilante.incidencias()] == ["conflicto_version"]


def test_una_incidencia_descartada_no_vuelve_a_salir(e):
    e.soltar("trabajo_final.pdf")
    e.vigilante.pasada()
    (incidencia,) = e.vigilante.incidencias()

    e.vigilante.descartar(incidencia.huella)
    e.vigilante.pasada()

    assert e.vigilante.incidencias() == []


def test_un_doc_antiguo_es_incidencia_no_admisible(e):
    e.soltar("Ana_Ejemplo_Prueba.doc")

    e.vigilante.pasada()

    (incidencia,) = e.vigilante.incidencias()
    assert incidencia.tipo == "no_admisible"
    assert ".doc" in incidencia.motivo
