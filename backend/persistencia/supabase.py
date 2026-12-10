"""El almacén contra las tablas reales, por PostgREST.

Se usa httpx directamente y no un cliente de Supabase: son cuatro llamadas
HTTP con dos cabeceras, y añadir una dependencia para eso solo traería su
propio ciclo de versiones.

Las tablas tienen RLS activo y ninguna política, así que esto solo funciona
con la clave de servicio. Es lo que se pretende mientras no esté decidido
cómo se autentica el docente: es preferible que no entre nadie a que entre
cualquiera.
"""

import uuid
from datetime import datetime
from pathlib import Path

import httpx
import yaml

from backend.persistencia.auditoria import (
    Anotacion,
    de_cambio_de_estado,
    de_correccion,
    de_entrega,
)
from backend.persistencia.alumnos import (
    ESTADO_MATRICULA_INICIAL,
    AlumnoNuevo,
    AlumnoRegistrado,
    error_de_platform_id_duplicado,
    generar_student_id,
    validar_alumno,
)
from backend.persistencia.consumo import CAMPOS_QUE_ASIGNA_EL_ALMACEN, RegistroDeConsumo
from backend.persistencia.correccion import (
    LIMITE_DE_OBSERVACION,
    Correccion,
    SemaforoDeEntrega,
    validar_textos_acotados,
)
from backend.persistencia.modelos import (
    ESTADO_DE_VERSION_INICIAL,
    SUSTITUIDA,
    VIGENTE,
    EntregaNueva,
    EntregaRegistrada,
    choca_con_lo_declarado,
    error_de_atribucion,
    validar,
    validar_estado,
    validar_fase,
)
from backend.salidas.borrador import Devolucion
from backend.salidas.informe import Informe

ESPERA = 15.0


def _es_uuid(identificador: str) -> bool:
    """Si no tiene forma de UUID, ni se pregunta.

    `entrega.id` es de tipo `uuid` en la base de datos: mandarle a Postgres
    algo que no lo es no da «no existe», da un 400 -«invalid input syntax
    for type uuid»-, porque Postgres rechaza la consulta antes de mirar si
    hay una fila así. Sin esta guarda, un identificador inventado en una
    URL (por ejemplo, `GET /api/entregas/no-existe`) se convertiría en un
    error del servidor en vez de en el «no existe esa entrega» que da
    AlmacenEnMemoria al no encontrarlo en su diccionario. Los dos almacenes
    tienen que responder igual a lo mismo.
    """
    try:
        uuid.UUID(identificador)
        return True
    except ValueError:
        return False


class ErrorDeAlmacen(Exception):
    """No se ha podido hablar con la base de datos."""


class ChoqueDeAlmacen(ErrorDeAlmacen):
    """Lo que se quería guardar choca con algo que ya estaba guardado.

    Es un `ErrorDeAlmacen` porque viene de la misma costura y lleva el mismo
    tipo de mensaje, pero no es la misma clase de problema y no debe
    contestarse igual. Los demás fallos del almacén -la red caída, la clave
    caducada, RLS rechazando- son indisponibilidades: reintentar más tarde
    puede arreglarlas, y por eso la aplicación responde 503. Un choque con
    una restricción `unique` no se arregla reintentando; reintentarlo dará
    exactamente el mismo choque. Es un conflicto de datos, responde 409, y
    lo que hay que hacer lo dice el mensaje.

    La distinción no es teórica: 503 le dice al navegador -y a cualquier
    proxy o reintento automático que se ponga por delante mañana- que vuelva
    a intentarlo.
    """


# Lo que el profesor tiene que leer cuando la entrega choca con la
# restricción `unique (proyecto_id, fase, version)` de la migración. Es el
# caso más probable de todos: el alumno vuelve a entregar la misma fase con
# el mismo número de versión y otro archivo.
CHOQUE_EN_ENTREGA = (
    "Ya hay una entrega registrada de ese alumno para esa misma fase y esa "
    "misma versión. Si el alumno ha vuelto a entregar, confírmala con el "
    "número de versión siguiente. Si crees que es la misma entrega de "
    "antes, ábrela desde la lista y compruébalo antes de tocar nada."
)

# La raíz del repositorio, para leer `criteria/`. Este fichero vive en
# <repo>/backend/persistencia/supabase.py: dos niveles por encima está la
# raíz, el mismo cómputo que ya hacen `backend/__main__.py` y `backend/app.py`
# para encontrarse a sí mismos. `AlmacenSupabase` puede recibir una raíz
# distinta en el constructor -las pruebas la usan para apuntar a una copia
# de `criteria/` con un valor alterado-, pero en uso normal es esta.
RAIZ = Path(__file__).resolve().parents[2]


def _correspondencia_de_prioridades(raiz: Path, version: str) -> dict[str, str]:
    """La tabla P1..P4 -> CRITICA..BAJA, leída de `prioridades.yaml`.

    `criteria/<version>/prioridades.yaml` declara, para cada prioridad, su
    `en_base_de_datos`, y dice literalmente que «la equivalencia vive aquí y
    en ningún otro sitio»: el criterio habla en el vocabulario del docente
    -P1 a P4-, y la columna `prioridad` de `valoracion_dimension`
    (`supabase/migrations/20260827120000_esquema_inicial.sql`) es un tipo
    enumerado con el vocabulario de la tabla -CRITICA, ALTA, MEDIA, BAJA-.
    Escribir esa correspondencia a mano aquí la duplicaría, que es
    justamente lo que el comentario del YAML prohíbe: si el profesor cambia
    una equivalencia, este código tiene que seguirla sin que nadie edite una
    línea de Python. Mismo patrón que `backend/analisis/instruccion.py` y
    `backend/salidas/seleccion.py`, que leen de `criteria/` en vez de
    codificar el criterio.
    """
    fichero = raiz / "criteria" / version / "prioridades.yaml"
    if not fichero.is_file():
        raise ErrorDeAlmacen(
            f"No se ha podido leer criteria/{version}/prioridades.yaml: sin "
            "ese fichero no hay con qué traducir la prioridad de un hallazgo "
            "al vocabulario de la base de datos, y guardar la corrección se "
            "detiene aquí en vez de escribir un valor inventado."
        )
    catalogo = yaml.safe_load(fichero.read_text(encoding="utf-8")) or []
    return {
        entrada["codigo"]: entrada["en_base_de_datos"]
        for entrada in catalogo
        if isinstance(entrada, dict) and entrada.get("codigo") and entrada.get("en_base_de_datos")
    }


def _prioridad_en_base_de_datos(
    correspondencia: dict[str, str], prioridad: str | None
) -> str | None:
    """La prioridad, en el vocabulario que admite la columna, o `None` si no
    se valoró ninguna -la columna es la única de las cuatro que escribe
    `guardar_correccion` que admite nulo-.
    """
    if prioridad is None:
        return None
    if prioridad not in correspondencia:
        raise ErrorDeAlmacen(
            f"«{prioridad}» no tiene correspondencia en "
            "criteria/<version>/prioridades.yaml (campo 'en_base_de_datos'): "
            "sin ella no hay con qué guardar esta prioridad, y guardar la "
            "corrección se detiene aquí en vez de escribir un valor que la "
            "base de datos rechazaría."
        )
    return correspondencia[prioridad]


class AlmacenSupabase:
    """Las nueve tablas, vistas por las tres que esta parte usa."""

    def __init__(
        self,
        url: str,
        clave: str,
        cliente: httpx.Client | None = None,
        raiz: Path | None = None,
    ) -> None:
        self._base = url.rstrip("/") + "/rest/v1"
        self._cliente = cliente or httpx.Client(timeout=ESPERA)
        self._cabeceras = {
            "apikey": clave,
            "Authorization": f"Bearer {clave}",
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        }
        # La raíz desde la que se lee `criteria/prioridades.yaml` en
        # `guardar_correccion`. Un parámetro y no siempre `RAIZ` porque las
        # pruebas necesitan poder apuntar a una copia de `criteria/` con un
        # valor alterado, sin depender del repositorio real.
        self._raiz = raiz or RAIZ

    @property
    def es_duradero(self) -> bool:
        return True

    def _pedir(
        self, metodo: str, tabla: str, *, parametros: dict | None = None, json=None
    ) -> list[dict]:
        try:
            respuesta = self._cliente.request(
                metodo,
                f"{self._base}/{tabla}",
                headers=self._cabeceras,
                params=parametros,
                json=json,
            )
        except httpx.HTTPError as fallo:
            raise ErrorDeAlmacen(
                "No se ha podido conectar con Supabase. Comprueba la conexión "
                "y que SUPABASE_URL es correcta."
            ) from fallo
        if respuesta.status_code == 409:
            # PostgREST devuelve 409 cuando la fila choca con una restricción
            # `unique`. En `entrega` la restricción es
            # `unique (proyecto_id, fase, version)`, y el choque tiene una
            # causa concreta y frecuente que conviene nombrar: el alumno
            # reentrega la misma fase con el mismo número de versión y otro
            # archivo. Sin esto, el caso más probable de todos llegaba como
            # un volcado de PostgREST en inglés.
            detalle = (
                CHOQUE_EN_ENTREGA if tabla == "entrega" else
                f"Ya hay una fila en «{tabla}» con esos mismos datos, y la "
                "base de datos no admite dos."
            )
            raise ChoqueDeAlmacen(
                f"{detalle} Respuesta de Supabase: {respuesta.text[:300]}"
            )
        if respuesta.status_code in (401, 403):
            # Decir solo que Supabase ha respondido 401 deja al docente
            # sabiendo que algo falla y sin saber qué mirar. Las tablas
            # tienen RLS activo y ninguna política, así que esto solo
            # funciona con la clave de servicio: si el 401 llega, o la clave
            # no es la que es, o ha caducado.
            raise ErrorDeAlmacen(
                f"Supabase ha rechazado la petición a «{tabla}» "
                f"({respuesta.status_code}): la clave no vale o ha caducado. "
                "Revisa SUPABASE_SERVICE_KEY en el fichero .env, que tiene "
                "que ser la clave de servicio del proyecto. Respuesta de "
                f"Supabase: {respuesta.text[:300]}"
            )
        if respuesta.status_code >= 400:
            raise ErrorDeAlmacen(
                f"Supabase ha respondido {respuesta.status_code} al acceder a "
                f"«{tabla}»: {respuesta.text[:300]}"
            )
        cuerpo = respuesta.json()
        return cuerpo if isinstance(cuerpo, list) else [cuerpo]

    def _uno(self, tabla: str, **filtros) -> dict | None:
        filas = self._pedir(
            "GET", tabla, parametros={**filtros, "select": "*", "limit": "1"}
        )
        return filas[0] if filas else None

    def _alumno(self, codigo: str, ciclo: str) -> tuple[str, str]:
        """El identificador del alumno y el ciclo con el que está dado de alta.

        Se devuelve el ciclo guardado, no el que se acaba de declarar,
        porque el ciclo pertenece al alumno: lo tiene la tabla `alumno` y no
        la tabla `entrega`. Devolver el declarado hacía que la ficha recién
        confirmada dijera un ciclo y la lista, al recargarla, dijera otro:
        el mismo almacén contradiciéndose consigo mismo.
        """
        existente = self._uno("alumno", codigo=f"eq.{codigo}")
        if existente:
            return existente["id"], existente.get("ciclo") or ciclo
        creado = self._pedir(
            "POST", "alumno", json={"codigo": codigo, "ciclo": ciclo}
        )
        return creado[0]["id"], creado[0].get("ciclo") or ciclo

    def _proyecto(
        self, alumno_id: str, version_criterios: str, modalidad: str | None
    ) -> tuple[str, str | None]:
        """El identificador del proyecto y su modalidad, la que ya tuviera.

        Mismo criterio que `_alumno` con el ciclo: si el proyecto ya existe,
        se devuelve SU modalidad, no la que se acaba de declarar -cambiarla
        es una decisión expresa del profesor (§3.2) que esta función no toma
        por su cuenta-. Solo al crear el proyecto por primera vez se escribe
        la modalidad declarada, que puede ser `None` si todavía no se ha
        fijado.
        """
        existente = self._uno(
            "proyecto",
            alumno_id=f"eq.{alumno_id}",
            version_criterios=f"eq.{version_criterios}",
        )
        if existente:
            return existente["id"], existente.get("modalidad")
        creado = self._pedir("POST", "proyecto", json={
            "alumno_id": alumno_id, "version_criterios": version_criterios,
            "modalidad": modalidad,
        })
        return creado[0]["id"], creado[0].get("modalidad")

    def _componer(self, fila: dict) -> EntregaRegistrada:
        """Una fila de `entrega` más su alumno y su proyecto, tal como la
        usa el sistema."""
        alumno = fila.get("alumno") or {}
        return EntregaRegistrada(
            id=fila["id"],
            codigo_alumno=alumno.get("codigo", ""),
            ciclo=alumno.get("ciclo", ""),
            fase=fila["fase"],
            version=fila["version"],
            nombre_archivo=fila.get("nombre_archivo") or "",
            huella=fila.get("huella_archivo") or "",
            recibida_en=datetime.fromisoformat(fila["recibida_en"]),
            estado=fila["estado"],
            motivo_bloqueo=fila.get("motivo_bloqueo"),
            version_criterios=fila["version_criterios"],
            modalidad=fila.get("modalidad"),
            # `SELECCION` pide `*`, así que estas tres llegan solas en cuanto
            # la migración de 2026-09-04 está aplicada. Con `.get` y no
            # indexado: una base sin esa migración devuelve la entrega
            # entera igualmente, sin las marcas, en vez de reventar.
            marca_admision=fila.get("marca_admision"),
            estado_version=fila.get("estado_version") or ESTADO_DE_VERSION_INICIAL,
            ruta_expediente=fila.get("ruta_expediente"),
        )

    # PostgREST devuelve el alumno anidado atravesando las dos claves ajenas:
    # así se lee la entrega y su código de alumno en una sola llamada.
    #
    # El `!inner` no es opcional. Sin él, un filtro sobre un recurso embebido
    # no filtra la tabla raíz: devuelve TODAS las entregas, con el embebido a
    # null en las que no casan. En anterior_de eso significaría traerse las
    # entregas de todos los alumnos. Como toda entrega tiene proyecto y todo
    # proyecto tiene alumno —ambas claves son NOT NULL—, el cruce interno no
    # descarta ninguna fila legítima.
    #
    # httpx transmite el `!` de aquí percent-codificado (`%21`) al construir
    # la query string a partir de `params=`. Eso no cambia nada: el servidor
    # (Warp/WAI, en el que corre PostgREST) hace percent-decoding de la query
    # string antes de que el parser de filtros de PostgREST vea el valor de
    # `select`, así que `%21inner` y `!inner` llegan como la misma cadena. Es
    # el comportamiento estándar de cualquier framework HTTP al partir una
    # query string, no una particularidad de PostgREST.
    SELECCION = "*,proyecto!inner(modalidad,alumno!inner(codigo,ciclo))"

    # La misma lectura, para la representación que devuelve una escritura.
    # Sin cruce interno: ahí no se filtra por ningún campo del embebido, que
    # es lo único para lo que el `!inner` hace falta.
    SELECCION_AL_ESCRIBIR = "*,proyecto(modalidad,alumno(codigo,ciclo))"

    def _aplanar(self, fila: dict) -> dict:
        proyecto = fila.get("proyecto") or {}
        anidado = proyecto.get("alumno") or {}
        return {**fila, "alumno": anidado, "modalidad": proyecto.get("modalidad")}

    def registrar(self, entrega: EntregaNueva) -> EntregaRegistrada:
        validar(entrega)
        ya_estaba = self.por_huella(entrega.huella)
        if ya_estaba is not None:
            # Misma huella es el mismo archivo, aunque lo hayan renombrado.
            # Pero si lo que se declara ahora no coincide con la ficha bajo
            # la que ya está, es un error de atribución: no se resuelve en
            # silencio a favor del primero que llegó. Mismo criterio que
            # AlmacenEnMemoria.registrar.
            if choca_con_lo_declarado(ya_estaba, entrega):
                raise error_de_atribucion(ya_estaba, entrega)
            return ya_estaba

        alumno_id, ciclo = self._alumno(entrega.codigo_alumno, entrega.ciclo)
        proyecto_id, modalidad = self._proyecto(
            alumno_id, entrega.version_criterios, entrega.modalidad
        )
        filas = self._pedir("POST", "entrega", json={
            "proyecto_id": proyecto_id,
            "fase": entrega.fase,
            "version": entrega.version,
            "nombre_archivo": entrega.nombre_archivo,
            "huella_archivo": entrega.huella,
            "version_criterios": entrega.version_criterios,
            "marca_admision": entrega.marca_admision,
            "estado_version": entrega.estado_version,
            "ruta_expediente": entrega.ruta_expediente,
        })
        fila = filas[0]
        # El ciclo del alumno guardado y la modalidad del proyecto guardada,
        # no lo declarado ahora: es lo que devolverán `listar` y `por_id` al
        # leer la fila con su alumno y su proyecto anidados, y la ficha
        # recién confirmada tiene que decir lo mismo.
        fila["alumno"] = {"codigo": entrega.codigo_alumno, "ciclo": ciclo}
        fila["modalidad"] = modalidad
        registrada = self._componer(fila)
        self.anotar(de_entrega(registrada))
        return registrada

    def listar(self) -> list[EntregaRegistrada]:
        filas = self._pedir("GET", "entrega", parametros={
            "select": self.SELECCION, "order": "recibida_en.desc",
        })
        return [self._componer(self._aplanar(fila)) for fila in filas]

    def por_id(self, identificador: str) -> EntregaRegistrada | None:
        if not _es_uuid(identificador):
            return None
        filas = self._pedir("GET", "entrega", parametros={
            "id": f"eq.{identificador}", "select": self.SELECCION, "limit": "1",
        })
        return self._componer(self._aplanar(filas[0])) if filas else None

    def por_huella(self, huella: str) -> EntregaRegistrada | None:
        filas = self._pedir("GET", "entrega", parametros={
            "huella_archivo": f"eq.{huella}", "select": self.SELECCION, "limit": "1",
        })
        return self._componer(self._aplanar(filas[0])) if filas else None

    def anterior_de(
        self, codigo_alumno: str, fase: str, version: int = 1
    ) -> EntregaRegistrada | None:
        """La más reciente de las entregas que preceden a esta.

        El orden de fases no es alfabético ni cronológico, así que el
        filtrado se hace aquí y no en la consulta: son pocas entregas por
        alumno y la alternativa sería codificar el orden de las fases dentro
        de una cadena de consulta.
        """
        validar_fase(fase)
        from backend.vigilancia.nombres import FASES

        filas = self._pedir("GET", "entrega", parametros={
            "select": self.SELECCION,
            "proyecto.alumno.codigo": f"eq.{codigo_alumno}",
        })
        candidatas = [
            self._componer(self._aplanar(fila)) for fila in filas
        ]
        orden_actual = (FASES.index(fase), version)
        previas = [
            entrega for entrega in candidatas
            if entrega.codigo_alumno == codigo_alumno
            and entrega.fase in FASES
            and (FASES.index(entrega.fase), entrega.version) < orden_actual
        ]
        if not previas:
            return None
        return max(previas, key=lambda e: (FASES.index(e.fase), e.version))

    def cambiar_estado(
        self, identificador: str, estado: str, motivo: str | None
    ) -> EntregaRegistrada | None:
        # Primero el estado: un estado inválido es el error más informativo
        # de los dos, y debe verse aunque el identificador tampoco valga.
        validar_estado(estado, motivo)
        if not _es_uuid(identificador):
            return None
        # El `select` no sobra: sin él, PostgREST devuelve la fila de
        # `entrega` a secas, sin el alumno anidado, y `_componer` compone una
        # entrega con el código de alumno y el ciclo vacíos. Eso es lo que
        # devolvía este método -y lo que acababa en la ficha y en la
        # respuesta de la API- mientras AlmacenEnMemoria devolvía la entrega
        # entera. Lo encontró el test de paridad.
        #
        # Aquí el cruce va sin `!inner`, al revés que en SELECCION: el
        # `!inner` hace falta cuando se filtra por un campo del recurso
        # embebido -si no, PostgREST no filtra la tabla raíz-, y aquí el
        # filtro es por `id`, de la propia tabla. Pedir un cruce interno en
        # la representación de una escritura sería exigir a PostgREST algo
        # que no necesita hacer.
        filas = self._pedir(
            "PATCH", "entrega",
            parametros={
                "id": f"eq.{identificador}",
                "select": self.SELECCION_AL_ESCRIBIR,
            },
            json={"estado": estado, "motivo_bloqueo": motivo},
        )
        cambiada = self._componer(self._aplanar(filas[0])) if filas else None
        if cambiada is not None:
            self.anotar(de_cambio_de_estado(cambiada, motivo))
        return cambiada

    def guardar_correccion(
        self,
        entrega_id: str,
        informe: Informe,
        devolucion: Devolucion | None,
        motor: str,
        aviso: str | None = None,
        limite_de_observacion: int = LIMITE_DE_OBSERVACION,
    ) -> str:
        """Tres escrituras encadenadas: `correccion`, `valoracion_dimension`
        y `evidencia`. Si la segunda o la tercera fallan, se deshace la
        primera -y con ella, por `on delete cascade`, cualquier fila que ya
        hubiera colgado de ella- y se levanta `ErrorDeAlmacen`. Una
        corrección guardada a medias -un informe sin sus valoraciones, o
        unas valoraciones sin su evidencia- es peor que ninguna: el docente
        la vería como completa y no lo es.

        `informe` y `devolucion` se guardan enteros en las columnas `jsonb`
        que añade la migración de esta tarea -es lo que permite reconstruir
        las dos salidas completas en `correccion_de`, con fortalezas,
        indicios de autoría, reparos y dudas incluidos, que no tienen fila
        propia en ninguna tabla-. `valoracion_dimension` y `evidencia` se
        escriben además, con los mismos datos: es la parte que un futuro
        informe por dimensión necesita poder consultar con SQL, y la que
        impone en la base de datos el límite de D-001 sobre cada cita.

        Una entrega tiene una corrección -`unique (entrega_id)`-: si ya
        había una, se borra antes de insertar la nueva. Es la misma
        operación que reanalizar y que guardar una revisión del docente: las
        dos sustituyen la corrección entera, no la editan campo a campo.

        `valoracion_dimension.prioridad` es del tipo enumerado `prioridad`
        -CRITICA, ALTA, MEDIA, BAJA-, y `v.prioridad` habla en el vocabulario
        del docente -P1 a P4-. La correspondencia se lee de
        `criteria/<version>/prioridades.yaml` antes de escribir nada -si el
        fichero falta, `ErrorDeAlmacen` se levanta aquí, antes de la primera
        escritura-. Si el fichero existe pero no cubre alguna prioridad
        concreta, el fallo llega más tarde, al traducir esa valoración
        dentro de la escritura de `valoracion_dimension`; lo protege el
        mismo `try`/`except` que ya deshace la corrección si esa escritura
        falla por cualquier otro motivo, así que tampoco ahí queda nada a
        medio guardar. Ver `_correspondencia_de_prioridades`.
        """
        validar_textos_acotados(informe, devolucion, limite_de_observacion)
        correspondencia_de_prioridades = _correspondencia_de_prioridades(
            self._raiz, informe.identificacion.get("criterios") or ""
        )

        existente = self._uno("correccion", entrega_id=f"eq.{entrega_id}")
        if existente is not None:
            self._pedir(
                "DELETE", "correccion", parametros={"id": f"eq.{existente['id']}"}
            )

        filas = self._pedir("POST", "correccion", json={
            "entrega_id": entrega_id,
            "version_criterios": informe.identificacion.get("criterios") or "",
            "resumen_ejecutivo": informe.resumen,
            "semaforo_propuesto": informe.semaforo_propuesto,
            # `semaforo_aprobado` ya existía en el esquema inicial, sin usar
            # -D-016 (`docs/decisions.md`) es lo primero que lo rellena-.
            # `nota_propuesta`, `nota_aprobada`, `aprobada_en` y
            # `aprobada_por` siguen sin tocarse a propósito: la migración
            # exige `aprobada_en`/`aprobada_por` en cuanto hay
            # `nota_aprobada` (constraint `aprobacion_con_firma`), y este
            # sistema todavía no tiene ninguna identidad de docente que
            # escribir ahí -no hay autenticación-. Escribir un valor
            # inventado en `aprobada_por` para poder rellenar esas columnas
            # sería inventar un dato, y R6/R3 lo prohíben igual que
            # cualquier otro. La nota interna entera -`nota_propuesta_
            # sistema`, `estado_nota`, `nota_final_docente` y el resto- vive
            # por ahora solo dentro de la columna `informe`, que sí se relee
            # entera en `correccion_de`.
            "semaforo_aprobado": informe.semaforo_final_docente,
            "accion_recomendada": informe.recomendacion,
            "informe": informe.model_dump(mode="json"),
            "devolucion": (
                devolucion.model_dump(mode="json") if devolucion is not None else None
            ),
            "aviso": aviso,
        })
        correccion_id = filas[0]["id"]
        self.anotar(de_correccion(entrega_id, informe, motor))

        try:
            if informe.valoraciones:
                filas_valoracion = self._pedir("POST", "valoracion_dimension", json=[
                    {
                        "correccion_id": correccion_id,
                        "dimension": v.dimension,
                        "nivel": v.nivel,
                        "prioridad": _prioridad_en_base_de_datos(
                            correspondencia_de_prioridades, v.prioridad
                        ),
                        "observacion": v.observacion,
                    }
                    for v in informe.valoraciones
                ])
                self._pedir("POST", "evidencia", json=[
                    {
                        "valoracion_id": fila_v["id"],
                        "apartado": v.evidencia.apartado,
                        "fragmento": v.evidencia.cita,
                    }
                    for fila_v, v in zip(filas_valoracion, informe.valoraciones)
                ])
        except ErrorDeAlmacen as fallo:
            self._pedir(
                "DELETE", "correccion", parametros={"id": f"eq.{correccion_id}"}
            )
            raise ErrorDeAlmacen(
                "El análisis no se ha podido guardar del todo, así que no "
                f"se ha guardado nada: {fallo} La entrega sigue sin análisis "
                "guardado; puedes repetirlo."
            ) from fallo

        return correccion_id

    def correccion_de(self, entrega_id: str) -> Correccion | None:
        # `entrega_id` es de tipo `uuid` en la base de datos: el mismo motivo
        # que `_es_uuid` protege en `por_id`, aquí sobre la columna de
        # `correccion` en vez de sobre `entrega.id`.
        if not _es_uuid(entrega_id):
            return None
        fila = self._uno("correccion", entrega_id=f"eq.{entrega_id}")
        if fila is None:
            return None
        # `correccion.informe`/`.devolucion` son la fuente que se relee: la
        # única con fidelidad completa (fortalezas, indicios de autoría,
        # reparos, dudas, dimensiones ausentes, dos salidas enteras).
        # `valoracion_dimension` y `evidencia` no se leen aquí -son la
        # proyección consultable por SQL y la que impone en la base de datos
        # el límite de D-001 con un CHECK real, no una segunda copia de la
        # que reconstruir-. Las dos se escriben juntas en `guardar_correccion`
        # y `test_paridad.py::test_la_tabla_estructurada_coincide_con_lo_reconstruido`
        # comprueba que no diverjan.
        informe = Informe.model_validate(fila["informe"])
        devolucion = fila.get("devolucion")
        return Correccion(
            id=fila["id"],
            informe=informe,
            devolucion=Devolucion.model_validate(devolucion) if devolucion else None,
            motor=informe.motor,
            aviso=fila.get("aviso"),
        )

    def elegir_version(self, identificador: str) -> EntregaRegistrada | None:
        """El docente elige qué versión vale de una fase con varias.

        Las otras pasan a SUSTITUIDA. **Ninguna se elimina**: él lo dijo con
        todas las letras, y por eso aquí no hay ningún DELETE.

        La marca de conflicto se borra en las dos, elegida y sustituidas: la
        marca es la decisión pendiente, y ya está tomada. Es lo que vuelve a
        permitir analizar -ver la guarda de `analizar()`-.
        """
        if not _es_uuid(identificador):
            return None
        elegida = self.por_id(identificador)
        if elegida is None:
            return None
        hermanas = [
            e for e in self.listar()
            if e.id != identificador
            and (e.codigo_alumno, e.fase) == (elegida.codigo_alumno, elegida.fase)
        ]
        for otra in hermanas:
            self._pedir(
                "PATCH", "entrega", parametros={"id": f"eq.{otra.id}"},
                json={"estado_version": SUSTITUIDA, "marca_admision": None},
            )
        filas = self._pedir(
            "PATCH", "entrega",
            parametros={"id": f"eq.{identificador}", "select": self.SELECCION_AL_ESCRIBIR},
            json={"estado_version": VIGENTE, "marca_admision": None},
        )
        return self._componer(self._aplanar(filas[0])) if filas else None

    def anotar(self, anotacion: Anotacion) -> None:
        """Escribe una línea en el registro de auditoría del §19.1.

        No propaga un fallo suyo: una anotación que no se puede escribir no
        debe tirar la operación que la produjo. Perder una línea de histórico
        es malo; perder la entrega que el docente acaba de confirmar, por no
        haber podido anotar que la confirmó, es peor.
        """
        try:
            self._pedir("POST", "registro", json={
                "ocurrido_en": anotacion.ocurrido_en.isoformat(),
                "usuario": anotacion.usuario,
                "accion": anotacion.accion,
                "entidad": anotacion.entidad,
                "entidad_id": anotacion.entidad_id,
                "version_criterios": anotacion.version_criterios,
                "detalle": anotacion.detalle,
            })
        except Exception:
            pass

    def actualizar_nombre_archivo(self, entrega_id: str, nombre: str) -> None:
        """La entrega y sus líneas de auditoría pasan a apuntar a `nombre`.

        Solo para `tools/migrar_nombres_de_archivo.py`: saca de la base de
        datos el nombre de archivo que puso el alumno. En el registro de
        auditoría solo cambia `detalle.nombre_archivo`; la huella, que es lo
        que identifica el archivo (§19.1), no se toca.
        """
        if not _es_uuid(entrega_id):
            return
        self._pedir(
            "PATCH", "entrega", parametros={"id": f"eq.{entrega_id}"},
            json={"nombre_archivo": nombre},
        )
        lineas = self._pedir("GET", "registro", parametros={
            "entidad_id": f"eq.{entrega_id}", "select": "*",
        })
        for linea in lineas:
            detalle = linea.get("detalle") or {}
            if "nombre_archivo" in detalle and detalle["nombre_archivo"] != nombre:
                self._pedir(
                    "PATCH", "registro", parametros={"id": f"eq.{linea['id']}"},
                    json={"detalle": {**detalle, "nombre_archivo": nombre}},
                )

    def reescribir_archivo_del_informe(self, entrega_id: str, nombre: str) -> None:
        if not _es_uuid(entrega_id):
            return
        fila = self._uno("correccion", entrega_id=f"eq.{entrega_id}")
        if fila is None:
            return
        informe = dict(fila["informe"])
        informe["identificacion"] = {**informe.get("identificacion", {}), "archivo": nombre}
        self._pedir(
            "PATCH", "correccion", parametros={"id": f"eq.{fila['id']}"},
            json={"informe": informe},
        )

    def listar_registro(self) -> list[Anotacion]:
        filas = self._pedir("GET", "registro", parametros={
            "select": "*", "order": "ocurrido_en.asc",
        })
        return [
            Anotacion(
                accion=f["accion"], entidad=f.get("entidad"),
                entidad_id=f.get("entidad_id"),
                version_criterios=f.get("version_criterios"),
                detalle=f.get("detalle") or {}, usuario=f["usuario"],
                ocurrido_en=f["ocurrido_en"],
            )
            for f in filas
        ]

    def registrar_consumo(self, registro: RegistroDeConsumo) -> None:
        """Escribe una fila en `ejecucion_motor`
        (`supabase/migrations/20260830090000_registro_de_consumo.sql`).

        No hay nada que deshacer si falla: a diferencia de
        `guardar_correccion`, esta es una única escritura, sin tablas
        dependientes que puedan quedar huérfanas. Si `_pedir` levanta
        `ErrorDeAlmacen`, quien llama decide qué hacer -ver
        `backend/servicios/analisis_de_entrega.py`, que la trata como
        telemetría best-effort y no deja que un fallo aquí tumbe un análisis
        que sí se completó-.

        `id` y `creada_en` se excluyen del cuerpo -`exclude=CAMPOS_QUE_
        ASIGNA_EL_ALMACEN`-, nunca se mandan como `null`: la columna tiene
        `default gen_random_uuid()` y `default now()` respectivamente, y un
        `null` explícito sobre una columna con `default` la sustituye por
        `null` en vez de dejar que Postgres aplique el suyo. `registro` los
        trae a `None` siempre que llega desde un análisis real -nadie los
        rellena antes de guardar-, así que en la práctica esto nunca
        descarta un valor que alguien quisiera de verdad; es la misma
        garantía que ya cerró este mismo problema en otras escrituras del
        esquema, ahora explícita aquí.
        """
        self._pedir("POST", "ejecucion_motor", json=registro.model_dump(
            mode="json", exclude=set(CAMPOS_QUE_ASIGNA_EL_ALMACEN),
        ))

    def consumos(self) -> list[RegistroDeConsumo]:
        """Todo `ejecucion_motor`, en el orden en que se creó.

        Ver el docstring de `Almacen.consumos`
        (`backend/persistencia/modelos.py`) para por qué este método existe
        ahora y no solo en `AlmacenEnMemoria`.

        Se leen los campos uno a uno -no `RegistroDeConsumo(**fila)`-
        porque el modelo declara `extra="forbid"`: una fila con alguna
        columna que el modelo no conoce tumbaría la lectura entera en vez
        de ignorarla. `RegistroDeConsumo` acepta explícitamente `**fila`
        cuando la fila ya viene filtrada a las columnas que declara este
        `select`; aquí se pide `select=*`, así que la fila puede traer
        alguna clave de más el día que la tabla gane una columna que este
        módulo no lea todavía.
        """
        filas = self._pedir("GET", "ejecucion_motor", parametros={
            "select": "*", "order": "creada_en.asc",
        })
        return [
            RegistroDeConsumo(
                id=fila.get("id"),
                creada_en=fila.get("creada_en"),
                entrega_id=fila["entrega_id"],
                modelo=fila["modelo"],
                tokens_entrada=fila.get("tokens_entrada"),
                tokens_salida=fila.get("tokens_salida"),
                tokens_entrada_cacheados=fila.get("tokens_entrada_cacheados"),
                coste_estimado_usd=fila.get("coste_estimado_usd"),
                tarifa_aplicada=fila.get("tarifa_aplicada"),
                duracion_ms=fila["duracion_ms"],
                estado=fila["estado"],
                intentos=fila["intentos"],
                causa_error=fila.get("causa_error"),
                paginas=fila.get("paginas"),
                caracteres_texto=fila.get("caracteres_texto"),
                reutilizado=fila.get("reutilizado", False),
            )
            for fila in filas
        ]

    def listar_semaforos(self) -> list[SemaforoDeEntrega]:
        """Solo `entrega_id`, `semaforo_propuesto` y `semaforo_aprobado` de
        `correccion` -nunca `informe` ni `devolucion`-. Ver el docstring de
        `Almacen.listar_semaforos` (`backend/persistencia/modelos.py`).
        """
        filas = self._pedir("GET", "correccion", parametros={
            "select": "entrega_id,semaforo_propuesto,semaforo_aprobado",
        })
        return [
            SemaforoDeEntrega(
                entrega_id=fila["entrega_id"],
                semaforo_propuesto=fila["semaforo_propuesto"],
                semaforo_aprobado=fila.get("semaforo_aprobado"),
            )
            for fila in filas
        ]

    def _componer_alumno(self, fila: dict) -> AlumnoRegistrado:
        """Una fila de `alumno` tal como la usa el registro maestro.

        Los alumnos creados antes de esta tarea -o por el camino antiguo,
        cuando llega una entrega de un código sin listado previo, en
        `_alumno`- no tienen `centro_code`, `ccaa_code` ni `curso`: esas
        columnas quedan `NULL`. Se leen aquí como cadena vacía, nunca como
        `None`, porque `AlumnoRegistrado` no admite `None` en esos campos -
        son un dato que falta, no una ausencia con significado propio-.
        """
        return AlumnoRegistrado(
            id=fila["id"],
            student_id=fila["codigo"],
            curso=fila.get("curso") or "",
            ccaa_code=fila.get("ccaa_code") or "",
            centro_code=fila.get("centro_code") or "",
            ciclo_code=fila.get("ciclo") or "",
            estado_matricula=fila.get("estado_matricula") or ESTADO_MATRICULA_INICIAL,
            platform_id=fila.get("platform_id"),
            matricula_anterior=fila.get("matricula_anterior"),
        )

    def dar_de_alta_alumno(self, alumno: AlumnoNuevo) -> AlumnoRegistrado:
        validar_alumno(alumno)

        if alumno.platform_id is not None:
            # Acotado al curso, igual que en el almacén de memoria: entre
            # cursos, el mismo ID de CESUR es un repetidor con identidad
            # nueva (`decisiones#3-repetidores`).
            chocado = self._uno(
                "alumno",
                platform_id=f"eq.{alumno.platform_id}",
                curso=f"eq.{alumno.curso}",
            )
            if chocado is not None and chocado["codigo"] != alumno.student_id:
                raise error_de_platform_id_duplicado(alumno.platform_id, chocado["codigo"])

        if alumno.student_id is not None:
            student_id = alumno.student_id
        else:
            existentes = self._pedir("GET", "alumno", parametros={
                "curso": f"eq.{alumno.curso}", "select": "codigo",
            })
            student_id = generar_student_id(
                alumno.curso, (fila["codigo"] for fila in existentes)
            )

        payload = {
            "codigo": student_id,
            "ciclo": alumno.ciclo_code,
            "ccaa_code": alumno.ccaa_code,
            "centro_code": alumno.centro_code,
            "curso": alumno.curso,
            "estado_matricula": alumno.estado_matricula,
            "platform_id": alumno.platform_id,
            "matricula_anterior": alumno.matricula_anterior,
        }
        existente = self._uno("alumno", codigo=f"eq.{student_id}")
        if existente is not None:
            filas = self._pedir(
                "PATCH", "alumno",
                parametros={"id": f"eq.{existente['id']}"},
                json=payload,
            )
        else:
            filas = self._pedir("POST", "alumno", json=payload)
        return self._componer_alumno(filas[0])

    def listar_alumnos(self) -> list[AlumnoRegistrado]:
        filas = self._pedir("GET", "alumno", parametros={"select": "*"})
        return [self._componer_alumno(fila) for fila in filas]

    def alumnos_por_platform_id(self, platform_id: str) -> list[AlumnoRegistrado]:
        filas = self._pedir("GET", "alumno", parametros={
            "platform_id": f"eq.{platform_id}", "select": "*",
        })
        return [self._componer_alumno(fila) for fila in filas]
