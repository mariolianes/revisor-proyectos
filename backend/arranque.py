"""Lo que el programa deja listo antes de abrir la primera pantalla.

Hasta el 2026-12-09 las carpetas de trabajo se creaban a mano, con
`tools/crear_estructura_expedientes.py --base --confirmo`. Para el docente,
que recibe un ejecutable y no tiene Python, eso era un paso imposible: el
programa arrancaba, `backend.configuracion.cargar` descartaba las carpetas
por no existir, y lo primero que veía eran avisos rojos sobre carpetas que
nadie le había dicho que creara.

Ahora, al arrancar:

1. Si no hay `.env` al lado del ejecutable y sí hay un `.env.example`, se
   copia. Lleva rutas relativas a la carpeta del programa, así que funciona
   donde se descomprima, y claves vacías: arranca en modo simulado y lo dice.
2. Las tres carpetas del `.env` -raíz de expedientes, bandeja de entregas y
   datos locales- se crean si faltan.
3. Sobre la raíz de expedientes se construye la estructura fija del curso:
   las ocho carpetas de primer nivel y la bandeja PENDIENTES e INCIDENCIAS
   de cada comunidad y fase. Es idempotente: lo que ya existe no se toca.

Lo que NO se crea aquí son los expedientes de alumno. Esos los crea la
admisión, uno a uno, cuando un trabajo ya identificado entra en él
(`backend/servicios/admision.py`): crearlos en bloque al importar el listado
serían cientos de carpetas vacías de gente que quizá nunca entregue.

Las mismas guardas que antes: nada se crea dentro del repositorio
(`revisar_carpeta`), y nada se borra nunca.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from backend.configuracion import (
    CARPETA,
    DATOS_LOCALES,
    RAIZ_EXPEDIENTES,
    _leer_env,
    _resolver,
)


def _dentro_de(raiz: Path, ruta: Path) -> bool:
    raiz, ruta = raiz.resolve(), ruta.resolve()
    return ruta == raiz or raiz in ruta.parents


def copiar_env_de_ejemplo(carpeta: Path) -> bool:
    """Crea `.env` a partir de `.env.example` si falta. True si lo ha creado.

    Nunca sobrescribe: si ya hay un `.env`, son las claves del docente.
    """
    destino = carpeta / ".env"
    ejemplo = carpeta / ".env.example"
    if destino.exists() or not ejemplo.is_file():
        return False
    shutil.copyfile(ejemplo, destino)
    return True


def preparar_carpetas(
    raiz: Path, entorno: dict[str, str] | None = None
) -> list[str]:
    """Crea lo que falte y devuelve, en castellano, qué ha hecho o qué no.

    `raiz` es la raíz de recursos (la del repositorio sin empaquetar): se
    usa para leer la configuración de la estructura y para negarse a crear
    nada dentro del repositorio.
    """
    from backend.expedientes.creacion import construir_estructura_base
    from backend.expedientes.estructura import cargar_estructura

    valores = _leer_env(raiz)
    valores.update(dict(os.environ) if entorno is None else entorno)

    mensajes: list[str] = []
    for variable in (RAIZ_EXPEDIENTES, CARPETA, DATOS_LOCALES):
        valor = valores.get(variable)
        if not valor:
            continue
        carpeta = _resolver(valor)
        if _dentro_de(raiz, carpeta):
            # `cargar` ya lo explica con detalle; aquí solo no se crea.
            continue
        if carpeta.is_dir():
            continue
        try:
            carpeta.mkdir(parents=True, exist_ok=True)
            mensajes.append(f"Creada la carpeta «{carpeta}» ({variable}).")
        except OSError as fallo:
            mensajes.append(
                f"No se ha podido crear «{carpeta}», que indica {variable} en "
                f"el .env: {fallo}. Revisa que la ruta esté bien escrita."
            )

    valor_raiz = valores.get(RAIZ_EXPEDIENTES)
    if valor_raiz:
        raiz_expedientes = _resolver(valor_raiz)
        if raiz_expedientes.is_dir() and not _dentro_de(raiz, raiz_expedientes):
            try:
                resultado = construir_estructura_base(
                    raiz, raiz_expedientes, cargar_estructura(raiz)
                )
            except (OSError, ValueError) as fallo:
                mensajes.append(
                    "No se ha podido preparar la estructura de carpetas del "
                    f"curso en «{raiz_expedientes}»: {fallo}"
                )
            else:
                if resultado.creadas:
                    mensajes.append(
                        f"Preparadas {len(resultado.creadas)} carpetas del "
                        f"curso en «{raiz_expedientes}»."
                    )
    return mensajes
