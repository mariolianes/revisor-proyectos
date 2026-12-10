import type {
  ArchivoVisto, CambioDeValor, Confirmacion, Documento, EntregaRegistrada,
  Entorno, EstadoGobernanza, FichaDeLectura, Pendiente, PeticionRevision,
  Propuesta, ResultadoAnalisis, Resultado, Seccion, CriterioDerivado,
  ListadoDisponible, ResultadoDeImportacion, InformeCentro, EstadoDeCola,
  Registro, Incidencia, EstadoDelVigilante, ArchivosDeLaEntrega,
} from "./tipos"

const BASE = "/api"

async function pedir<T>(ruta: string, opciones?: RequestInit): Promise<T> {
  let respuesta: Response
  try {
    respuesta = await fetch(`${BASE}${ruta}`, {
      headers: { "Content-Type": "application/json" },
      ...opciones,
    })
  } catch {
    // fetch falla así cuando no hay nadie escuchando en el otro extremo:
    // no es un error de la API, es que el servidor no está arrancado.
    throw new Error(
      "No se ha podido contactar con el servidor. Comprueba que esté " +
      "arrancado en 127.0.0.1:8000.",
    )
  }
  if (!respuesta.ok) {
    const cuerpo = await respuesta.text()
    let mensaje = cuerpo
    try {
      const json = JSON.parse(cuerpo)
      if (json && typeof json.detail === "string") {
        mensaje = json.detail
      }
    } catch {
      // El cuerpo no era JSON: se usa el texto crudo tal cual.
    }
    const error = new Error(mensaje) as Error & { estado: number }
    error.estado = respuesta.status
    throw error
  }
  if (respuesta.status === 204) return undefined as T
  return respuesta.json() as Promise<T>
}

export const api = {
  documentos: () => pedir<Documento[]>("/documentos"),

  seccion: (ancla: string) =>
    pedir<{ seccion: Seccion; criterios: CriterioDerivado[] }>(
      `/secciones/${encodeURIComponent(ancla)}`,
    ),

  propuesta: (ancla: string, textoNuevo: string) =>
    pedir<Propuesta[]>("/propuesta", {
      method: "POST",
      body: JSON.stringify({ ancla, texto_nuevo: textoNuevo }),
    }),

  guardar: (datos: {
    ancla: string
    texto_nuevo: string
    cambios: CambioDeValor[]
    motivo: string
    fuente: string
    hash_esperado: string
  }) => pedir<Resultado>("/guardar", {
    method: "POST",
    body: JSON.stringify(datos),
  }),

  estado: () => pedir<EstadoGobernanza>("/estado"),
  pendientes: () => pedir<Pendiente[]>("/pendientes"),

  entorno: () => pedir<Entorno>("/entorno"),

  listados: () => pedir<ListadoDisponible[]>("/alumnos/listados"),

  informeDeCentro: (filtros: Record<string, string>) => {
    const partes = Object.entries(filtros).filter(([, v]) => v)
    const consulta = new URLSearchParams(partes).toString()
    return pedir<InformeCentro>(`/informes/centro${consulta ? `?${consulta}` : ""}`)
  },

  /**
   * El docente elige qué versión de una fase vale. Las otras pasan a
   * sustituidas; ninguna se elimina. Es lo que desbloquea el análisis de una
   * entrega marcada con conflicto de versión.
   */
  elegirVersion: (id: string) =>
    pedir<EntregaRegistrada>(`/entregas/${id}/version-elegida`, { method: "POST" }),

  importarListado: (datos: {
    nombre_archivo: string; ccaa_code: string; curso: string
  }) =>
    pedir<ResultadoDeImportacion>("/alumnos/importacion", {
      method: "POST", body: JSON.stringify(datos),
    }),

  archivosPendientes: () => pedir<ArchivoVisto[]>("/entregas/pendientes"),

  entregas: () => pedir<EntregaRegistrada[]>("/entregas"),

  confirmar: (datos: Confirmacion) =>
    pedir<FichaDeLectura>("/entregas", {
      method: "POST",
      body: JSON.stringify(datos),
    }),

  ficha: (id: string) =>
    pedir<FichaDeLectura>(`/entregas/${encodeURIComponent(id)}`),

  cambiarEstado: (id: string, estado: string, motivo: string | null) =>
    pedir<EntregaRegistrada>(`/entregas/${encodeURIComponent(id)}/estado`, {
      method: "POST",
      body: JSON.stringify({ estado, motivo }),
    }),

  // Llama al motor y guarda el resultado. No hay forma de repetir solo el
  // borrador (ver `backend/api/analisis.py`): un segundo intento repite el
  // análisis entero, y por eso no hay aquí ningún atajo que lo prometa.
  //
  // `confirmoDatosReales` viaja siempre en el cuerpo, no solo cuando es
  // `true`: el backend lo lee con el mismo nombre
  // (`confirmo_datos_reales`) y por omisión vale `false`, así que la
  // primera llamada de `Ficha` -sin confirmar todavía- ya declara
  // explícitamente que no hay confirmación, en vez de omitir el campo y
  // dejar que la ausencia signifique lo mismo por casualidad. Mientras
  // `proteccion_datos` siga pendiente (`docs/PENDIENTE_OFICIAL.md`), un
  // primer intento sin confirmar vuelve con 428: `Ficha` lo distingue de
  // un fallo cualquiera por `estado` y enseña la pregunta antes de
  // reintentar con `confirmoDatosReales: true`.
  analizar: (id: string, confirmoDatosReales = false) =>
    pedir<ResultadoAnalisis>(`/entregas/${encodeURIComponent(id)}/analisis`, {
      method: "POST",
      body: JSON.stringify({ confirmo_datos_reales: confirmoDatosReales }),
    }),

  // Recupera un análisis ya guardado, sin volver a llamar al motor: es lo
  // que abre la revisión de una entrega ANALIZADO cuando el docente vuelve
  // a ella -tras interrumpirse a media revisión, por ejemplo- en vez de
  // dejarle sin más camino que analizar otra vez y pagarlo dos veces.
  analisis: (id: string) =>
    pedir<ResultadoAnalisis>(`/entregas/${encodeURIComponent(id)}/analisis`),

  // Lo que el docente decide, observación por observación. Devuelve el
  // resultado ya con las decisiones aplicadas: solo lo aceptado o editado
  // se conserva.
  revisar: (id: string, peticion: PeticionRevision) =>
    pedir<ResultadoAnalisis>(`/entregas/${encodeURIComponent(id)}/revision`, {
      method: "POST",
      body: JSON.stringify(peticion),
    }),

  // La cola de análisis (`backend/api/cola.py`): las confirmadas se
  // analizan una detrás de otra. Igual que `analizar`, la primera llamada
  // sin confirmar vuelve con 428 mientras `proteccion_datos` siga pendiente.
  cola: () => pedir<EstadoDeCola>("/cola"),
  lanzarCola: (confirmoDatosReales = false) =>
    pedir<EstadoDeCola>("/cola", {
      method: "POST",
      body: JSON.stringify({ confirmo_datos_reales: confirmoDatosReales }),
    }),
  pararCola: () => pedir<EstadoDeCola>("/cola/parar", { method: "POST" }),

  // «Soltar y revisar» (`backend/api/registro.py`): todo el alumnado con su
  // estado por fase, lo que el vigilante no ha podido resolver solo y si
  // está en marcha.
  registro: (fase = "E1") => pedir<Registro>(`/registro?fase=${encodeURIComponent(fase)}`),
  incidencias: () => pedir<Incidencia[]>("/incidencias"),
  descartarIncidencia: (huella: string) =>
    pedir<void>("/incidencias/descartar", {
      method: "POST", body: JSON.stringify({ huella }),
    }),
  vigilante: () => pedir<EstadoDelVigilante>("/vigilante"),
  urlDocumento: (id: string) => `${BASE}/entregas/${encodeURIComponent(id)}/documento`,
  // Dónde está cada cosa de una entrega, y abrir su carpeta (maestro §15.2).
  archivos: (id: string) =>
    pedir<ArchivosDeLaEntrega>(`/entregas/${encodeURIComponent(id)}/archivos`),
  abrirCarpeta: (id: string) =>
    pedir<void>(`/entregas/${encodeURIComponent(id)}/abrir-carpeta`, { method: "POST" }),
  // D-004: el docente marca que ha devuelto el feedback al alumno.
  marcarComunicada: (id: string) =>
    pedir<EntregaRegistrada>(`/entregas/${encodeURIComponent(id)}/comunicada`, { method: "POST" }),
}
