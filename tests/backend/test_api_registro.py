"""El registro de todo el alumnado, las incidencias y el documento por API."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app import crear_app
from backend.configuracion import Configuracion
from backend.persistencia.alumnos import AlumnoNuevo
from backend.persistencia.memoria import AlmacenEnMemoria
from backend.persistencia.modelos import EntregaNueva
from tests.conftest import escribir_pdf

RAIZ = Path(__file__).resolve().parents[2]


class Montaje:
    def __init__(self, tmp_path: Path):
        self.expedientes = tmp_path / "CESUR"
        self.entregas = self.expedientes / "01_ENTRADA_TRABAJOS"
        self.entregas.mkdir(parents=True)
        locales = tmp_path / "datos-locales"
        locales.mkdir()
        self.almacen = AlmacenEnMemoria()
        self.app = crear_app(
            RAIZ,
            configuracion=Configuracion(
                carpeta_entregas=self.entregas, raiz_expedientes=self.expedientes,
                datos_locales=locales, version_criterios="v2026-2027",
            ),
            almacen=self.almacen, vigilar=False,
        )
        self.cliente = TestClient(self.app)

    def alumno(self, nombre: str = "", estado: str = "ACTIVO") -> str:
        alta = self.almacen.dar_de_alta_alumno(AlumnoNuevo(
            curso="2026-2027", ccaa_code="AND", centro_code="AND-MAL-01",
            ciclo_code="AYF", estado_matricula=estado,
        ))
        if nombre:
            self.app.state.listado_local.importar_pares({alta.student_id: nombre})
        return alta.student_id

    def entrega(self, codigo: str, estado: str = "RECIBIDO", fase: str = "E1") -> str:
        relativa = f"02_EXPEDIENTES_ALUMNOS/{codigo}/02_ENTREGA_1/00_ORIGINAL/{codigo}_{fase}_v01.pdf"
        ruta = self.expedientes / relativa
        ruta.parent.mkdir(parents=True, exist_ok=True)
        escribir_pdf(ruta, [[f"Trabajo de {codigo}"]])
        from backend.extraccion import _huella
        e = self.almacen.registrar(EntregaNueva(
            codigo_alumno=codigo, ciclo="AYF", fase=fase, version=1,
            nombre_archivo=relativa, huella=_huella(ruta),
            version_criterios="v2026-2027",
        ))
        if estado != "RECIBIDO":
            self.almacen.cambiar_estado(e.id, estado, None)
        return e.id


@pytest.fixture
def m(tmp_path):
    return Montaje(tmp_path)


def test_el_registro_incluye_a_quien_no_ha_entregado(m):
    m.alumno()
    m.alumno()

    datos = m.cliente.get("/api/registro?fase=E1").json()

    assert len(datos["filas"]) == 2
    assert all(f["fases"]["E1"] is None for f in datos["filas"])
    assert datos["resumen"]["sin_entregar"] == 2
    assert datos["avance"] == [{"ccaa": "AND", "hechas": 0, "total": 2}]


def test_el_registro_cuenta_por_revisar_y_revisadas(m):
    a, b, c = m.alumno(), m.alumno(), m.alumno()
    m.entrega(a, "ANALIZADO")
    m.entrega(b, "APROBADO")
    m.entrega(c)

    datos = m.cliente.get("/api/registro?fase=E1").json()

    assert datos["resumen"]["por_revisar"] == 1
    assert datos["resumen"]["revisadas"] == 1
    assert datos["resumen"]["sin_entregar"] == 0
    assert datos["avance"][0]["hechas"] == 2
    fila = next(f for f in datos["filas"] if f["student_id"] == a)
    assert fila["fases"]["E1"]["estado"] == "ANALIZADO"
    assert fila["fases"]["E2"] is None


def test_el_nombre_sale_del_listado_local(m):
    m.alumno("Ana Ejemplo Prueba")

    (fila,) = m.cliente.get("/api/registro?fase=E1").json()["filas"]

    assert fila["nombre"] == "Ana Ejemplo Prueba"


def test_los_dados_de_baja_no_cuentan(m):
    m.alumno()
    m.alumno(estado="BAJA")

    datos = m.cliente.get("/api/registro?fase=E1").json()

    assert len(datos["filas"]) == 1
    assert datos["resumen"]["sin_entregar"] == 1


def test_el_documento_se_sirve_desde_el_expediente(m):
    identificador = m.entrega(m.alumno())

    respuesta = m.cliente.get(f"/api/entregas/{identificador}/documento")

    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"] == "application/pdf"
    assert respuesta.content.startswith(b"%PDF")


def test_descartar_quita_la_incidencia(m):
    bandeja = m.entregas / "AND_ANDALUCIA/E01/PENDIENTES"
    bandeja.mkdir(parents=True)
    ruta = escribir_pdf(bandeja / "trabajo_final.pdf", [["Sin nombre"]])
    import os, time
    os.utime(ruta, (time.time() - 60, time.time() - 60))
    m.app.state.vigilante.pasada()
    (incidencia,) = m.cliente.get("/api/incidencias").json()

    r = m.cliente.post("/api/incidencias/descartar", json={"huella": incidencia["huella"]})

    assert r.status_code == 204
    assert m.cliente.get("/api/incidencias").json() == []


def test_el_estado_del_vigilante(m):
    datos = m.cliente.get("/api/vigilante").json()

    assert datos == {
        "activo": False, "automatico": True, "ultima_pasada": None, "error": None,
        "carpeta_vigilada": str(m.entregas.resolve()),
    }


def test_el_estado_del_vigilante_dice_por_que_falla(m, monkeypatch):
    def caido():
        raise RuntimeError("no se puede conectar con la base de datos")
    monkeypatch.setattr(m.app.state.almacen, "listar_alumnos", caido)
    m.app.state.vigilante.pasada_vigilada()

    datos = m.cliente.get("/api/vigilante").json()

    assert "no se puede conectar con la base de datos" in datos["error"]


def test_un_analisis_fallido_sale_en_incidencias(m):
    from backend.api.cola import ResultadoEnCola, _cola

    identificador = m.entrega(m.alumno())
    cola = _cola(m.app)
    cola.resultados = [ResultadoEnCola(
        id=identificador, codigo_alumno="ALU-260001", fase="E1",
        correcto=False, mensaje="El motor no ha respondido.",
    )]

    (incidencia,) = m.cliente.get("/api/incidencias").json()

    assert incidencia["tipo"] == "analisis_fallido"
    assert incidencia["entrega_id"] == identificador
    assert "no ha respondido" in incidencia["motivo"]
    assert m.cliente.get("/api/registro?fase=E1").json()["resumen"]["incidencias"] == 1


def test_un_fallo_ya_resuelto_no_sale(m):
    from backend.api.cola import ResultadoEnCola, _cola

    identificador = m.entrega(m.alumno(), "ANALIZADO")
    _cola(m.app).resultados = [ResultadoEnCola(
        id=identificador, codigo_alumno="ALU-260001", fase="E1",
        correcto=False, mensaje="fallo viejo",
    )]

    assert m.cliente.get("/api/incidencias").json() == []
