"""El registro de todo el alumnado, las incidencias y el estado del vigilante.

El registro es la vista del docente sobre todo el curso: cada alumno activo,
con su estado en cada fase, haya entregado o no. El nombre sale del listado
local de su equipo; Supabase solo conoce el código.
"""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from backend.servicios.vigilante import Incidencia

router = APIRouter(prefix="/api")

FASES = ("E1", "E2", "E3", "FINAL")
POR_REVISAR = {"ANALIZADO", "BORRADORES_GENERADOS", "EN_REVISION_DOCENTE"}
REVISADAS = {"APROBADO", "COMUNICADO"}


class EstadoEnFase(BaseModel):
    entrega_id: str
    estado: str
    semaforo_propuesto: str | None
    semaforo_final: str | None
    version: int
    en_cola: bool


class FilaDeRegistro(BaseModel):
    student_id: str
    nombre: str
    ccaa: str
    centro: str
    ciclo: str
    fases: dict[str, EstadoEnFase | None]


class Resumen(BaseModel):
    analizandose: str | None
    total_cola: int
    por_revisar: int
    incidencias: int
    revisadas: int
    sin_entregar: int


class Avance(BaseModel):
    ccaa: str
    hechas: int
    total: int


class Registro(BaseModel):
    filas: list[FilaDeRegistro]
    resumen: Resumen
    avance: list[Avance]


class EstadoDelVigilante(BaseModel):
    activo: bool
    automatico: bool
    ultima_pasada: datetime | None
    # Por qué falló la última pasada, si falló, y qué carpeta se mira: lo
    # que el docente necesita para saber por qué un trabajo no entra.
    error: str | None = None
    carpeta_vigilada: str | None = None


class Descarte(BaseModel):
    huella: str


def _incidencias(peticion: Request) -> list[Incidencia]:
    """Lo del vigilante y, además, los análisis que fallaron en la cola.

    Un fallo deja de ser incidencia en cuanto la entrega sale de RECIBIDO
    (se reintentó y salió bien, o se cerró): la cola recuerda el resultado,
    pero ya no hay nada que decidir.
    """
    estado_app = peticion.app.state
    vigilante = getattr(estado_app, "vigilante", None)
    lista = vigilante.incidencias() if vigilante is not None else []
    cola = getattr(estado_app, "cola_analisis", None)
    if cola is None:
        return lista
    with cola.candado:
        fallidos = [r for r in cola.resultados if not r.correcto]
    vistos: set[str] = set()
    for r in fallidos:
        if r.id in vistos:
            continue
        vistos.add(r.id)
        entrega = estado_app.almacen.por_id(r.id)
        if entrega is None or entrega.estado != "RECIBIDO":
            continue
        lista.append(Incidencia(
            huella=None, relativa=entrega.nombre_archivo, comunidad="",
            fase=entrega.fase, tipo="analisis_fallido", entrega_id=entrega.id,
            motivo=f"{entrega.codigo_alumno}: el análisis no ha terminado. {r.mensaje}",
        ))
    return lista


@router.get("/registro")
def obtener_registro(peticion: Request, fase: str = "E1") -> Registro:
    fase = fase.strip().upper()
    if fase not in FASES:
        raise HTTPException(status_code=400, detail=f"«{fase}» no es una fase. Son: {', '.join(FASES)}.")
    estado_app = peticion.app.state
    almacen = estado_app.almacen
    listado = estado_app.listado_local
    nombres = listado.todos() if listado is not None else {}

    cola = getattr(estado_app, "cola_analisis", None)
    en_cola: set[str] = set()
    analizandose = None
    total_cola = 0
    if cola is not None:
        estado_cola = cola.estado()
        with cola.candado:
            en_cola = set(cola.pendientes) | ({cola.actual} if cola.actual else set())
        analizandose = estado_cola.actual_codigo
        total_cola = estado_cola.pendientes + (1 if estado_cola.actual else 0)

    semaforos = {s.entrega_id: s for s in almacen.listar_semaforos()}
    # La entrega vigente de cada alumno y fase: la de versión más alta.
    por_alumno: dict[tuple[str, str], object] = {}
    for e in almacen.listar():
        clave = (e.codigo_alumno, e.fase)
        actual = por_alumno.get(clave)
        if actual is None or e.version > actual.version:
            por_alumno[clave] = e

    filas: list[FilaDeRegistro] = []
    por_revisar = revisadas = sin_entregar = 0
    avance: dict[str, list[int]] = {}
    for alumno in almacen.listar_alumnos():
        if alumno.estado_matricula != "ACTIVO":
            continue
        fases: dict[str, EstadoEnFase | None] = {}
        for f in FASES:
            e = por_alumno.get((alumno.student_id, f))
            if e is None:
                fases[f] = None
                continue
            s = semaforos.get(e.id)
            fases[f] = EstadoEnFase(
                entrega_id=e.id, estado=e.estado,
                semaforo_propuesto=s.semaforo_propuesto if s else None,
                semaforo_final=s.semaforo_aprobado if s else None,
                version=e.version, en_cola=e.id in en_cola,
            )
        filas.append(FilaDeRegistro(
            student_id=alumno.student_id, nombre=nombres.get(alumno.student_id, ""),
            ccaa=alumno.ccaa_code, centro=alumno.centro_code,
            ciclo=alumno.ciclo_code, fases=fases,
        ))
        cuenta = avance.setdefault(alumno.ccaa_code, [0, 0])
        cuenta[1] += 1
        pedida = fases[fase]
        if pedida is None:
            sin_entregar += 1
        elif pedida.estado in POR_REVISAR:
            por_revisar += 1
            cuenta[0] += 1
        elif pedida.estado in REVISADAS:
            revisadas += 1
            cuenta[0] += 1

    filas.sort(key=lambda f: (f.ccaa, f.nombre or "~", f.student_id))
    return Registro(
        filas=filas,
        resumen=Resumen(
            analizandose=analizandose, total_cola=total_cola,
            por_revisar=por_revisar, incidencias=len(_incidencias(peticion)),
            revisadas=revisadas, sin_entregar=sin_entregar,
        ),
        avance=[Avance(ccaa=c, hechas=h, total=t) for c, (h, t) in sorted(avance.items())],
    )


@router.get("/incidencias")
def obtener_incidencias(peticion: Request) -> list[Incidencia]:
    return _incidencias(peticion)


@router.post("/incidencias/descartar", status_code=204)
def descartar_incidencia(cuerpo: Descarte, peticion: Request) -> Response:
    vigilante = getattr(peticion.app.state, "vigilante", None)
    if vigilante is None:
        raise HTTPException(status_code=409, detail="El vigilante de bandejas no está en marcha.")
    vigilante.descartar(cuerpo.huella)
    return Response(status_code=204)


@router.get("/vigilante")
def obtener_vigilante(peticion: Request) -> EstadoDelVigilante:
    vigilante = getattr(peticion.app.state, "vigilante", None)
    carpeta = peticion.app.state.configuracion.carpeta_entregas
    carpeta_vigilada = str(carpeta) if carpeta is not None else None
    if vigilante is None:
        return EstadoDelVigilante(
            activo=False, automatico=False, ultima_pasada=None,
            error=(
                "No se están vigilando las carpetas: falta la carpeta de entregas "
                "o la de expedientes en el .env."
            ),
            carpeta_vigilada=carpeta_vigilada,
        )
    return EstadoDelVigilante(
        activo=vigilante.activo, automatico=vigilante.automatico,
        ultima_pasada=vigilante.ultima_pasada, error=vigilante.ultimo_error,
        carpeta_vigilada=carpeta_vigilada,
    )
