"""De dónde salen los PDFs y con qué credenciales se guarda.

La carpeta de entregas vive FUERA del repositorio, y no es una
preferencia: la regla R6 impide que un PDF entre en el árbol versionado,
así que una carpeta interior dejaría el repositorio sin poder comitear en
cuanto llegase el primer trabajo. Por eso se comprueba aquí, al arrancar,
y no se descubre más tarde.
"""

from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel

VERSION_CRITERIOS_POR_OMISION = "v2026-2027"

CARPETA = "REVISOR_CARPETA_ENTREGAS"
URL = "SUPABASE_URL"
CLAVE = "SUPABASE_SERVICE_KEY"
VERSION = "REVISOR_VERSION_CRITERIOS"
CLAVE_OPENAI = "OPENAI_API_KEY"
MODELO = "REVISOR_MODELO_ANALISIS"
# Cuánto se le pide al modelo que piense antes de contestar. Solo lo
# admiten los modelos de razonamiento -ver `admite_esfuerzo` en
# `backend/analisis/openai.py`-; si no se indica, cada modelo usa el
# suyo por omisión y no se manda nada.
ESFUERZO = "REVISOR_ESFUERZO_ANALISIS"
# Si el vigilante registra solo lo que identifica con seguridad (`si`, por
# omisión) o lo deja todo esperando confirmación del docente (`no`). Ver
# D-009 en `docs/decisions.md`.
IDENTIFICACION_AUTOMATICA = "REVISOR_IDENTIFICACION_AUTOMATICA"
# Carpeta de datos locales: hoy, solo el listado nombre-código
# (`backend/privacidad/listado_local.py`). Misma exigencia que `CARPETA`
# -fuera del repositorio- y por el mismo motivo: lo que vive ahí no se
# versiona nunca. Se reutiliza `revisar_carpeta` para las dos, no una
# comprobación propia: la regla («no dentro del árbol versionado») es
# idéntica, cambia solo qué se guarda dentro.
DATOS_LOCALES = "REVISOR_DATOS_LOCALES"
# Raíz de la arquitectura de expedientes del docente -la carpeta
# `CESUR_2026-2027` que describe `config/estructura_expedientes.yaml`-. Mismo
# motivo y misma comprobación que `CARPETA` y `DATOS_LOCALES`: vive en el
# equipo del docente, nunca en el repositorio. Ver
# `backend/expedientes/creacion.py`, que es quien de verdad escribe ahí.
RAIZ_EXPEDIENTES = "REVISOR_RAIZ_EXPEDIENTES"


@dataclass(frozen=True)
class ProblemaDeCarpeta:
    """Por qué una ruta no sirve como carpeta de entregas."""

    motivo: str


class Configuracion(BaseModel):
    """Lo que el backend necesita saber antes de vigilar nada.

    `problema_carpeta` lleva el motivo por el que la ruta indicada no sirve,
    cuando se ha indicado una y no sirve. Es lo que distingue «no has puesto
    ninguna carpeta» de «la que has puesto no existe», y sin él las tres
    explicaciones que `revisar_carpeta` redacta con detalle se perdían: el
    docente con una ruta mal escrita leía «No hay carpeta de entregas
    configurada», y él sí la había indicado.
    """

    carpeta_entregas: Path | None = None
    problema_carpeta: str | None = None
    url_supabase: str | None = None
    clave_supabase: str | None = None
    version_criterios: str = VERSION_CRITERIOS_POR_OMISION
    clave_openai: str | None = None
    modelo_analisis: str | None = None
    esfuerzo_analisis: str | None = None
    identificacion_automatica: bool = True
    datos_locales: Path | None = None
    problema_datos_locales: str | None = None
    raiz_expedientes: Path | None = None
    problema_raiz_expedientes: str | None = None


def revisar_carpeta(raiz: Path, carpeta: Path) -> ProblemaDeCarpeta | None:
    """Devuelve el problema que impide usar esa carpeta, o None si sirve."""
    raiz = raiz.resolve()
    carpeta = carpeta.resolve()

    if carpeta == raiz or raiz in carpeta.parents:
        return ProblemaDeCarpeta(
            f"La carpeta de entregas «{carpeta}» está dentro del repositorio. "
            "Los trabajos de los alumnos no pueden vivir en el árbol "
            "versionado: el primero que llegara impediría guardar cualquier "
            f"cambio. Indica en {CARPETA} una carpeta de fuera."
        )
    if not carpeta.exists():
        return ProblemaDeCarpeta(
            f"La carpeta de entregas «{carpeta}» no existe. Créala o corrige "
            f"{CARPETA}."
        )
    if not carpeta.is_dir():
        return ProblemaDeCarpeta(
            f"«{carpeta}» no es una carpeta. {CARPETA} debe apuntar a la "
            "carpeta donde se dejan los trabajos, no a un fichero."
        )
    return None


def _leer_env(raiz: Path) -> dict[str, str]:
    """Pares clave=valor del fichero .env, si lo hay.

    Empaquetado, el `.env` **no** está en `raiz`: `raiz` es entonces la
    carpeta temporal donde PyInstaller desempaqueta el programa, y lo que
    hubiera dentro se perdería al cerrar. El del docente vive al lado del
    ejecutable, para sobrevivir a una actualización. Ver
    `backend/empaquetado.py`.
    """
    from backend.empaquetado import carpeta_de_trabajo, empaquetado

    fichero = (carpeta_de_trabajo() if empaquetado() else raiz) / ".env"
    if not fichero.is_file():
        return {}
    leido: dict[str, str] = {}
    for linea in fichero.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, _, valor = linea.partition("=")
        leido[clave.strip()] = valor.strip().strip('"').strip("'")
    return leido



def _resolver(valor: str) -> Path:
    """Una ruta del `.env`, absoluta o relativa a donde vive el programa.

    Una ruta relativa se resuelve contra la carpeta del ejecutable, **no
    contra el directorio actual**: quien abre un `.exe` con doble clic no
    controla desde dónde se lanza, y resolver contra el directorio actual
    haría que la misma configuración funcionara o no según cómo se hubiera
    abierto.

    Existe desde el 2026-09-07, para la beta. Antes solo se admitían rutas
    absolutas, y eso obligaba a que el `.env` que se le manda al docente
    llevara escrita la ruta del equipo donde se preparó: al descomprimirlo en
    otro sitio, el programa no encontraba nada y el primer arranque fallaba
    sin que se supiera por qué.
    """
    from backend.empaquetado import carpeta_de_trabajo

    ruta = Path(valor)
    return ruta if ruta.is_absolute() else (carpeta_de_trabajo() / ruta)


def cargar(raiz: Path, entorno: dict[str, str] | None = None) -> Configuracion:
    """Configuración efectiva: el entorno manda sobre el fichero .env.

    Una carpeta que no sirve se descarta entera y se deja a None. Arrastrar
    media configuración solo consigue que el fallo aparezca más tarde y más
    lejos de su causa. Lo que sí se conserva es el motivo por el que no
    sirve, para que el aviso que lee el docente sea el concreto y no el
    genérico.
    """
    import os

    valores = _leer_env(raiz)
    valores.update(dict(os.environ) if entorno is None else entorno)

    carpeta: Path | None = None
    problema: ProblemaDeCarpeta | None = None
    if valores.get(CARPETA):
        candidata = _resolver(valores[CARPETA])
        problema = revisar_carpeta(raiz, candidata)
        if problema is None:
            carpeta = candidata.resolve()

    datos_locales: Path | None = None
    problema_datos_locales: ProblemaDeCarpeta | None = None
    if valores.get(DATOS_LOCALES):
        candidata_local = _resolver(valores[DATOS_LOCALES])
        problema_datos_locales = revisar_carpeta(raiz, candidata_local)
        if problema_datos_locales is None:
            datos_locales = candidata_local.resolve()

    raiz_expedientes: Path | None = None
    problema_raiz_expedientes: ProblemaDeCarpeta | None = None
    if valores.get(RAIZ_EXPEDIENTES):
        candidata_expedientes = _resolver(valores[RAIZ_EXPEDIENTES])
        problema_raiz_expedientes = revisar_carpeta(raiz, candidata_expedientes)
        if problema_raiz_expedientes is None:
            raiz_expedientes = candidata_expedientes.resolve()

    return Configuracion(
        carpeta_entregas=carpeta,
        problema_carpeta=problema.motivo if problema else None,
        url_supabase=valores.get(URL) or None,
        clave_supabase=valores.get(CLAVE) or None,
        version_criterios=valores.get(VERSION) or VERSION_CRITERIOS_POR_OMISION,
        clave_openai=valores.get(CLAVE_OPENAI) or None,
        modelo_analisis=valores.get(MODELO) or None,
        esfuerzo_analisis=valores.get(ESFUERZO) or None,
        identificacion_automatica=(
            (valores.get(IDENTIFICACION_AUTOMATICA) or "si").strip().lower()
            not in ("no", "n", "false", "0")
        ),
        datos_locales=datos_locales,
        problema_datos_locales=(
            problema_datos_locales.motivo if problema_datos_locales else None
        ),
        raiz_expedientes=raiz_expedientes,
        problema_raiz_expedientes=(
            problema_raiz_expedientes.motivo if problema_raiz_expedientes else None
        ),
    )
