import { useEffect, useState } from "react"

import { api } from "../../lib/api"
import { copiar, textoDeLaDevolucion } from "../../lib/devolucion"
import type { Devolucion, EntregaRegistrada } from "../../lib/tipos"
import { DondeEsta } from "./DondeEsta"

/**
 * En la ficha de una entrega ya cerrada: dónde está cada cosa, la
 * devolución aprobada lista para copiar y la marca de devuelta (D-004).
 */
export function CierreDeLaEntrega({
  id, estado, alDevolver,
}: { id: string; estado: string; alDevolver: (entrega: EntregaRegistrada) => void }) {
  const [devolucion, setDevolucion] = useState<Devolucion | null>(null)
  const [copiada, setCopiada] = useState(false)
  const [error, setError] = useState("")
  const devuelta = estado === "COMUNICADO"

  useEffect(() => {
    let vivo = true
    api.analisis(id).then((r) => { if (vivo) setDevolucion(r.devolucion) }).catch(() => {})
    return () => { vivo = false }
  }, [id])

  return (
    <section className="mb-10 space-y-5 rounded-2xl border border-slate-200 p-5">
      <div>
        <h3 className="font-titulo text-[15px] font-bold text-slate-900">
          {devuelta ? "Corrección cerrada y devuelta al alumno" : "Corrección cerrada"}
        </h3>
        <p className="mt-1 text-[13px] text-slate-600">
          {devuelta
            ? "Ya no queda nada por hacer con esta entrega."
            : "Lo que queda: copia la devolución, pégala en el Aula Virtual y márcala como devuelta."}
        </p>
      </div>

      {devolucion && (
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Devolución aprobada</p>
          <pre className="mt-1 whitespace-pre-wrap rounded-xl bg-slate-50 p-3 font-sans text-[13px] text-slate-800">
            {textoDeLaDevolucion(devolucion)}
          </pre>
          <div className="mt-2 flex flex-wrap gap-2">
            <button
              onClick={async () => setCopiada(await copiar(textoDeLaDevolucion(devolucion)))}
              className="rounded-xl bg-indigo px-3 py-1.5 text-[13px] font-semibold text-white"
            >
              {copiada ? "Devolución copiada" : "Copiar la devolución"}
            </button>
            {!devuelta && (
              <button
                onClick={async () => {
                  try { alDevolver(await api.marcarComunicada(id)) } catch (e) {
                    setError(e instanceof Error ? e.message : String(e))
                  }
                }}
                className="rounded-xl border border-indigo px-3 py-1.5 text-[13px] font-semibold text-indigo-fuerte"
              >
                Ya la he devuelto al alumno
              </button>
            )}
          </div>
          {error && <p className="mt-2 text-[13px] text-peligro-fuerte">{error}</p>}
        </div>
      )}

      <div>
        <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Dónde está cada cosa</p>
        <DondeEsta id={id} />
      </div>
    </section>
  )
}
