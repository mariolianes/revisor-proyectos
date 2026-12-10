"""La cola de análisis: las entregas confirmadas se analizan una detrás de otra.

El docente confirma cada trabajo uno a uno -esa decisión es suya y no se
agrupa-, y después pide que se analicen todas las que están listas. Desde
ahí el programa las va mandando al motor **de una en una**, sin que tenga
que pulsar «Analizar» en cada ficha ni esperar delante de la pantalla.

Lo que no cambia respecto a analizar a mano:

- **La pregunta de protección de datos se hace igual**, una vez para la
  cola entera, antes de que salga nada. Sin esa confirmación la cola no
  arranca.
- **Cada análisis pasa por el mismo camino que el botón de la ficha**
  (`analizar` de `backend/api/analisis.py`): las mismas guardas -conflicto
  de versión, análisis ya en curso-, el mismo guardado y los mismos avisos.
  Aquí no hay una segunda forma de analizar.
- **Un fallo no detiene la cola**: se apunta el motivo, la entrega sigue
  lista para analizarse otra vez, y la cola pasa a la siguiente.

Se puede parar en cualquier momento: la que está en marcha termina -cortarla
a medias tiraría lo que ya se ha pagado- y las demás se quedan sin analizar.
"""

from __future__ import annotations

import threading
from types import SimpleNamespace

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from backend.api.analisis import (
    AVISO_PROTECCION_DATOS,
    ConfirmacionDeAnalisis,
    analizar,
)
from backend.persistencia.modelos import CONFLICTO_DE_VERSION
from tools.calibrar import proteccion_datos_pendiente

router = APIRouter(prefix="/api")


class PeticionDeCola(BaseModel):
    confirmo_datos_reales: bool = False


class ResultadoEnCola(BaseModel):
    id: str
    codigo_alumno: str
    fase: str
    correcto: bool
    mensaje: str = ""


class EstadoDeCola(BaseModel):
    en_marcha: bool
    actual: str | None = None
    actual_codigo: str | None = None
    pendientes: int
    total: int
    resultados: list[ResultadoEnCola]


class _Cola:
    def __init__(self) -> None:
        self.candado = threading.Lock()
        self.pendientes: list[str] = []
        self.actual: str | None = None
        self.actual_codigo: str | None = None
        self.total = 0
        self.resultados: list[ResultadoEnCola] = []
        self.hilo: threading.Thread | None = None

    def estado(self) -> EstadoDeCola:
        with self.candado:
            return EstadoDeCola(
                en_marcha=self.actual is not None or bool(self.pendientes),
                actual=self.actual,
                actual_codigo=self.actual_codigo,
                pendientes=len(self.pendientes),
                total=self.total,
                resultados=list(self.resultados),
            )


def _cola(app) -> _Cola:
    cola = getattr(app.state, "cola_analisis", None)
    if cola is None:
        cola = _Cola()
        app.state.cola_analisis = cola
    return cola


def analizables(almacen) -> list:
    """Las entregas listas para analizar: recibidas, sin bloqueo y sin un
    conflicto de versión por resolver."""
    return [
        e for e in almacen.listar()
        if e.estado == "RECIBIDO"
        and not getattr(e, "motivo_bloqueo", None)
        and getattr(e, "marca_admision", None) != CONFLICTO_DE_VERSION
    ]


def _trabajar(app, cola: _Cola) -> None:
    peticion = SimpleNamespace(app=app)
    while True:
        with cola.candado:
            if not cola.pendientes:
                cola.actual = None
                cola.actual_codigo = None
                return
            identificador = cola.pendientes.pop(0)
            entrega = app.state.almacen.por_id(identificador)
            cola.actual = identificador
            cola.actual_codigo = entrega.codigo_alumno if entrega else None
        codigo = entrega.codigo_alumno if entrega else "?"
        fase = entrega.fase if entrega else "?"
        try:
            analizar(
                identificador, peticion,
                ConfirmacionDeAnalisis(confirmo_datos_reales=True),
            )
            resultado = ResultadoEnCola(
                id=identificador, codigo_alumno=codigo, fase=fase,
                correcto=True,
            )
        except HTTPException as fallo:
            resultado = ResultadoEnCola(
                id=identificador, codigo_alumno=codigo, fase=fase,
                correcto=False, mensaje=str(fallo.detail),
            )
        except Exception as fallo:  # la cola sigue con la siguiente
            resultado = ResultadoEnCola(
                id=identificador, codigo_alumno=codigo, fase=fase,
                correcto=False, mensaje=f"Fallo inesperado: {fallo}",
            )
        with cola.candado:
            cola.resultados.append(resultado)


def encolar(app, ids: list[str]) -> None:
    """Añade entregas a la cola y la arranca si estaba parada.

    La usan el botón de la pantalla y el vigilante de bandejas. Una entrega
    que ya está en la cola o en curso no se repite.
    """
    cola = _cola(app)
    with cola.candado:
        ocupada = cola.actual is not None or bool(cola.pendientes)
        if not ocupada:
            cola.resultados = []
            cola.total = 0
        ya = set(cola.pendientes) | ({cola.actual} if cola.actual else set())
        anadidas = [i for i in ids if i not in ya]
        cola.pendientes.extend(anadidas)
        cola.total += len(anadidas)
        if cola.pendientes and (cola.hilo is None or not cola.hilo.is_alive()):
            cola.hilo = threading.Thread(
                target=_trabajar, args=(app, cola), daemon=True,
                name="cola-de-analisis",
            )
            cola.hilo.start()


@router.get("/cola")
def obtener_cola(peticion: Request) -> EstadoDeCola:
    return _cola(peticion.app).estado()


@router.post("/cola")
def lanzar_cola(cuerpo: PeticionDeCola, peticion: Request) -> EstadoDeCola:
    """Mete en la cola todas las entregas listas para analizar y la arranca."""
    app = peticion.app
    if app.state.configuracion.carpeta_entregas is None:
        raise HTTPException(
            status_code=409, detail="No hay carpeta de entregas configurada."
        )
    if (
        proteccion_datos_pendiente(app.state.raiz)
        and app.state.proveedor.nombre != "simulado"
        and not cuerpo.confirmo_datos_reales
    ):
        raise HTTPException(status_code=428, detail=AVISO_PROTECCION_DATOS)

    encolar(app, [e.id for e in analizables(app.state.almacen)])
    return _cola(app).estado()


@router.post("/cola/parar")
def parar_cola(peticion: Request) -> EstadoDeCola:
    """Vacía lo que falta. La que está en marcha termina."""
    cola = _cola(peticion.app)
    with cola.candado:
        cola.total -= len(cola.pendientes)
        cola.pendientes = []
    return cola.estado()
