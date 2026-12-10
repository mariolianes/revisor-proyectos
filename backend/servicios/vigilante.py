"""El vigilante de bandejas: el docente suelta los trabajos y el sistema actúa.

Mientras el programa está abierto, cada pocos segundos mira las carpetas
`PENDIENTES` de cada comunidad y fase. Lo que la escalera determinista
identifica con seguridad (`identificar()` devuelve un alumno: identificador
de plataforma, nombre completo único en la comunidad o nombre parcial
confirmado por la portada) se registra, se archiva en el expediente y entra
en la cola de análisis. Todo lo demás se queda como **incidencia**, con su
motivo, para que el docente decida.

Es el cambio de D-009 que decidió Mario el 2026-12-10, pendiente de que Marcos
lo ratifique: con `REVISOR_IDENTIFICACION_AUTOMATICA=no` el vigilante no
registra nada solo y todo espera su confirmación, como antes.

Lo que el vigilante **no** hace:

- No mueve ni borra nada de las bandejas (§18.1). Incidencias es una vista.
- No decide por parecido: lo que la escalera no da por seguro no se asigna.
- No analiza: solo encola. El análisis va de uno en uno por la cola.
- No evalúa: confirmar la evaluación es siempre del docente (§13).
"""

from __future__ import annotations

import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Literal

from pydantic import BaseModel

from backend.configuracion import Configuracion
from backend.expedientes.estructura import cargar_estructura
from backend.extraccion import _huella
from backend.extraccion.lectura import PdfIlegible
from backend.persistencia.modelos import CONFLICTO_DE_VERSION
from backend.servicios.admision import _problema_del_archivo
from backend.servicios.bandejas import archivos_pendientes, carpetas_en_pendientes
from backend.servicios.descartes import Descartes
from backend.servicios.propuesta_bandeja import proponer
from backend.servicios.registro_entregas import registrar_entrega
from backend.vigilancia.carpeta import ArchivoVisto
from backend.vigilancia.nombres import deducir

# Un archivo modificado hace menos de esto puede estar copiándose todavía:
# registrarlo con la huella de medio archivo sería registrar otro archivo.
SEGUNDOS_DE_ESPERA = 5.0

TipoDeIncidencia = Literal[
    "sin_identificar", "no_admisible", "conflicto_version",
    "analisis_fallido", "bloqueada",
]


class Incidencia(BaseModel):
    huella: str | None
    relativa: str
    comunidad: str
    fase: str
    motivo: str
    tipo: TipoDeIncidencia
    entrega_id: str | None = None
    codigo_propuesto: str | None = None
    ciclo_propuesto: str | None = None
    version_propuesta: int | None = None


class ResumenDePasada(BaseModel):
    registradas: list[str] = []
    incidencias: list[Incidencia] = []
    esperando: list[str] = []


def _relativa(ruta: Path, carpeta_entregas: Path) -> str:
    """La ruta dentro de la carpeta de entregas; la completa si no cuelga de ella."""
    try:
        return ruta.relative_to(carpeta_entregas).as_posix()
    except ValueError:
        return ruta.as_posix()


class Vigilante:
    def __init__(
        self,
        *,
        configuracion: Configuracion,
        raiz: Path,
        almacen,
        listado,
        descartes: Descartes | None,
        encolar: Callable[[list[str]], None],
        reloj: Callable[[], float] = time.time,
    ) -> None:
        self._configuracion = configuracion
        self._raiz = raiz
        self._almacen = almacen
        self._listado = listado
        self._descartes = descartes
        self._encolar = encolar
        self._reloj = reloj
        self._huellas: dict[tuple[str, int, float], str] = {}
        self._tamanos: dict[str, int] = {}
        self._incidencias: list[Incidencia] = []
        self._candado = threading.Lock()
        self._hilo: threading.Thread | None = None
        self._parar = threading.Event()
        self.ultima_pasada: datetime | None = None
        # Por qué falló la última pasada entera, si falló: se enseña en
        # pantalla. Callarlo es dejar al docente soltando trabajos que no entran.
        self.ultimo_error: str | None = None

    # --- Lo que ven los demás ------------------------------------------------

    @property
    def automatico(self) -> bool:
        return self._configuracion.identificacion_automatica

    @property
    def activo(self) -> bool:
        return self._hilo is not None and self._hilo.is_alive()

    def incidencias(self) -> list[Incidencia]:
        with self._candado:
            return [
                i for i in self._incidencias
                if not (i.huella and self._descartes and self._descartes.esta(i.huella))
            ]

    def descartar(self, huella: str) -> None:
        if self._descartes is not None:
            self._descartes.descartar(huella)

    # --- El hilo -------------------------------------------------------------

    def arrancar(self, intervalo_s: float = 10.0) -> None:
        if self.activo:
            return
        self._parar.clear()

        def bucle() -> None:
            while not self._parar.is_set():
                self.pasada_vigilada()
                self._parar.wait(intervalo_s)

        self._hilo = threading.Thread(
            target=bucle, daemon=True, name="vigilante-de-bandejas",
        )
        self._hilo.start()

    def parar(self) -> None:
        self._parar.set()

    # --- Una pasada ----------------------------------------------------------

    def pasada_vigilada(self) -> None:
        """Una pasada que, si falla entera (la base de datos caída, por
        ejemplo), no detiene las siguientes y deja dicho por qué."""
        try:
            self.pasada()
        except Exception as fallo:  # noqa: BLE001 - se cuenta en pantalla
            self.ultimo_error = f"{type(fallo).__name__}: {fallo}"
        else:
            self.ultimo_error = None

    def pasada(self) -> ResumenDePasada:
        configuracion = self._configuracion
        resumen = ResumenDePasada()
        if configuracion.carpeta_entregas is None or configuracion.raiz_expedientes is None:
            return resumen
        cfg = cargar_estructura(self._raiz)
        alumnos = self._almacen.listar_alumnos()
        nombres = self._listado.todos() if self._listado is not None else {}
        entregas = self._almacen.listar()
        conocidas = {e.huella for e in entregas}
        ahora = self._reloj()

        for ruta, comunidad, fase in carpetas_en_pendientes(cfg, configuracion.raiz_expedientes):
            resumen.incidencias.append(Incidencia(
                huella=None, relativa=_relativa(ruta, configuracion.carpeta_entregas),
                comunidad=comunidad, fase=fase, tipo="no_admisible",
                motivo=(
                    f"«{ruta.name}» es una carpeta, y el programa solo recoge los "
                    "trabajos sueltos dentro de PENDIENTES. Saca los archivos de "
                    "esa carpeta, déjalos sueltos en PENDIENTES y borra la carpeta vacía."
                ),
            ))

        for ruta, comunidad, fase in archivos_pendientes(cfg, configuracion.raiz_expedientes):
            relativa = _relativa(ruta, configuracion.carpeta_entregas)
            try:
                estado = ruta.stat()
            except OSError:
                continue
            anterior = self._tamanos.get(relativa)
            self._tamanos[relativa] = estado.st_size
            if ahora - estado.st_mtime < SEGUNDOS_DE_ESPERA or (
                anterior is not None and anterior != estado.st_size
            ):
                resumen.esperando.append(relativa)
                continue

            def incidencia(tipo: TipoDeIncidencia, motivo: str, huella=None, **extra) -> None:
                resumen.incidencias.append(Incidencia(
                    huella=huella, relativa=relativa, comunidad=comunidad,
                    fase=fase, motivo=motivo, tipo=tipo, **extra,
                ))

            clave = (relativa, estado.st_size, estado.st_mtime)
            huella = self._huellas.get(clave)
            if huella is None:
                try:
                    huella = _huella(ruta)
                except OSError as fallo:
                    # Un archivo que no se deja leer no frena a los demás.
                    incidencia("no_admisible", (
                        f"«{ruta.name}» no se puede leer ahora mismo: puede estar "
                        "abierto en otro programa o sincronizándose (OneDrive). "
                        f"Ciérralo y volverá a intentarse solo. ({fallo})"
                    ))
                    continue
                self._huellas[clave] = huella
            if huella in conocidas or (self._descartes and self._descartes.esta(huella)):
                continue

            problema = _problema_del_archivo(ruta, cfg, fase == "DEFENSA")
            if problema is not None:
                incidencia("no_admisible", f"«{ruta.name}» no entra: {problema[1]}", huella)
                continue

            try:
                visto = proponer(
                    ArchivoVisto(
                        nombre=relativa, ruta=ruta,
                        modificado_en=datetime.fromtimestamp(estado.st_mtime),
                        propuesta=deducir(ruta.name),
                    ),
                    cfg=cfg, alumnos=alumnos, nombres=nombres, entregas=entregas,
                )
            except Exception as fallo:  # noqa: BLE001 - uno raro no frena a los demás
                incidencia("sin_identificar", (
                    f"«{ruta.name}» no se ha podido leer para saber de quién es: {fallo}"
                ), huella)
                continue
            p = visto.propuesta
            if not p.codigo_alumno or not self.automatico:
                incidencia(
                    "sin_identificar", p.motivo, huella,
                    codigo_propuesto=p.codigo_alumno, ciclo_propuesto=p.ciclo,
                    version_propuesta=p.version,
                )
                continue

            conflicto = (p.version or 1) > 1
            try:
                registro = registrar_entrega(
                    origen=ruta, relativa=relativa, codigo_alumno=p.codigo_alumno,
                    ciclo=p.ciclo or "", fase=p.fase or fase, version=p.version or 1,
                    modalidad=None, configuracion=configuracion, raiz=self._raiz,
                    almacen=self._almacen,
                    marca_admision=CONFLICTO_DE_VERSION if conflicto else None,
                )
            except PdfIlegible as fallo:
                incidencia("no_admisible", f"«{ruta.name}» no se puede leer: {fallo}", huella)
                continue
            except Exception as fallo:
                incidencia("sin_identificar", f"«{ruta.name}» no se ha podido registrar: {fallo}", huella)
                continue

            entrega = registro.entrega
            entregas.append(entrega)
            conocidas.add(entrega.huella)
            if entrega.marca_admision == CONFLICTO_DE_VERSION:
                incidencia(
                    "conflicto_version",
                    f"{entrega.codigo_alumno} ya tenía una entrega de {entrega.fase}: "
                    f"esta es la versión {entrega.version}. Elige cuál vale antes de analizar.",
                    huella, entrega_id=entrega.id,
                )
                continue
            resumen.registradas.append(entrega.id)

        if resumen.registradas:
            self._encolar(list(resumen.registradas))
        # Los conflictos de versión siguen siendo incidencia hasta que el
        # docente elige: se recalculan de lo registrado, no solo de esta pasada.
        pendientes_de_version = [
            Incidencia(
                huella=e.huella, relativa=e.nombre_archivo, comunidad="",
                fase=e.fase, tipo="conflicto_version", entrega_id=e.id,
                motivo=(
                    f"{e.codigo_alumno} tiene más de una versión de {e.fase}. "
                    "Elige cuál vale antes de analizar."
                ),
            )
            for e in self._almacen.listar()
            if e.marca_admision == CONFLICTO_DE_VERSION
            and not any(i.entrega_id == e.id for i in resumen.incidencias)
        ]
        with self._candado:
            self._incidencias = resumen.incidencias + pendientes_de_version
        self.ultima_pasada = datetime.now()
        return resumen
