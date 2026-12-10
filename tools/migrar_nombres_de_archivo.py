"""Saca de la base de datos el nombre de archivo que puso el alumno.

Hasta el 2026-12-10 una entrega guardaba en `nombre_archivo` la ruta de la
bandeja, y el alumno nombra el archivo con su nombre: ese nombre acababa en
Supabase (la entrega, el informe guardado y el registro de auditoría). Esta
herramienta pasa cada entrega antigua a su copia del expediente
(`02_EXPEDIENTES_ALUMNOS/ALU-…/…/ALU-…_E1_v01.pdf`), que no lleva nada
personal.

    python tools/migrar_nombres_de_archivo.py              # solo cuenta
    python tools/migrar_nombres_de_archivo.py --confirmo   # cambia

En el equipo del docente, sin Python:

    RevisorDeProyectos.exe --migrar-nombres
    RevisorDeProyectos.exe --migrar-nombres --confirmo

Antes de escribir nada guarda una copia de lo que va a cambiar en
`datos-locales/copia-antes-de-migrar-<fecha>.json`, en su equipo. Se puede
pasar dos veces: la segunda no encuentra nada que cambiar. Si el archivo
original ya no está en la bandeja, esa entrega se deja como estaba y se
lista al final.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.configuracion import Configuracion  # noqa: E402
from backend.expedientes.estructura import cargar_estructura  # noqa: E402
from backend.servicios.lectura_objetiva import PREFIJO_EXPEDIENTES, localizar  # noqa: E402
from backend.servicios.propuesta_bandeja import archivar_en_expediente  # noqa: E402


@dataclass
class ResultadoDeMigracion:
    pendientes: int = 0
    cambiadas: int = 0
    sin_original: list[str] = field(default_factory=list)
    copia: Path | None = None
    error: str | None = None


def migrar(almacen, configuracion: Configuracion, raiz: Path, *, confirmo: bool) -> ResultadoDeMigracion:
    resultado = ResultadoDeMigracion()
    antiguas = [
        e for e in almacen.listar()
        if not e.nombre_archivo.startswith(PREFIJO_EXPEDIENTES)
    ]
    resultado.pendientes = len(antiguas)
    if not confirmo or not antiguas:
        return resultado
    if (configuracion.carpeta_entregas is None or configuracion.raiz_expedientes is None
            or configuracion.datos_locales is None):
        resultado.error = (
            "Faltan carpetas en el .env (entregas, expedientes o datos locales): "
            "no se ha cambiado nada."
        )
        return resultado

    # La copia primero: si algo sale mal a medias, lo de antes está aquí.
    correcciones = {}
    for e in antiguas:
        c = almacen.correccion_de(e.id)
        if c is not None:
            correcciones[e.id] = c.informe.model_dump(mode="json")
    copia = configuracion.datos_locales / (
        f"copia-antes-de-migrar-{datetime.now():%Y%m%d-%H%M%S}.json"
    )
    copia.write_text(json.dumps({
        "entregas": [e.model_dump(mode="json") for e in antiguas],
        "correcciones": correcciones,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    resultado.copia = copia

    cfg = cargar_estructura(raiz)
    for e in antiguas:
        origen = localizar(
            configuracion.carpeta_entregas, e.nombre_archivo,
            configuracion.raiz_expedientes,
        )
        if origen is None:
            resultado.sin_original.append(e.id)
            continue
        nuevo = archivar_en_expediente(
            origen=origen, raiz_repositorio=raiz,
            raiz_expedientes=configuracion.raiz_expedientes, cfg=cfg,
            student_id=e.codigo_alumno, fase=e.fase, version=e.version,
        )
        if nuevo is None:
            resultado.sin_original.append(e.id)
            continue
        almacen.actualizar_nombre_archivo(e.id, nuevo)
        almacen.reescribir_archivo_del_informe(e.id, nuevo)
        resultado.cambiadas += 1
    return resultado


def main(argv: list[str]) -> int:
    from backend.configuracion import cargar
    from backend.empaquetado import raiz_de_recursos
    from backend.persistencia import crear_almacen

    confirmo = "--confirmo" in argv
    raiz = raiz_de_recursos()
    configuracion = cargar(raiz)
    almacen = crear_almacen(configuracion)
    if not getattr(almacen, "es_duradero", False):
        print("No hay credenciales de Supabase en el .env: no hay nada guardado que limpiar.")
        return 1
    r = migrar(almacen, configuracion, raiz, confirmo=confirmo)
    if r.error:
        print(r.error)
        return 1
    if not confirmo:
        print(f"Hay {r.pendientes} entregas guardadas con el nombre del archivo original.")
        if r.pendientes:
            print("Para cambiarlas, vuelve a ejecutarlo añadiendo --confirmo.")
        return 0
    if r.copia:
        print(f"Copia de seguridad: {r.copia}")
    print(f"Cambiadas: {r.cambiadas} de {r.pendientes}.")
    if r.sin_original:
        print(
            f"{len(r.sin_original)} no se han podido cambiar porque el archivo "
            "original ya no está en su bandeja. Vuelve a dejarlo donde estaba y "
            "ejecuta esto otra vez. Entregas: " + ", ".join(r.sin_original)
        )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
