"""Del análisis al cierre, con las salidas en el expediente (maestro §15-§17).

Recorre el §16.1 entero sobre una entrega archivada en su expediente:
BORRADORES_GENERADOS al analizar, EN_REVISION_DOCENTE al guardar,
APROBADO al cerrar y COMUNICADO cuando el docente lo marca (D-004). Datos
inventados.
"""

import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.analisis.contrato import AnalisisDelMotor, Evidencia, Valoracion
from backend.analisis.proveedor import ProveedorSimulado
from backend.app import crear_app
from backend.configuracion import Configuracion
from backend.extraccion import medir
from backend.persistencia.memoria import AlmacenEnMemoria
from backend.persistencia.modelos import EntregaNueva
from backend.salidas.borrador import Devolucion

RAIZ = Path(__file__).resolve().parents[2]
CITA = "El presupuesto inicial asciende a 4.500 euros"
ORIGINAL = "02_EXPEDIENTES_ALUMNOS/ALU-260023/02_ENTREGA_1/00_ORIGINAL/ALU-260023_E1_v01.pdf"
CARPETA = "02_EXPEDIENTES_ALUMNOS/ALU-260023/02_ENTREGA_1"


def _analisis():
    return AnalisisDelMotor(
        valoraciones=[Valoracion(
            dimension="D02", nivel="EN_DESARROLLO", prioridad="P2",
            evidencia=Evidencia(cita=CITA, apartado="5"),
            observacion="Faltan fuentes que respalden las cifras.",
        )],
        fortalezas=[], patrones=[], dudas_para_el_docente=[],
        indicios_de_autoria=[],
    )


def _devolucion(apertura="Has avanzado."):
    return Devolucion(
        apertura=apertura, fortalezas=["La estructura es clara."],
        acciones=["Justifica las cifras con fuentes."], cierre="Sigue asi.",
    )


def _cliente(tmp_path, escribir_pdf, criterios_de_analisis, respuestas, *, en_expediente=True):
    shutil.copytree(RAIZ / "config", criterios_de_analisis / "config")
    raiz_expedientes = tmp_path / "CESUR"
    entregas = raiz_expedientes / "01_ENTRADA_TRABAJOS"
    entregas.mkdir(parents=True)
    nombre = ORIGINAL if en_expediente else "AF023_E1.pdf"
    pdf = (raiz_expedientes if en_expediente else entregas) / nombre
    pdf.parent.mkdir(parents=True, exist_ok=True)
    escribir_pdf(pdf, [["1. Introduccion", "Un sistema de reservas.",
                        "5. Presupuesto", f"{CITA} en total."]])
    almacen = AlmacenEnMemoria()
    entrega = almacen.registrar(EntregaNueva(
        codigo_alumno="ALU-260023", ciclo="AYF", fase="E1", version=1,
        nombre_archivo=nombre, huella=medir(pdf).huella,
        version_criterios="v2026-2027",
    ))
    app = crear_app(
        criterios_de_analisis,
        configuracion=Configuracion(
            carpeta_entregas=entregas, raiz_expedientes=raiz_expedientes,
            version_criterios="v2026-2027",
        ),
        almacen=almacen, proveedor=ProveedorSimulado(respuestas=respuestas),
        vigilar=False,
    )
    c = TestClient(app)
    c.identificador = entrega.id
    c.raiz_expedientes = raiz_expedientes
    return c


@pytest.fixture
def cliente(tmp_path, escribir_pdf, criterios_de_analisis):
    return _cliente(tmp_path, escribir_pdf, criterios_de_analisis,
                    [_analisis(), _devolucion()])


def _analizar(c):
    return c.post(f"/api/entregas/{c.identificador}/analisis",
                  json={"confirmo_datos_reales": True})


def test_al_analizar_los_borradores_quedan_en_la_carpeta_de_la_entrega(cliente):
    r = _analizar(cliente)

    assert r.status_code == 200
    assert r.json()["entrega"]["estado"] == "BORRADORES_GENERADOS"
    assert (cliente.raiz_expedientes / CARPETA / "02_INFORME_INTERNO"
            / "ALU-260023_E1_v01_INFORME_INTERNO.pdf").is_file()
    assert (cliente.raiz_expedientes / CARPETA / "03_FEEDBACK_DOCENTE"
            / "ALU-260023_E1_v01_FEEDBACK_BORRADOR.pdf").is_file()


def test_sin_borrador_de_devolucion_queda_analizado_con_su_informe(
    tmp_path, escribir_pdf, criterios_de_analisis,
):
    con_nota = _devolucion("Tu nota final es un 8 sobre 10.")
    c = _cliente(tmp_path, escribir_pdf, criterios_de_analisis,
                 [_analisis(), con_nota, con_nota])

    r = _analizar(c)

    assert r.json()["entrega"]["estado"] == "ANALIZADO"
    assert (c.raiz_expedientes / CARPETA / "02_INFORME_INTERNO"
            / "ALU-260023_E1_v01_INFORME_INTERNO.pdf").is_file()
    assert not (c.raiz_expedientes / CARPETA / "03_FEEDBACK_DOCENTE").exists() or not any(
        (c.raiz_expedientes / CARPETA / "03_FEEDBACK_DOCENTE").iterdir())


def test_guardar_sin_cerrar_la_deja_en_revision_docente(cliente):
    _analizar(cliente)

    r = cliente.post(f"/api/entregas/{cliente.identificador}/revision",
                     json={"decisiones": []})

    assert r.json()["entrega"]["estado"] == "EN_REVISION_DOCENTE"


def test_el_docente_ajusta_la_devolucion(cliente):
    """§16.10: «personaliza el tono»; D-004: el texto aprobado es el suyo."""
    _analizar(cliente)
    suya = _devolucion("Buen trabajo de partida, Ana va por buen camino.").model_dump()

    r = cliente.post(f"/api/entregas/{cliente.identificador}/revision",
                     json={"decisiones": [], "devolucion": suya})

    assert r.status_code == 200
    guardada = cliente.get(f"/api/entregas/{cliente.identificador}/analisis").json()
    assert guardada["devolucion"]["apertura"].startswith("Buen trabajo de partida")


def test_una_devolucion_con_la_nota_no_se_guarda(cliente):
    """§18.1: no mostrar la nota interna en el borrador al alumno."""
    _analizar(cliente)
    con_nota = _devolucion("Tienes un 7 sobre 10.").model_dump()

    r = cliente.post(f"/api/entregas/{cliente.identificador}/revision",
                     json={"decisiones": [], "devolucion": con_nota})

    assert r.status_code == 400
    assert "nota" in r.json()["detail"].lower()
    guardada = cliente.get(f"/api/entregas/{cliente.identificador}/analisis").json()
    assert guardada["devolucion"]["apertura"] == "Has avanzado."


def test_cerrar_guarda_las_versiones_aprobadas_y_dice_donde(cliente):
    """§16.11: «Se guardan las versiones aprobadas»."""
    _analizar(cliente)

    r = cliente.post(f"/api/entregas/{cliente.identificador}/revision", json={
        "decisiones": [], "semaforo_final_docente": "AMBAR", "cerrar": True,
    })

    assert r.json()["entrega"]["estado"] == "APROBADO"
    informe = (cliente.raiz_expedientes / CARPETA / "02_INFORME_INTERNO"
               / "ALU-260023_E1_v01_INFORME_INTERNO_APROBADO.pdf")
    feedback = (cliente.raiz_expedientes / CARPETA / "03_FEEDBACK_DOCENTE"
                / "ALU-260023_E1_v01_FEEDBACK_APROBADO.pdf")
    assert informe.is_file() and feedback.is_file()
    archivos = cliente.get(f"/api/entregas/{cliente.identificador}/archivos").json()
    assert archivos["carpeta"] == str(cliente.raiz_expedientes / CARPETA)
    rutas = {a["clase"]: a["ruta"] for a in archivos["archivos"]}
    assert rutas["informe_aprobado"] == str(informe)
    assert rutas["devolucion_aprobada"] == str(feedback)
    assert rutas["original"].endswith("ALU-260023_E1_v01.pdf")


def test_comunicado_solo_cuando_el_docente_lo_marca_tras_aprobar(cliente):
    """D-004: «el docente lo pega en el Aula Virtual y vuelve a marcar que
    lo comunicó». No antes de aprobar."""
    _analizar(cliente)
    antes = cliente.post(f"/api/entregas/{cliente.identificador}/comunicada")
    assert antes.status_code == 409

    cliente.post(f"/api/entregas/{cliente.identificador}/revision", json={
        "decisiones": [], "semaforo_final_docente": "AMBAR", "cerrar": True,
    })
    r = cliente.post(f"/api/entregas/{cliente.identificador}/comunicada")

    assert r.status_code == 200
    assert r.json()["estado"] == "COMUNICADO"


def test_sin_expediente_se_cierra_igual_y_lo_dice(tmp_path, escribir_pdf, criterios_de_analisis):
    c = _cliente(tmp_path, escribir_pdf, criterios_de_analisis,
                 [_analisis(), _devolucion()], en_expediente=False)
    _analizar(c)

    r = c.post(f"/api/entregas/{c.identificador}/revision", json={
        "decisiones": [], "semaforo_final_docente": "AMBAR", "cerrar": True,
    })

    assert r.json()["entrega"]["estado"] == "APROBADO"
    assert "no está archivada en el expediente" in r.json()["aviso"]


def test_abrir_la_carpeta_de_la_entrega(cliente, monkeypatch):
    """«Abrir la carpeta» lleva a Marcos al sitio exacto del expediente."""
    abiertas = []
    monkeypatch.setattr("backend.api.entregas._abrir_en_el_explorador", abiertas.append)
    _analizar(cliente)

    r = cliente.post(f"/api/entregas/{cliente.identificador}/abrir-carpeta")

    assert r.status_code == 204
    assert abiertas == [cliente.raiz_expedientes / CARPETA]


def test_sin_expediente_no_hay_carpeta_que_abrir(tmp_path, escribir_pdf, criterios_de_analisis):
    c = _cliente(tmp_path, escribir_pdf, criterios_de_analisis,
                 [_analisis(), _devolucion()], en_expediente=False)

    assert c.get(f"/api/entregas/{c.identificador}/archivos").json() == {"carpeta": None, "archivos": []}
    assert c.post(f"/api/entregas/{c.identificador}/abrir-carpeta").status_code == 404


def _cerrar(c):
    return c.post(f"/api/entregas/{c.identificador}/revision", json={
        "decisiones": [], "semaforo_final_docente": "AMBAR", "cerrar": True,
    })


def test_una_devuelta_al_alumno_no_vuelve_atras(cliente):
    """§16.1: COMUNICADO es el final. Volver a confirmar no la devuelve a
    APROBADO ni escribe otro juego de versiones aprobadas."""
    _analizar(cliente)
    _cerrar(cliente)
    cliente.post(f"/api/entregas/{cliente.identificador}/comunicada")

    assert _cerrar(cliente).status_code == 409
    assert _analizar(cliente).status_code == 409
    estado = cliente.get(f"/api/entregas/{cliente.identificador}/analisis").json()["entrega"]["estado"]
    assert estado == "COMUNICADO"
    assert not list((cliente.raiz_expedientes / CARPETA).rglob("*_APROBADO_2.pdf"))


def test_una_aprobada_no_se_vuelve_a_analizar(cliente):
    """Reanalizar sustituiría la corrección que el docente ya aprobó."""
    _analizar(cliente)
    _cerrar(cliente)

    r = _analizar(cliente)

    assert r.status_code == 409
    assert "cerrada" in r.json()["detail"]


def test_una_aprobada_no_se_cambia_sin_volver_a_confirmar(cliente):
    """Lo guardado y la versión aprobada de la carpeta no pueden divergir."""
    _analizar(cliente)
    _cerrar(cliente)

    r = cliente.post(f"/api/entregas/{cliente.identificador}/revision",
                     json={"decisiones": []})

    assert r.status_code == 409


def test_si_los_borradores_no_se_escriben_no_dice_que_existen(cliente, monkeypatch):
    """§16.1: BORRADORES_GENERADOS es «existen las dos salidas». Si el PDF
    no se ha podido generar, la entrega se queda en ANALIZADO y se avisa;
    el análisis ya pagado no se pierde."""
    def falla(**_):
        raise RuntimeError("pymupdf se ha caído")
    monkeypatch.setattr("backend.api.analisis.guardar_salidas", falla)

    r = _analizar(cliente)

    assert r.status_code == 200
    assert r.json()["entrega"]["estado"] == "ANALIZADO"
    assert "no se ha podido dejar el borrador" in r.json()["aviso"]
    assert cliente.get(f"/api/entregas/{cliente.identificador}/analisis").status_code == 200
