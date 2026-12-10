import { useCallback, useEffect, useState } from "react"

import { BarraLateral } from "./componentes/marco/BarraLateral"
import type { Vista } from "./componentes/marco/BarraLateral"
import { Migas } from "./componentes/Migas"
import type { Miga } from "./componentes/Migas"
import { api } from "./lib/api"
import type { EstadoDeCola, FichaDeLectura, ResultadoAnalisis } from "./lib/tipos"
import { Alumnos } from "./paginas/Alumnos"
import { Cola } from "./paginas/Cola"
import { Documentos } from "./paginas/Documentos"
import { Editor } from "./paginas/Editor"
import { Estado } from "./paginas/Estado"
import { Ficha } from "./paginas/Ficha"
import { Incidencias } from "./paginas/Incidencias"
import { Informes } from "./paginas/Informes"
import { Pendientes } from "./paginas/Pendientes"
import { PorRevisar } from "./paginas/PorRevisar"
import { Registro } from "./paginas/Registro"
import { Revision } from "./paginas/Revision"

const TITULO: Record<Vista, string> = {
  registro: "Registro",
  revisar: "Por revisar",
  incidencias: "Incidencias",
  cola: "Cola de análisis",
  alumnos: "Alumnos",
  informes: "Informes por centro",
  criterios: "Criterios",
  estado: "Estado",
}

// Cada cuánto se refrescan los contadores de la barra. El vigilante mira
// las bandejas cada 10 s; más a menudo no enseñaría nada nuevo.
const REFRESCO_MS = 5000

const CLAVE_MENU = "revisor.menu-plegado"

function leerMenuPlegado(): boolean {
  try { return localStorage.getItem(CLAVE_MENU) === "si" } catch { return false }
}

export default function App() {
  const [vista, setVista] = useState<Vista>("registro")
  // Se recuerda entre sesiones: quien lo pliega para ver el PDF lo quiere así.
  const [menuPlegado, setMenuPlegado] = useState(() => leerMenuPlegado())
  const [anclaEditando, setAnclaEditando] = useState<string | null>(null)
  // Dentro de «Criterios»: los documentos normativos o lo pendiente.
  const [criterios, setCriterios] = useState<"documentos" | "pendientes">("documentos")
  // La ficha abierta lleva, cuando se llega desde confirmar, la ficha que
  // devolvió esa llamada: es la única que trae los avisos de confirmar, y
  // volver a pedirla por su identificador los borraba.
  const [fichaAbierta, setFichaAbierta] = useState<
    { id: string; leida: FichaDeLectura | null } | null
  >(null)
  const [revisionAbierta, setRevisionAbierta] = useState<
    { id: string; resultado: ResultadoAnalisis } | null
  >(null)
  // La entrega con la que se abre «Por revisar» cuando se llega desde el
  // registro pulsando una celda ya analizada.
  const [revisarInicial, setRevisarInicial] = useState<string | undefined>(undefined)
  const [contadores, setContadores] = useState({ revisar: 0, incidencias: 0 })
  const [cola, setCola] = useState<EstadoDeCola | null>(null)

  const refrescar = useCallback(async () => {
    try {
      const [registro, estadoCola] = await Promise.all([api.registro("E1"), api.cola()])
      if (registro?.resumen) {
        setContadores({
          revisar: registro.resumen.por_revisar,
          incidencias: registro.resumen.incidencias,
        })
      }
      setCola(estadoCola ?? null)
    } catch {
      // Un refresco que falla no tapa la pantalla: la página que esté
      // abierta ya enseña su propio error.
    }
  }, [])

  useEffect(() => {
    void refrescar()
    const reloj = setInterval(() => void refrescar(), REFRESCO_MS)
    return () => clearInterval(reloj)
  }, [refrescar])

  const cerrarTodo = () => {
    setAnclaEditando(null)
    setFichaAbierta(null)
    setRevisionAbierta(null)
  }

  const migas: Miga[] = [{ texto: TITULO[vista], alPulsar: cerrarTodo }]
  if (fichaAbierta || revisionAbierta) {
    migas.push({
      texto: "Entrega",
      alPulsar: revisionAbierta ? () => setRevisionAbierta(null) : undefined,
    })
  }
  if (revisionAbierta) migas.push({ texto: "Revisión" })
  if (anclaEditando) migas.push({ texto: "Editor" })

  let contenido
  if (revisionAbierta) {
    contenido = (
      <Revision
        id={revisionAbierta.id}
        inicial={revisionAbierta.resultado}
        alVolver={() => setRevisionAbierta(null)}
      />
    )
  } else if (fichaAbierta) {
    contenido = (
      <Ficha
        id={fichaAbierta.id}
        inicial={fichaAbierta.leida}
        alVolver={() => setFichaAbierta(null)}
        alAbrirRevision={(id, resultado) => setRevisionAbierta({ id, resultado })}
      />
    )
  } else if (anclaEditando) {
    contenido = <Editor ancla={anclaEditando} alVolver={() => setAnclaEditando(null)} />
  } else if (vista === "registro") {
    contenido = (
      <Registro
        alIr={(destino) => { setVista(destino); setRevisarInicial(undefined) }}
        alAbrir={(id, analizada) => {
          if (analizada) { setRevisarInicial(id); setVista("revisar") }
          else setFichaAbierta({ id, leida: null })
        }}
      />
    )
  } else if (vista === "revisar") {
    contenido = <PorRevisar key={revisarInicial ?? "lista"} inicial={revisarInicial} />
  } else if (vista === "incidencias") {
    contenido = <Incidencias alAbrirFicha={(id) => setFichaAbierta({ id, leida: null })} />
  } else if (vista === "alumnos") {
    contenido = <Alumnos />
  } else if (vista === "informes") {
    contenido = <Informes />
  } else if (vista === "estado") {
    contenido = <Estado />
  } else if (vista === "criterios") {
    contenido = (
      <div>
        <div className="mb-6 inline-flex rounded-xl bg-white p-1 shadow-tarjeta">
          {(["documentos", "pendientes"] as const).map((clave) => (
            <button
              key={clave}
              onClick={() => setCriterios(clave)}
              className={`rounded-lg px-3 py-1.5 text-sm font-semibold ${
                criterios === clave ? "bg-indigo-suave text-indigo-fuerte" : "text-slate-500"
              }`}
            >
              {clave === "documentos" ? "Documentos" : "Pendiente oficial"}
            </button>
          ))}
        </div>
        {criterios === "documentos"
          ? <Documentos alElegirSeccion={setAnclaEditando} />
          : <Pendientes />}
      </div>
    )
  } else {
    contenido = <Cola alAbrirFicha={(id) => setFichaAbierta({ id, leida: null })} />
  }

  // Las pantallas de antes (ficha, editor, alumnos…) van sobre una tarjeta
  // blanca; las nuevas ya traen sus propias tarjetas.
  const enTarjeta = Boolean(fichaAbierta || revisionAbierta || anclaEditando)
    || vista === "alumnos" || vista === "informes" || vista === "estado"
    || vista === "criterios"

  return (
    <div className="flex h-screen overflow-hidden bg-fondo">
      <BarraLateral
        vista={vista}
        onCambiar={(nueva) => { setVista(nueva); setRevisarInicial(undefined); cerrarTodo() }}
        contadores={contadores}
        cola={cola}
        plegada={menuPlegado}
        onPlegar={() => {
          const nuevo = !menuPlegado
          setMenuPlegado(nuevo)
          try { localStorage.setItem(CLAVE_MENU, nuevo ? "si" : "no") } catch { /* sin almacenamiento: no se recuerda */ }
        }}
      />
      <main className="min-w-0 flex-1 overflow-y-auto px-8 py-6">
        <h1 className="mb-5 font-titulo text-xl font-extrabold text-slate-900">
          {TITULO[vista]}
        </h1>
        {migas.length > 1 && <Migas migas={migas} />}
        {enTarjeta ? (
          <div className="rounded-2xl bg-white p-8 shadow-tarjeta">{contenido}</div>
        ) : contenido}
      </main>
    </div>
  )
}
