"""La cola de análisis: confirmadas una a una, analizadas una detrás de otra."""

import time
from pathlib import Path

import pytest

from backend.analisis.proveedor import ProveedorSimulado
from tests.backend.test_api_analisis import (
    CITA, _ProveedorNoSimulado, _analisis, _crear_cliente, entregas,
    _devolucion,
)

ARCHIVOS = ["AF023_DAM_E2_20260115_v1.pdf", "AF024_DAM_E2_20260115_v1.pdf"]


def _esperar(cliente, segundos: float = 10.0) -> dict:
    limite = time.time() + segundos
    while time.time() < limite:
        estado = cliente.get("/api/cola").json()
        if not estado["en_marcha"]:
            return estado
        time.sleep(0.05)
    raise AssertionError("la cola no ha terminado")


def _preparar(criterios_de_analisis, entregas, escribir_pdf, proveedor):
    for nombre in ARCHIVOS:
        escribir_pdf(entregas / nombre, [[
            "1. Introduccion", "El proyecto describe un sistema.",
            "5. Presupuesto", f"{CITA} en total.",
        ]])
    c = _crear_cliente(criterios_de_analisis, entregas, proveedor)
    ids = []
    for nombre in ARCHIVOS:
        codigo = nombre.split("_")[0]
        c.post("/api/entregas", json={
            "nombre_archivo": nombre, "codigo_alumno": codigo,
            "ciclo": "DAM", "fase": "E2", "version": 1,
        })
    ids = [e["id"] for e in c.get("/api/entregas").json()]
    return c, ids


def test_la_cola_analiza_todas_las_confirmadas(
    criterios_de_analisis, entregas, escribir_pdf
) -> None:
    proveedor = ProveedorSimulado(
        respuestas=[_analisis(), _devolucion(), _analisis(), _devolucion()]
    )
    c, ids = _preparar(criterios_de_analisis, entregas, escribir_pdf, proveedor)

    r = c.post("/api/cola", json={})
    assert r.status_code == 200
    assert r.json()["total"] == 2

    estado = _esperar(c)
    assert [x["correcto"] for x in estado["resultados"]] == [True, True]
    for ident in ids:
        assert c.app.state.almacen.correccion_de(ident) is not None


def test_sin_confirmar_la_proteccion_de_datos_no_sale_nada(
    criterios_de_analisis, entregas, escribir_pdf
) -> None:
    proveedor = _ProveedorNoSimulado(respuestas=[_analisis(), _devolucion()])
    c, _ = _preparar(criterios_de_analisis, entregas, escribir_pdf, proveedor)

    r = c.post("/api/cola", json={})

    assert r.status_code == 428
    assert proveedor.llamadas == []
    assert c.get("/api/cola").json()["en_marcha"] is False


def test_un_fallo_no_detiene_la_cola(
    criterios_de_analisis, entregas, escribir_pdf
) -> None:
    # Sin respuestas programadas para el segundo: el simulado falla.
    proveedor = ProveedorSimulado(respuestas=[_analisis(), _devolucion()])
    c, ids = _preparar(criterios_de_analisis, entregas, escribir_pdf, proveedor)

    c.post("/api/cola", json={})
    estado = _esperar(c)

    assert len(estado["resultados"]) == 2
    assert estado["resultados"][0]["correcto"] is True
    assert estado["resultados"][1]["correcto"] is False
    assert estado["resultados"][1]["mensaje"]


def test_lo_ya_analizado_no_vuelve_a_la_cola(
    criterios_de_analisis, entregas, escribir_pdf
) -> None:
    proveedor = ProveedorSimulado(
        respuestas=[_analisis(), _devolucion(), _analisis(), _devolucion()]
    )
    c, _ = _preparar(criterios_de_analisis, entregas, escribir_pdf, proveedor)
    c.post("/api/cola", json={})
    _esperar(c)

    r = c.post("/api/cola", json={})

    assert r.json()["total"] == 0
    assert len(proveedor.llamadas) == 4
