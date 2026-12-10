"""Aplicación del revisor: el editor de criterios y el flujo de entregas.

Escucha solo en 127.0.0.1: escribe en el disco y ejecuta git.
"""

from pathlib import Path
from threading import Lock

from fastapi import FastAPI


def crear_app(
    raiz: Path, configuracion=None, almacen=None, proveedor=None, vigilar: bool = True,
) -> FastAPI:
    """Crea la aplicación atada a una raíz de repositorio concreta.

    `configuracion`, `almacen` y `proveedor` se inyectan en las pruebas. En
    uso normal `configuracion` y `almacen` se cargan del entorno -y si no
    hay credenciales el almacén es el de memoria: el sistema arranca igual
    y lo avisa por la interfaz-, y `proveedor` lo elige `crear_proveedor`
    según haya o no clave y modelo configurados: el real si los hay, el
    simulado en cualquier otro caso.
    """
    from fastapi.responses import JSONResponse

    from backend.analisis import crear_proveedor
    from backend.api import (
        alumnos, analisis, cola, documentos, edicion, entregas, estado,
        informes, registro,
    )
    from backend.configuracion import cargar
    from backend.empaquetado import raiz_de_recursos
    from backend.persistencia import crear_almacen
    from backend.persistencia.supabase import ChoqueDeAlmacen, ErrorDeAlmacen

    from backend.privacidad.listado_local import ListadoLocal

    app = FastAPI(title="Revisor de proyectos", docs_url=None, redoc_url=None)
    app.state.raiz = raiz
    app.state.configuracion = configuracion or cargar(raiz)
    app.state.almacen = almacen or crear_almacen(app.state.configuracion)
    app.state.proveedor = proveedor or crear_proveedor(app.state.configuracion)
    # `None` si no hay REVISOR_DATOS_LOCALES configurado (o la ruta no
    # sirve): sin listado, la minimización sigue retirando DNI, correos y
    # teléfonos, pero no puede buscar ni sustituir el nombre del alumno. Ver
    # `backend/privacidad/listado_local.py` y `backend/servicios/
    # analisis_de_entrega.py`.
    app.state.listado_local = (
        ListadoLocal(app.state.configuracion.datos_locales)
        if app.state.configuracion.datos_locales is not None
        else None
    )
    # El candado que impide que un segundo clic sobre la misma entrega
    # lance una segunda llamada al motor mientras la primera sigue en
    # marcha. Ver el docstring de `backend/api/analisis.py`.
    app.state.candado_analisis = Lock()
    app.state.analisis_en_curso = set()

    # El vigilante de bandejas (`backend/servicios/vigilante.py`): solo con
    # carpeta de entregas y raíz de expedientes, que es la instalación real.
    # Las pruebas que montan la aplicación sin expedientes no lo arrancan.
    from backend.servicios.descartes import Descartes
    from backend.servicios.vigilante import Vigilante

    configuracion_activa = app.state.configuracion
    app.state.vigilante = None
    if (configuracion_activa.carpeta_entregas is not None
            and configuracion_activa.raiz_expedientes is not None):
        app.state.vigilante = Vigilante(
            configuracion=configuracion_activa, raiz=raiz,
            almacen=app.state.almacen, listado=app.state.listado_local,
            descartes=(
                Descartes(configuracion_activa.datos_locales)
                if configuracion_activa.datos_locales is not None else None
            ),
            encolar=lambda ids: cola.encolar(app, ids),
        )
        if vigilar:
            app.state.vigilante.arrancar()

    @app.exception_handler(ErrorDeAlmacen)
    def almacen_caido(peticion, fallo: ErrorDeAlmacen) -> JSONResponse:
        """El mensaje del almacén llega entero al docente.

        `ErrorDeAlmacen` se levanta con un texto en castellano que dice qué
        ha pasado y qué mirar. Sin este manejador, cualquier fallo de
        Supabase -la red caída, la clave caducada, RLS rechazando, o una
        reentrega que choca con `unique (proyecto_id, fase, version)`- se
        convertía en un «Internal Server Error» y ese texto se perdía por el
        camino.

        Va en la aplicación y no en cada endpoint a propósito: así cubre
        también los que se escriban después, que es justo donde se olvidaría.
        El campo se llama `detail` porque es el que ya usa `HTTPException` y
        el que el frontend lee para pintar el aviso; un nombre distinto
        obligaría al frontend a aprender una segunda forma de error.

        503 es «vuelve a intentarlo»: la red caída, la clave caducada o RLS
        rechazando pueden dejar de pasar solos. Un choque con una
        restricción `unique` no, y por eso tiene su propio manejador aquí
        abajo.
        """
        return JSONResponse(status_code=503, content={"detail": str(fallo)})

    @app.exception_handler(ChoqueDeAlmacen)
    def almacen_en_conflicto(peticion, fallo: ChoqueDeAlmacen) -> JSONResponse:
        """Un choque de datos es 409, no 503.

        Reintentar un choque con una restricción `unique` da exactamente el
        mismo choque: no es una indisponibilidad del servicio, y decir 503
        le pide al navegador -y a cualquier proxy o reintento automático que
        se ponga por delante mañana- justo lo único que no sirve de nada. El
        profesor tiene que cambiar algo, y el mensaje le dice qué.

        Starlette elige el manejador recorriendo la jerarquía de la
        excepción, así que este gana sobre el de `ErrorDeAlmacen` por ser el
        de la clase más concreta. Si algún día se borra este manejador, los
        choques volverían a salir como 503 sin que nada fallara: lo que lo
        impide son los dos tests que comprueban que los dos códigos no se
        confunden.
        """
        return JSONResponse(status_code=409, content={"detail": str(fallo)})

    app.include_router(documentos.router)
    app.include_router(edicion.router)
    app.include_router(estado.router)
    app.include_router(entregas.router)
    app.include_router(analisis.router)
    app.include_router(alumnos.router)
    app.include_router(informes.router)
    app.include_router(cola.router)
    app.include_router(registro.router)

    @app.get("/api/salud")
    def salud() -> dict[str, str]:
        return {"estado": "vivo", "raiz": str(raiz)}

    # El front compilado se sirve desde el propio backend: una sola pieza
    # que arrancar, no dos.
    # `raiz_de_recursos` y no la raíz del repositorio: empaquetado, el
    # frontend compilado viaja dentro del ejecutable, no al lado del .py.
    dist = raiz_de_recursos() / "frontend" / "dist"
    if dist.is_dir():
        import mimetypes

        from fastapi.staticfiles import StaticFiles

        # El trabajador de pdf.js es un `.mjs`. En Windows el tipo lo saca
        # del registro y puede faltar: el navegador se niega a cargar un
        # módulo servido como texto y el visor de PDF no abriría.
        mimetypes.add_type("text/javascript", ".mjs")
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")

    return app
