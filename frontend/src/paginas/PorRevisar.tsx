import { useCallback, useEffect, useState } from "react"

import { AvisoDeCierre } from "../componentes/guia/AvisoDeCierre"
import type { Cierre } from "../componentes/guia/AvisoDeCierre"
import { VisorPdf } from "../componentes/revision/VisorPdf"
import { Pildora } from "../componentes/ui/Pildora"
import { api } from "../lib/api"
import { celda, COMUNIDADES, POR_REVISAR } from "../lib/estados"
import type { Fase, ResultadoAnalisis } from "../lib/tipos"
import { Revision } from "./Revision"

const FASES: Fase[] = ["E1", "E2", "E3", "FINAL"]

interface Pendiente {
  id: string
  codigo: string
  nombre: string
  fase: Fase
  ccaa: string
  tono: ReturnType<typeof celda>["tono"]
  semaforo: string
}

/**
 * La revisión en serie: la lista de lo analizado a la izquierda, la
 * revisión en el centro y el PDF a la derecha. «Confirmar y siguiente»
 * cierra la corrección (la decide siempre el docente, §13) y abre la
 * siguiente de la lista.
 */
export function PorRevisar({ inicial }: { inicial?: string }) {
  const [pendientes, setPendientes] = useState<Pendiente[] | null>(null)
  const [elegida, setElegida] = useState<string | null>(inicial ?? null)
  // Con su entrega: al cambiar de entrega, el resultado de la anterior sigue
  // aquí un render más, y montar la revisión nueva con él la dejaría con
  // los datos de la otra (su estado inicial no se vuelve a leer).
  const [cargado, setCargado] = useState<{ id: string; resultado: ResultadoAnalisis } | null>(null)
  const resultado = cargado && cargado.id === elegida ? cargado.resultado : null
  const [cita, setCita] = useState<string | undefined>(undefined)
  const [ampliado, setAmpliado] = useState(false)
  const [fase, setFase] = useState<Fase | "">("")
  const [ccaa, setCcaa] = useState("")
  const [error, setError] = useState("")
  // La última revisión cerrada: el aviso dice dónde ha quedado y qué falta.
  const [cierre, setCierre] = useState<Cierre | null>(null)

  const cargarLista = useCallback(async () => {
    try {
      const registro = await api.registro("E1")
      const lista: Pendiente[] = []
      for (const f of registro?.filas ?? []) {
        for (const nombreFase of FASES) {
          const e = f.fases[nombreFase]
          if (!e || !POR_REVISAR.has(e.estado) || e.en_cola) continue
          const c = celda(e)
          lista.push({
            id: e.entrega_id, codigo: f.student_id, nombre: f.nombre,
            fase: nombreFase, ccaa: f.ccaa, tono: c.tono, semaforo: c.texto.split(" · ")[0],
          })
        }
      }
      setPendientes(lista)
      return lista
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
      return []
    }
  }, [])

  useEffect(() => {
    void cargarLista().then((lista) => {
      setElegida((actual) => actual ?? lista[0]?.id ?? null)
    })
  }, [cargarLista])

  useEffect(() => {
    if (!elegida) return
    let vivo = true
    setCita(undefined)
    api.analisis(elegida)
      .then((r) => { if (vivo) setCargado({ id: elegida, resultado: r }) })
      .catch((e) => { if (vivo) setError(e instanceof Error ? e.message : String(e)) })
    return () => { vivo = false }
  }, [elegida])

  const visibles = (pendientes ?? []).filter(
    (p) => (!fase || p.fase === fase) && (!ccaa || p.ccaa === ccaa),
  )

  async function siguiente() {
    const antes = visibles.findIndex((p) => p.id === elegida)
    const lista = (await cargarLista()).filter(
      (p) => (!fase || p.fase === fase) && (!ccaa || p.ccaa === ccaa) && p.id !== elegida,
    )
    setElegida(lista[Math.min(Math.max(antes, 0), lista.length - 1)]?.id ?? null)
  }

  if (pendientes === null) return <p className="text-slate-400">{error || "Cargando…"}</p>

  const aviso = cierre && <AvisoDeCierre key={cierre.id} cierre={cierre} alQuitar={() => setCierre(null)} />

  if (pendientes.length === 0) {
    return (
      <div className="space-y-4">
        {aviso}
        <div className="rounded-2xl bg-white p-10 text-center shadow-tarjeta">
          <p className="font-titulo text-lg font-bold text-slate-800">No queda nada por revisar</p>
          <p className="mx-auto mt-1 max-w-lg text-sm text-slate-500">
            Lo que se analice aparecerá aquí solo. Lo ya revisado está en
            Registro: pulsa la celda de un alumno para ver dónde ha quedado
            cada archivo y marcar la devolución como entregada.
          </p>
        </div>
      </div>
    )
  }

  const comunidades = [...new Set(pendientes.map((p) => p.ccaa))].sort()

  return (
    <div className="flex h-[calc(100vh-6.5rem)] flex-col gap-3">
    {aviso}
    <div className="flex min-h-0 flex-1 gap-4">
      {!ampliado && (
        <aside className="flex w-64 shrink-0 flex-col overflow-hidden rounded-2xl bg-white shadow-tarjeta">
          <div className="flex gap-1.5 border-b border-slate-100 p-2.5">
            <select aria-label="Fase" value={fase} onChange={(e) => setFase(e.target.value as Fase | "")}
              className="flex-1 rounded-lg border border-slate-200 px-2 py-1 text-xs">
              <option value="">Todas las fases</option>
              {FASES.map((f) => <option key={f} value={f}>{f}</option>)}
            </select>
            <select aria-label="Comunidad" value={ccaa} onChange={(e) => setCcaa(e.target.value)}
              className="flex-1 rounded-lg border border-slate-200 px-2 py-1 text-xs">
              <option value="">Todas</option>
              {comunidades.map((c) => <option key={c} value={c}>{COMUNIDADES[c] ?? c}</option>)}
            </select>
          </div>
          <p className="px-3 pt-2 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
            {visibles.length} por revisar
          </p>
          <ul className="flex-1 overflow-y-auto p-2">
            {visibles.map((p) => (
              <li key={p.id}>
                <button
                  onClick={() => setElegida(p.id)}
                  aria-current={p.id === elegida ? "true" : undefined}
                  className={`mb-1 w-full rounded-xl px-3 py-2 text-left transition ${
                    p.id === elegida ? "bg-indigo-suave ring-1 ring-indigo/30" : "hover:bg-slate-50"
                  }`}
                >
                  <span className="block truncate text-sm font-medium text-slate-800">{p.nombre || p.codigo}</span>
                  <span className="mt-0.5 flex items-center justify-between gap-2">
                    <span className="font-mono text-[11px] text-slate-500">{p.codigo} · {p.fase}</span>
                    <Pildora tono={p.tono}>{p.semaforo}</Pildora>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </aside>
      )}

      {!ampliado && (
        <section className="min-w-0 flex-1 overflow-y-auto rounded-2xl bg-white p-6 shadow-tarjeta">
          {error && <p className="mb-4 text-sm text-peligro-fuerte">{error}</p>}
          {!elegida && <p className="text-slate-400">Elige una entrega de la lista.</p>}
          {elegida && !resultado && !error && <p className="text-slate-400">Abriendo la revisión…</p>}
          {elegida && resultado && (
            <Revision
              key={elegida}
              id={elegida}
              inicial={resultado}
              alVolver={() => {}}
              incrustado
              alSeleccionarCita={setCita}
              alCerrada={(revisado) => {
                const p = pendientes.find((x) => x.id === elegida)
                setCierre({
                  id: elegida, codigo: p?.codigo ?? revisado.entrega.codigo_alumno,
                  nombre: p?.nombre ?? revisado.entrega.codigo_alumno,
                  devolucion: revisado.devolucion,
                })
                void siguiente()
              }}
            />
          )}
        </section>
      )}

      <section className={`${ampliado ? "flex-1" : "w-[38%]"} shrink-0 overflow-hidden rounded-2xl bg-white shadow-tarjeta`}>
        {elegida
          ? <VisorPdf url={api.urlDocumento(elegida)} cita={cita} ampliado={ampliado} onAmpliar={() => setAmpliado(!ampliado)} />
          : <p className="p-6 text-sm text-slate-400">Sin documento.</p>}
      </section>
    </div>
    </div>
  )
}
