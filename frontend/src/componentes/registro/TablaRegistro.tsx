import { useState } from "react"

import { celda } from "../../lib/estados"
import type { Fase, FilaDeRegistro } from "../../lib/tipos"
import { Pildora } from "../ui/Pildora"

const FASES: Fase[] = ["E1", "E2", "E3", "FINAL"]
const POR_PAGINA = 50

type Columna = "alumno" | "centro" | "ciclo" | Fase

function clave(f: FilaDeRegistro, columna: Columna): string {
  if (columna === "alumno") return (f.nombre || "~") + f.student_id
  if (columna === "centro") return f.centro
  if (columna === "ciclo") return f.ciclo
  return celda(f.fases[columna]).categoria
}

export function TablaRegistro({
  filas, fase, alAbrir,
}: {
  filas: FilaDeRegistro[]
  fase: Fase
  alAbrir: (entregaId: string, analizada: boolean) => void
}) {
  const [orden, setOrden] = useState<{ columna: Columna; asc: boolean }>({ columna: "alumno", asc: true })
  const [pagina, setPagina] = useState(0)

  const ordenadas = [...filas].sort((a, b) => {
    const r = clave(a, orden.columna).localeCompare(clave(b, orden.columna), "es")
    return orden.asc ? r : -r
  })
  const paginas = Math.max(1, Math.ceil(ordenadas.length / POR_PAGINA))
  const actual = Math.min(pagina, paginas - 1)
  const visibles = ordenadas.slice(actual * POR_PAGINA, (actual + 1) * POR_PAGINA)

  const cabecera = (columna: Columna, texto: string) => (
    <th className="px-4 py-2.5 text-left text-xs font-semibold uppercase tracking-wide text-slate-400">
      <button
        className="hover:text-slate-600"
        onClick={() => setOrden((o) => ({ columna, asc: o.columna === columna ? !o.asc : true }))}
      >
        {texto}{orden.columna === columna ? (orden.asc ? " ↑" : " ↓") : ""}
      </button>
    </th>
  )

  return (
    <div>
      <table className="w-full text-sm">
        <thead className="bg-slate-50/70">
          <tr>
            {cabecera("alumno", "Alumno")}
            {cabecera("centro", "Centro")}
            {cabecera("ciclo", "Ciclo")}
            {FASES.map((f) => <th key={f} className="p-0">{cabecera(f, f === "FINAL" ? "Final" : f)}</th>)}
          </tr>
        </thead>
        <tbody>
          {visibles.map((f) => (
            <tr key={f.student_id} className="border-t border-slate-100 hover:bg-slate-50/60">
              <td className="px-4 py-2.5">
                {f.nombre && <span className="block font-medium text-slate-800">{f.nombre}</span>}
                <span className="font-mono text-xs text-slate-500">{f.student_id}</span>
              </td>
              <td className="px-4 py-2.5 text-slate-600">{f.centro}</td>
              <td className="px-4 py-2.5 text-slate-600">{f.ciclo}</td>
              {FASES.map((columna) => {
                const e = f.fases[columna]
                if (e === null) {
                  return (
                    <td key={columna} className="px-4 py-2.5">
                      {columna === fase
                        ? <Pildora tono="neutro" punto={false}>Sin entregar</Pildora>
                        : <span className="text-slate-300">—</span>}
                    </td>
                  )
                }
                const c = celda(e)
                return (
                  <td key={columna} className="px-4 py-2.5">
                    <button onClick={() => alAbrir(e.entrega_id, c.analizada)} className="rounded-full hover:ring-2 hover:ring-indigo/30">
                      <Pildora tono={c.tono}>{c.texto}</Pildora>
                    </button>
                  </td>
                )
              })}
            </tr>
          ))}
          {visibles.length === 0 && (
            <tr><td colSpan={7} className="px-4 py-10 text-center text-slate-400">Nadie cumple estos filtros.</td></tr>
          )}
        </tbody>
      </table>
      {paginas > 1 && (
        <div className="flex items-center justify-end gap-3 border-t border-slate-100 px-4 py-2.5 text-xs text-slate-500">
          <button disabled={actual === 0} onClick={() => setPagina(actual - 1)} className="disabled:opacity-40">← Anterior</button>
          <span>Página {actual + 1} de {paginas}</span>
          <button disabled={actual >= paginas - 1} onClick={() => setPagina(actual + 1)} className="disabled:opacity-40">Siguiente →</button>
        </div>
      )}
    </div>
  )
}
