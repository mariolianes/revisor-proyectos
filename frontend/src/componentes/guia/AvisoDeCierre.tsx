import { useEffect, useState } from "react"

import { api } from "../../lib/api"
import { copiar, textoDeLaDevolucion } from "../../lib/devolucion"
import type { Devolucion } from "../../lib/tipos"
import { DondeEsta } from "./DondeEsta"

export interface Cierre {
  id: string
  codigo: string
  nombre: string
  devolucion: Devolucion | null
}

/**
 * Lo que se le dice a Marcos justo al cerrar una revisión: que está
 * guardada, dónde, y lo que le queda por hacer con ella -pegar la
 * devolución en el Aula Virtual y marcarla como devuelta (D-004)-.
 */
export function AvisoDeCierre({ cierre, alQuitar }: { cierre: Cierre; alQuitar: () => void }) {
  const [copiada, setCopiada] = useState(false)
  const [devuelta, setDevuelta] = useState(false)
  const [verArchivos, setVerArchivos] = useState(false)
  const [error, setError] = useState("")
  // Se pregunta al servidor si de verdad hay carpeta: una entrega fuera del
  // expediente se cierra igual, pero decir «guardado en su carpeta» sería falso.
  const [enCarpeta, setEnCarpeta] = useState<boolean | null>(null)

  useEffect(() => {
    let vivo = true
    api.archivos(cierre.id)
      .then((a) => { if (vivo) setEnCarpeta(a.carpeta !== null) })
      .catch(() => { if (vivo) setEnCarpeta(null) })
    return () => { vivo = false }
  }, [cierre.id])

  return (
    <section role="status" className="rounded-2xl border border-exito/30 bg-exito-suave p-4 text-sm shadow-tarjeta">
      <div className="flex items-start gap-3">
        <span aria-hidden className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-exito text-white">✓</span>
        <div className="flex-1 space-y-2">
          <p className="font-semibold text-slate-900">
            Revisión de {cierre.nombre} ({cierre.codigo}) cerrada.{" "}
            {enCarpeta === true && "El informe y la devolución aprobados están guardados en su carpeta."}
            {enCarpeta === false && "Esta entrega no está archivada en el expediente del alumno: el informe y la devolución aprobados quedan en el programa, no en una carpeta."}
          </p>
          <p className="text-slate-700">
            {devuelta
              ? "Marcada como devuelta al alumno."
              : cierre.devolucion
                ? "Lo que queda: copia la devolución, pégala en el Aula Virtual y márcala como devuelta."
                : "Esta entrega no tiene devolución que copiar: escríbela tú en el Aula Virtual y márcala como devuelta."}
          </p>
          <div className="flex flex-wrap gap-2">
            {cierre.devolucion && (
              <button
                onClick={async () => setCopiada(await copiar(textoDeLaDevolucion(cierre.devolucion!)))}
                className="rounded-xl bg-indigo px-3 py-1.5 text-[13px] font-semibold text-white"
              >
                {copiada ? "Devolución copiada" : "1. Copiar la devolución"}
              </button>
            )}
            {!devuelta && (
              <button
                onClick={async () => {
                  try { await api.marcarComunicada(cierre.id); setDevuelta(true) } catch (e) {
                    setError(e instanceof Error ? e.message : String(e))
                  }
                }}
                className="rounded-xl border border-indigo px-3 py-1.5 text-[13px] font-semibold text-indigo-fuerte"
              >
                2. Ya la he devuelto al alumno
              </button>
            )}
            <button onClick={() => setVerArchivos(!verArchivos)} className="px-2 py-1.5 text-[13px] text-slate-600 underline">
              {verArchivos ? "Ocultar dónde está" : "Ver dónde está cada archivo"}
            </button>
          </div>
          {error && <p className="text-peligro-fuerte">{error}</p>}
          {verArchivos && <div className="rounded-xl bg-white p-3"><DondeEsta id={cierre.id} /></div>}
        </div>
        <button onClick={alQuitar} aria-label="Cerrar el aviso" className="text-slate-400 hover:text-slate-600">✕</button>
      </div>
    </section>
  )
}
