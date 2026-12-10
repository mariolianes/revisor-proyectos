import { useCallback, useEffect, useState } from "react"

import { Resumen } from "../componentes/registro/Resumen"
import type { FiltroDeTarjeta } from "../componentes/registro/Resumen"
import { TablaRegistro } from "../componentes/registro/TablaRegistro"
import { Tarjeta } from "../componentes/ui/Tarjeta"
import { api } from "../lib/api"
import { celda, COMUNIDADES, normalizar } from "../lib/estados"
import type { Fase, Registro as RegistroT } from "../lib/tipos"

const FASES: { clave: Fase; texto: string }[] = [
  { clave: "E1", texto: "Primera entrega" },
  { clave: "E2", texto: "Segunda entrega" },
  { clave: "E3", texto: "Tercera entrega" },
  { clave: "FINAL", texto: "Entrega final" },
]
const REFRESCO_MS = 10000

function Selector({
  valor, opciones, alCambiar, etiqueta,
}: { valor: string; opciones: string[]; alCambiar: (v: string) => void; etiqueta: string }) {
  return (
    <select
      aria-label={etiqueta}
      value={valor}
      onChange={(e) => alCambiar(e.target.value)}
      className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-sm text-slate-700"
    >
      <option value="">{etiqueta}: todos</option>
      {opciones.map((o) => <option key={o} value={o}>{COMUNIDADES[o] ?? o}</option>)}
    </select>
  )
}

/** Todo el alumnado del curso, entregue o no, con su estado en cada fase. */
export function Registro({
  alAbrir,
}: { alAbrir: (entregaId: string, analizada: boolean) => void }) {
  const [fase, setFase] = useState<Fase>("E1")
  const [datos, setDatos] = useState<RegistroT | null>(null)
  const [error, setError] = useState("")
  const [tarjeta, setTarjeta] = useState<FiltroDeTarjeta>(null)
  const [busqueda, setBusqueda] = useState("")
  const [ccaa, setCcaa] = useState("")
  const [centro, setCentro] = useState("")
  const [ciclo, setCiclo] = useState("")

  const cargar = useCallback(async () => {
    try {
      setDatos(await api.registro(fase))
      setError("")
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    }
  }, [fase])

  useEffect(() => {
    void cargar()
    const reloj = setInterval(() => {
      if (document.visibilityState === "visible") void cargar()
    }, REFRESCO_MS)
    return () => clearInterval(reloj)
  }, [cargar])

  if (error && !datos) return <p className="text-peligro-fuerte">{error}</p>
  if (!datos) return <p className="text-slate-400">Cargando el registro…</p>

  const unicos = (f: (x: RegistroT["filas"][number]) => string) =>
    [...new Set(datos.filas.map(f))].filter(Boolean).sort()
  const texto = normalizar(busqueda.trim())
  const filas = datos.filas.filter((f) => {
    if (ccaa && f.ccaa !== ccaa) return false
    if (centro && f.centro !== centro) return false
    if (ciclo && f.ciclo !== ciclo) return false
    if (texto && !normalizar(`${f.nombre} ${f.student_id}`).includes(texto)) return false
    if (tarjeta && tarjeta !== "incidencias") {
      if (celda(f.fases[fase]).categoria !== tarjeta) return false
    }
    if (tarjeta === "incidencias" && celda(f.fases[fase]).categoria !== "problema") return false
    return true
  })

  return (
    <div className="flex gap-5">
      <div className="min-w-0 flex-1">
        <div className="mb-4 inline-flex rounded-xl bg-white p-1 shadow-tarjeta">
          {FASES.map((f) => (
            <button
              key={f.clave}
              onClick={() => setFase(f.clave)}
              className={`rounded-lg px-3 py-1.5 text-sm font-semibold ${
                fase === f.clave ? "bg-indigo text-white" : "text-slate-500 hover:text-slate-700"
              }`}
            >
              {f.texto}
            </button>
          ))}
        </div>
        <Resumen resumen={datos.resumen} activo={tarjeta} alElegir={setTarjeta} />
        <Tarjeta className="overflow-hidden">
          <div className="flex flex-wrap gap-2 border-b border-slate-100 p-3">
            <Selector etiqueta="Comunidad" valor={ccaa} alCambiar={setCcaa} opciones={unicos((f) => f.ccaa)} />
            <Selector etiqueta="Centro" valor={centro} alCambiar={setCentro} opciones={unicos((f) => f.centro)} />
            <Selector etiqueta="Ciclo" valor={ciclo} alCambiar={setCiclo} opciones={unicos((f) => f.ciclo)} />
            <input
              type="search"
              value={busqueda}
              onChange={(e) => setBusqueda(e.target.value)}
              placeholder="Buscar por nombre o código ALU-…"
              className="min-w-[220px] flex-1 rounded-lg border border-slate-200 px-3 py-1.5 text-sm"
            />
          </div>
          <TablaRegistro filas={filas} fase={fase} alAbrir={alAbrir} />
        </Tarjeta>
        <p className="mt-2 text-xs text-slate-400">
          {filas.length} de {datos.filas.length} alumnos · {datos.resumen.sin_entregar} sin entregar en {fase}
        </p>
      </div>
      <aside className="w-56 shrink-0">
        <Tarjeta className="p-4">
          <p className="mb-3 text-[11px] font-semibold uppercase tracking-wide text-slate-500">Avance {fase} por comunidad</p>
          {datos.avance.length === 0 && <p className="text-xs text-slate-400">Sin alumnado importado.</p>}
          {datos.avance.map((a) => {
            const pct = a.total ? Math.round((a.hechas / a.total) * 100) : 0
            return (
              <div key={a.ccaa} className="mb-3">
                <div className="mb-1 flex justify-between text-xs">
                  <span>{COMUNIDADES[a.ccaa] ?? a.ccaa}</span><span>{pct}%</span>
                </div>
                <span className="block h-1.5 overflow-hidden rounded-full bg-slate-200">
                  <span className="block h-full rounded-full bg-gradient-to-r from-indigo to-cyan-400" style={{ width: `${pct}%` }} />
                </span>
              </div>
            )
          })}
        </Tarjeta>
      </aside>
    </div>
  )
}
