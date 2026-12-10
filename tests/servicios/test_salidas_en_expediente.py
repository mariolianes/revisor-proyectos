"""Las dos salidas del §17 se guardan en la carpeta de su entrega.

Maestro §15.2 (la carpeta de cada entrega guarda «entrada, borradores y
versión aprobada»), §15.3 (sufijos INFORME_INTERNO, FEEDBACK_BORRADOR,
APROBADO), §16.11 (al cerrar se guardan las versiones aprobadas), §18.1 (la
nota interna no va en el borrador al alumno), §19 (códigos, no nombres) y
decisiones#8 (nada se borra ni se sobrescribe). Datos inventados.
"""

from datetime import datetime
from pathlib import Path

import pymupdf
import pytest

from backend.analisis.contrato import Evidencia
from backend.analisis.verificacion import ValoracionVerificada
from backend.expedientes.estructura import cargar_estructura
from backend.persistencia.modelos import EntregaRegistrada
from backend.salidas.borrador import Devolucion
from backend.salidas.informe import Informe
from backend.servicios.salidas_en_expediente import (
    SinCarpetaDeExpediente,
    guardar_salidas,
)

RAIZ = Path(__file__).resolve().parents[2]
ORIGINAL = "02_EXPEDIENTES_ALUMNOS/ALU-260023/02_ENTREGA_1/00_ORIGINAL/ALU-260023_E1_v01.pdf"
CARPETA = "02_EXPEDIENTES_ALUMNOS/ALU-260023/02_ENTREGA_1"


def _entrega(nombre_archivo: str = ORIGINAL) -> EntregaRegistrada:
    return EntregaRegistrada(
        id="e-1", codigo_alumno="ALU-260023", ciclo="AYF", fase="E1", version=1,
        nombre_archivo=nombre_archivo, huella="h" * 64,
        version_criterios="v2026-2027", estado="BORRADORES_GENERADOS", motivo_bloqueo=None,
        recibida_en=datetime(2026, 12, 10, 10, 0),
    )


def _informe(**cambios) -> Informe:
    valoracion = ValoracionVerificada(
        dimension="D02", nivel="EN_DESARROLLO", prioridad="P2",
        evidencia=Evidencia(cita="El sector cooperativo pesa en la region.", apartado="2"),
        observacion="Identifica el informe sectorial que citas.",
        evidencia_localizada=True,
    )
    datos = dict(
        identificacion={
            "alumno": "ALU-260023", "ciclo": "AYF", "fase": "E1", "version": "1",
            "archivo": "Ana_Ejemplo_Prueba_Proyecto.pdf", "criterios": "v2026-2027",
        },
        control_administrativo=["Entregado dentro de plazo."],
        resumen="Semáforo propuesto: AMBAR. 1 prioridad verificada.",
        sintesis_provisional="Buen arranque; falta concretar las fuentes.",
        valoraciones=[valoracion], fortalezas=[], prioridades=[valoracion],
        prioridades_descartadas=[], dudas=["¿Qué informe sectorial usa?"],
        indicios=[], reparos=[], dimensiones_ausentes=[],
        semaforo_propuesto="AMBAR", semaforo_final_docente=None,
        recomendacion="Aplicar cambios antes de cerrar la siguiente fase",
        nota_propuesta_sistema=6.5, estado_nota="propuesta",
        version_rubrica=None, ponderaciones_nota=None,
        nota_final_docente=None, motivo_modificacion_nota=None, motor="simulado",
    )
    datos.update(cambios)
    return Informe(**datos)


def _devolucion() -> Devolucion:
    return Devolucion(
        apertura="Has planteado un proyecto con un sector concreto.",
        fortalezas=["La justificación se apoya en un problema real."],
        acciones=["Cita el informe sectorial con su fecha."],
        cierre="Con ese ajuste, la base queda firme.",
    )


@pytest.fixture
def raiz_expedientes(tmp_path: Path) -> Path:
    original = tmp_path / ORIGINAL
    original.parent.mkdir(parents=True)
    original.write_bytes(b"%PDF-original")
    return tmp_path


def _texto(ruta: Path) -> str:
    with pymupdf.open(ruta) as documento:
        # Los saltos de línea del PDF no son parte del texto.
        return " ".join(" ".join(
            pagina.get_text(flags=pymupdf.TEXT_DEHYPHENATE) for pagina in documento
        ).split())


def _guardar(raiz_expedientes, **cambios):
    datos = dict(
        entrega=_entrega(), informe=_informe(), devolucion=_devolucion(),
        aprobadas=False, raiz_expedientes=raiz_expedientes,
        cfg=cargar_estructura(RAIZ),
    )
    datos.update(cambios)
    return guardar_salidas(**datos)


def test_los_borradores_quedan_en_la_carpeta_de_la_entrega(raiz_expedientes):
    escritas = _guardar(raiz_expedientes)

    assert escritas == [
        f"{CARPETA}/02_INFORME_INTERNO/ALU-260023_E1_v01_INFORME_INTERNO.pdf",
        f"{CARPETA}/03_FEEDBACK_DOCENTE/ALU-260023_E1_v01_FEEDBACK_BORRADOR.pdf",
    ]
    informe = _texto(raiz_expedientes / escritas[0])
    assert "ALU-260023" in informe
    assert "AMBAR" in informe
    assert "Identifica el informe sectorial que citas." in informe
    assert "El sector cooperativo pesa en la region." in informe
    devolucion = _texto(raiz_expedientes / escritas[1])
    assert "Cita el informe sectorial con su fecha." in devolucion


def test_el_informe_lleva_los_siete_bloques_del_17_1(raiz_expedientes):
    (informe, _) = _guardar(raiz_expedientes)
    texto = _texto(raiz_expedientes / informe)

    for bloque in ("Cabecera", "Control previo", "Resumen", "Dimensiones",
                   "Continuidad", "Decisiones", "Resultado"):
        assert bloque in texto, bloque


def test_las_versiones_aprobadas_llevan_su_sufijo(raiz_expedientes):
    escritas = _guardar(
        raiz_expedientes, aprobadas=True,
        informe=_informe(semaforo_final_docente="AMBAR"),
    )

    assert escritas == [
        f"{CARPETA}/02_INFORME_INTERNO/ALU-260023_E1_v01_INFORME_INTERNO_APROBADO.pdf",
        f"{CARPETA}/03_FEEDBACK_DOCENTE/ALU-260023_E1_v01_FEEDBACK_APROBADO.pdf",
    ]
    assert "Semáforo final del docente: AMBAR" in _texto(raiz_expedientes / escritas[0])


def test_la_nota_interna_no_va_en_la_devolucion(raiz_expedientes):
    (informe, devolucion) = _guardar(raiz_expedientes)

    assert "6,5" in _texto(raiz_expedientes / informe)
    texto = _texto(raiz_expedientes / devolucion)
    assert "6,5" not in texto and "6.5" not in texto
    assert "nota" not in texto.lower()


def test_no_aparece_el_nombre_del_archivo_original(raiz_expedientes):
    """§19: códigos de alumno en los archivos del sistema. El nombre con que
    llegó el trabajo puede llevar el del alumno."""
    for ruta in _guardar(raiz_expedientes):
        assert "Ana_Ejemplo" not in _texto(raiz_expedientes / ruta)


def test_nada_se_pisa(raiz_expedientes):
    primera = _guardar(raiz_expedientes)
    antes = (raiz_expedientes / primera[0]).read_bytes()

    segunda = _guardar(raiz_expedientes)

    assert segunda[0].endswith("ALU-260023_E1_v01_INFORME_INTERNO_2.pdf")
    assert segunda[1].endswith("ALU-260023_E1_v01_FEEDBACK_BORRADOR_2.pdf")
    assert (raiz_expedientes / primera[0]).read_bytes() == antes
    assert (raiz_expedientes / ORIGINAL).read_bytes() == b"%PDF-original"


def test_sin_devolucion_solo_se_guarda_el_informe(raiz_expedientes):
    escritas = _guardar(raiz_expedientes, devolucion=None)

    assert escritas == [f"{CARPETA}/02_INFORME_INTERNO/ALU-260023_E1_v01_INFORME_INTERNO.pdf"]


def test_una_entrega_fuera_del_expediente_no_tiene_donde_guardar(raiz_expedientes):
    with pytest.raises(SinCarpetaDeExpediente):
        _guardar(raiz_expedientes, entrega=_entrega("AND_ANDALUCIA/E01/PENDIENTES/x.pdf"))
    with pytest.raises(SinCarpetaDeExpediente):
        _guardar(None)
